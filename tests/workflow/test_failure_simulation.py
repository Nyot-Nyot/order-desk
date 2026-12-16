"""Failure simulation tests covering TDD Section 15.4 resilience scenarios."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from modules.agent.domain.schemas import (
    AgentContext,
    ClarificationMessageOutput,
    IntentClassificationOutput,
    OrderExtractionOutput,
    ProductCandidateChoiceOutput,
)
from modules.agent.infrastructure.mock_provider import DeterministicMockAIProvider
from modules.approvals.application.services import ApprovalService
from modules.conversations.infrastructure.models import MessageModel
from modules.integrations.whatsapp.adapter import MockWhatsAppGateway
from modules.integrations.whatsapp.contracts import OutboundSendResult
from modules.messaging.application.services import MessageIntakeService
from modules.orders.application.sales_orders import SalesOrderService
from modules.orders.application.services import OrderDraftService, OrderItemInput
from modules.orders.domain.rules import WorkflowState
from modules.orders.infrastructure.models import OrderTaskModel, SalesOrderModel
from modules.quotations.application.services import QuotationService
from modules.quotations.domain.enums import ConfirmationDecision
from modules.users.domain.entities import AuthenticatedUser
from modules.users.infrastructure.models import UserModel
from modules.users.infrastructure.repositories import UserRepository
from modules.workflows.application.services import WorkflowService
from modules.workflows.domain.retry import ErrorClassification, classify_error
from scripts.seed_demo import seed_demo_data
from shared.database.base import Base
from shared.database.session import create_db_engine, create_session_factory
from shared.exceptions.errors import ConflictError, ExternalServiceError, ValidationAppError
from shared.security.rbac import Role


class _FailingAIProvider:
    """Simulates AI provider outage."""

    def classify_intent(self, message: str, context: AgentContext) -> IntentClassificationOutput:
        raise ExternalServiceError(
            code="AI_UNAVAILABLE", message="AI provider timeout", status_code=503
        )

    def extract_order(self, message: str, context: AgentContext) -> OrderExtractionOutput:
        raise ExternalServiceError(
            code="AI_UNAVAILABLE", message="AI provider timeout", status_code=503
        )

    def disambiguate_product(
        self,
        mentioned_name: str,
        candidates: list[dict[str, object]],
        context: AgentContext,
    ) -> ProductCandidateChoiceOutput:
        raise ExternalServiceError(
            code="AI_UNAVAILABLE", message="AI provider timeout", status_code=503
        )

    def generate_clarification(
        self, issues: list[str], context: AgentContext
    ) -> ClarificationMessageOutput:
        raise ExternalServiceError(
            code="AI_UNAVAILABLE", message="AI provider timeout", status_code=503
        )

    def generate_response(self, prompt_goal: str, context: AgentContext) -> str:
        raise ExternalServiceError(
            code="AI_UNAVAILABLE", message="AI provider timeout", status_code=503
        )


class _FailingOutboundWhatsApp(MockWhatsAppGateway):
    """Simulates Meta Graph API outbound send failure while keeping inbound parsing intact."""

    def send_text(self, recipient: str, text: str) -> OutboundSendResult:
        return OutboundSendResult(
            external_message_id=None,
            status="failed",
            error_message="WhatsApp API 503 temporary failure",
        )


def test_worker_restart_resumes_persisted_workflow_across_sessions(tmp_path: Path) -> None:
    """Simulate process/worker restart: session 1 pauses, session 2 resumes hours later."""
    db_file = tmp_path / "durable_restart.db"
    engine = create_db_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)

    task_id = ""
    with factory() as db1:
        seed_demo_data(db1)
        intake1 = MessageIntakeService(
            db1,
            whatsapp=MockWhatsAppGateway(),
            ai_provider=DeterministicMockAIProvider(),
        )
        res = intake1.process_webhook(
            {
                "object": "whatsapp_business_account",
                "entry": [
                    {
                        "id": "w1",
                        "changes": [
                            {
                                "field": "messages",
                                "value": {
                                    "messages": [
                                        {
                                            "id": "wamid-restart-1",
                                            "from": "6281234567890",
                                            "timestamp": "1733640000",
                                            "type": "text",
                                            "text": {"body": "Pesan minyak kuning 2 dus"},
                                        }
                                    ]
                                },
                            }
                        ],
                    }
                ],
            }
        )
        task_id = res.order_task_ids[0]

    # Brand new DB session (simulating a fresh worker process) resumes from DB state
    with factory() as db2:
        wf = WorkflowService(db2, ai_provider=DeterministicMockAIProvider())
        resumed = wf.handle_customer_reply(
            task_id,
            message="Minyak Goreng 1 L 2 dus",
            idempotency_key="restart-reply-1",
            as_of=datetime.now(UTC) + timedelta(hours=6),
        )
        assert resumed.task.workflow_state == WorkflowState.QUOTATION_READY.value

    engine.dispose()


def test_ai_outage_preserves_inbound_message_and_classifies_transient(db_session: Session) -> None:
    """AI outage does not lose the persisted inbound message and classifies as transient."""
    seed_demo_data(db_session)
    intake = MessageIntakeService(
        db_session,
        whatsapp=MockWhatsAppGateway(),
        ai_provider=_FailingAIProvider(),
    )
    ext_id = f"wamid-ai-fail-{uuid4().hex[:8]}"
    with pytest.raises(ExternalServiceError) as exc_info:
        intake.process_webhook(
            {
                "object": "whatsapp_business_account",
                "entry": [
                    {
                        "id": "w1",
                        "changes": [
                            {
                                "field": "messages",
                                "value": {
                                    "messages": [
                                        {
                                            "id": ext_id,
                                            "from": "6281234567890",
                                            "timestamp": "1733640000",
                                            "type": "text",
                                            "text": {"body": "Pesan beras premium 2 karung"},
                                        }
                                    ]
                                },
                            }
                        ],
                    }
                ],
            }
        )

    assert classify_error(exc_info.value) == ErrorClassification.TRANSIENT
    # Inbound message was committed BEFORE AI invocation per FR-MSG-01
    persisted = db_session.query(MessageModel).filter_by(external_message_id=ext_id).one_or_none()
    assert persisted is not None


def test_whatsapp_delivery_failure_does_not_rollback_sales_order(db_session: Session) -> None:
    """TDD 6.7 / 12.4: Outbound WhatsApp failure must not rollback a committed sales order."""
    seed_demo_data(db_session)
    intake = MessageIntakeService(
        db_session,
        whatsapp=_FailingOutboundWhatsApp(),
        ai_provider=DeterministicMockAIProvider(),
    )
    res1 = intake.process_webhook(
        {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "w1",
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "messages": [
                                    {
                                        "id": "wamid-wa-fail-1",
                                        "from": "6281234567890",
                                        "timestamp": "1733640000",
                                        "type": "text",
                                        "text": {"body": "Pesan beras premium 2 karung"},
                                    }
                                ]
                            },
                        }
                    ],
                }
            ],
        }
    )
    task_id = res1.order_task_ids[0]
    intake.process_webhook(
        {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "w1",
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "messages": [
                                    {
                                        "id": "wamid-wa-fail-2",
                                        "from": "6281234567890",
                                        "timestamp": "1733640005",
                                        "type": "text",
                                        "text": {"body": "Setuju"},
                                    }
                                ]
                            },
                        }
                    ],
                }
            ],
        }
    )

    task = db_session.query(OrderTaskModel).filter_by(id=UUID_from_str(task_id)).one()
    assert task.workflow_state == WorkflowState.COMPLETED.value
    so = db_session.query(SalesOrderModel).filter_by(order_task_id=task.id).one_or_none()
    assert so is not None
    failed_msgs = (
        db_session.query(MessageModel)
        .filter_by(order_task_id=task.id, delivery_status="failed")
        .all()
    )
    assert len(failed_msgs) >= 1


def UUID_from_str(val: str):
    from uuid import UUID

    return UUID(val)


def test_timeout_expiration_and_approval_rejection_prevent_sales_order(
    db_session: Session,
) -> None:
    """Expired workflows and rejected approvals preserve drafts and block sales orders."""
    seed_demo_data(db_session)
    UserRepository(db_session).ensure_default_roles()
    mgr = UserModel(
        id=uuid4(),
        email="fail-mgr@orderdesk.test",
        full_name="Failure Test Manager",
        role_id=Role.MANAGER.value,
        is_active=True,
    )
    db_session.add(mgr)
    db_session.commit()
    mgr_actor = AuthenticatedUser(
        id=mgr.id,
        email=mgr.email,
        full_name=mgr.full_name,
        role=Role.MANAGER,
        is_active=True,
    )

    # 1. Timeout expiration preserves draft and blocks sales order
    draft_svc = OrderDraftService(db_session)
    exp_task = draft_svc.create_structured_draft(
        customer_identifier="CUS001",
        items=[OrderItemInput(product_query="minyak kuning", quantity=Decimal("2"), unit="dus")],
    )
    assert exp_task.workflow_state == WorkflowState.WAITING_FOR_CUSTOMER.value
    wf = WorkflowService(db_session, ai_provider=DeterministicMockAIProvider())
    wf.set_clarification_deadline(
        str(exp_task.id), hours=1, as_of=datetime.now(UTC) - timedelta(hours=3)
    )
    expired_list = wf.expire_timed_out_workflows(as_of=datetime.now(UTC))
    assert any(t.id == exp_task.id for t in expired_list)

    refreshed_exp = draft_svc.get_order(str(exp_task.id))
    assert refreshed_exp.workflow_state == WorkflowState.EXPIRED.value
    assert refreshed_exp.draft is not None
    with pytest.raises(ValidationAppError):
        SalesOrderService(db_session).create_sales_order(str(exp_task.id))

    # 2. Approval rejection cancels workflow and blocks sales order
    high_task = draft_svc.create_structured_draft(
        customer_identifier="CUS002",
        items=[
            OrderItemInput(
                product_query="BR001", sku="BR001", quantity=Decimal("60"), unit="karung"
            )
        ],
    )
    qt = QuotationService(db_session).generate_quotation(str(high_task.id))
    QuotationService(db_session).send_quotation(str(qt.id))
    QuotationService(db_session).record_confirmation(
        str(qt.id),
        decision=ConfirmationDecision.CONFIRMED,
        idempotency_key="fail-apr-conf-1",
    )
    with pytest.raises(ConflictError) as apr_exc:
        SalesOrderService(db_session).create_sales_order(str(high_task.id))
    assert apr_exc.value.code == "APPROVAL_REQUIRED"

    approvals, _ = ApprovalService(db_session).list_approvals(
        order_task_id=high_task.id, status="pending"
    )
    assert len(approvals) == 1
    ApprovalService(db_session).reject(approvals[0].id, actor=mgr_actor, note="Credit hold")

    rejected_task = draft_svc.get_order(str(high_task.id))
    assert rejected_task.workflow_state == WorkflowState.HUMAN_REQUIRED.value
    with pytest.raises(ConflictError):
        SalesOrderService(db_session).create_sales_order(str(high_task.id))
    assert db_session.query(SalesOrderModel).filter_by(order_task_id=high_task.id).count() == 0
