"""Dashboard metrics, exception queue, activity feed, and demo booth service."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import httpx
from sqlalchemy import delete, func, or_, select, text, update
from sqlalchemy.orm import Session

from modules.agent.application.ports import AIProvider
from modules.approvals.infrastructure.models import ApprovalModel
from modules.audit.application.services import AuditService
from modules.audit.domain.enums import ActorType
from modules.audit.infrastructure.models import AuditLogModel
from modules.conversations.infrastructure.models import ConversationModel, MessageModel
from modules.conversations.infrastructure.repositories import ConversationRepository
from modules.customers.domain.rules import normalize_whatsapp_number
from modules.customers.infrastructure.models import CustomerModel
from modules.integrations.whatsapp.adapter import MockWhatsAppGateway
from modules.messaging.application.services import MessageIntakeService
from modules.orders.application.ports import SalesOrderGateway
from modules.orders.domain.rules import WorkflowState
from modules.orders.infrastructure.models import (
    OrderDraftModel,
    OrderItemModel,
    OrderTaskModel,
    SalesOrderItemModel,
    SalesOrderModel,
)
from modules.quotations.infrastructure.models import CustomerConfirmationModel, QuotationModel
from modules.workflows.infrastructure.models import (
    OutboxEventModel,
    ToolExecutionModel,
    WorkflowEventModel,
)
from scripts.seed_demo import seed_demo_data
from shared.config import Settings
from shared.exceptions.errors import AuthorizationError, ValidationAppError

ATTENTION_STATES = (
    WorkflowState.HUMAN_REQUIRED.value,
    WorkflowState.WAITING_FOR_CUSTOMER.value,
    WorkflowState.BLOCKED.value,
    WorkflowState.FAILED.value,
)


class DashboardService:
    """Computes operational KPIs, exception queues, and recent audit activity."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_summary(self) -> dict[str, object]:
        """Return overview metrics for TDD 11.8 GET /dashboard/summary."""
        today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        today_start_naive = today_start.replace(tzinfo=None)

        orders_received_today = int(
            self._db.scalar(
                select(func.count(OrderTaskModel.id)).where(
                    or_(
                        OrderTaskModel.created_at >= today_start,
                        OrderTaskModel.created_at >= today_start_naive,
                    )
                )
            )
            or 0
        )

        orders_needing_attention = int(
            self._db.scalar(
                select(func.count(OrderTaskModel.id)).where(
                    or_(
                        OrderTaskModel.requires_attention.is_(True),
                        OrderTaskModel.workflow_state.in_(ATTENTION_STATES),
                    )
                )
            )
            or 0
        )

        pending_approvals = int(
            self._db.scalar(
                select(func.count(ApprovalModel.id)).where(ApprovalModel.status == "pending")
            )
            or 0
        )

        auto_processed_orders = int(
            self._db.scalar(
                select(func.count(OrderTaskModel.id)).where(
                    OrderTaskModel.workflow_state == WorkflowState.COMPLETED.value,
                    OrderTaskModel.requires_attention.is_(False),
                )
            )
            or 0
        )

        sales_orders_created_today = int(
            self._db.scalar(
                select(func.count(SalesOrderModel.id)).where(
                    or_(
                        SalesOrderModel.created_at >= today_start,
                        SalesOrderModel.created_at >= today_start_naive,
                    )
                )
            )
            or 0
        )

        open_conversations = int(
            self._db.scalar(
                select(func.count(ConversationModel.id)).where(
                    ConversationModel.status.in_(("open", "human_takeover", "waiting_customer"))
                )
            )
            or 0
        )

        state_rows = self._db.execute(
            select(OrderTaskModel.workflow_state, func.count(OrderTaskModel.id)).group_by(
                OrderTaskModel.workflow_state
            )
        ).all()
        state_counts = {str(state): int(cnt) for state, cnt in state_rows}

        return {
            "orders_received_today": orders_received_today,
            "orders_needing_attention": orders_needing_attention,
            "pending_approvals": pending_approvals,
            "auto_processed_orders": auto_processed_orders,
            "sales_orders_created_today": sales_orders_created_today,
            "open_conversations": open_conversations,
            "state_counts": state_counts,
        }

    def list_exceptions(
        self, *, limit: int = 50, offset: int = 0
    ) -> tuple[list[dict[str, object]], int]:
        """Return order tasks requiring human review or clarification."""
        condition = or_(
            OrderTaskModel.requires_attention.is_(True),
            OrderTaskModel.workflow_state.in_(ATTENTION_STATES),
        )
        total = int(self._db.scalar(select(func.count(OrderTaskModel.id)).where(condition)) or 0)
        rows = list(
            self._db.scalars(
                select(OrderTaskModel)
                .where(condition)
                .order_by(OrderTaskModel.updated_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        items: list[dict[str, object]] = []
        for task in rows:
            customer_name: str | None = None
            if task.customer_id is not None:
                customer_name = self._db.scalar(
                    select(CustomerModel.name).where(CustomerModel.id == task.customer_id)
                )
            draft_total = self._db.scalar(
                select(OrderDraftModel.total_amount).where(OrderDraftModel.order_task_id == task.id)
            )
            items.append(
                {
                    "order_task_id": task.id,
                    "task_number": task.task_number,
                    "customer_id": task.customer_id,
                    "customer_name": customer_name,
                    "workflow_state": task.workflow_state,
                    "validation_status": task.validation_status,
                    "attention_reason": task.attention_reason,
                    "total_amount": draft_total if draft_total is not None else Decimal("0.00"),
                    "updated_at": task.updated_at,
                }
            )
        return items, total

    def list_activity(self, *, limit: int = 50, offset: int = 0) -> tuple[list[AuditLogModel], int]:
        """Return recent audit activity logs for the operations overview feed."""
        total = int(self._db.scalar(select(func.count(AuditLogModel.id))) or 0)
        rows = list(
            self._db.scalars(
                select(AuditLogModel)
                .order_by(AuditLogModel.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_system_status(self, settings: Settings) -> dict[str, object]:
        """Return sanitized system health and demo mode indicators."""
        db_status = "ok"
        try:
            self._db.execute(text("SELECT 1"))
        except Exception:  # pragma: no cover - defensive runtime check
            db_status = "error"

        wa_mode = settings.whatsapp_mode.strip().lower()
        bridge_status = "simulated"
        if wa_mode == "cloud":
            bridge_status = "configured"
        elif wa_mode == "web_bridge":
            bridge_status = "offline"
            bridge_url = settings.whatsapp_bridge_url.rstrip("/")
            if bridge_url:
                try:
                    resp = httpx.get(f"{bridge_url}/health", timeout=1.5)
                    if resp.status_code < 400:
                        bridge_status = "online"
                except httpx.HTTPError:
                    bridge_status = "offline"

        return {
            "app_env": settings.app_env,
            "database": db_status,
            "ai_provider": settings.ai_provider,
            "whatsapp_mode": settings.whatsapp_mode,
            "whatsapp_bridge": bridge_status,
            "demo_booth_enabled": settings.app_env.strip().lower() != "production",
        }

    def simulate_whatsapp_message(
        self,
        *,
        sender_number: str,
        text_body: str,
        settings: Settings,
        ai_provider: AIProvider,
        sales_order_gateway: SalesOrderGateway,
        actor_id: UUID,
    ) -> dict[str, object]:
        """Simulate an inbound WhatsApp message safely through MessageIntakeService."""
        if settings.app_env.strip().lower() == "production":
            raise AuthorizationError(
                code="DEMO_DISABLED_IN_PRODUCTION",
                message="Demo simulator is disabled in production environments",
            )

        try:
            normalized_sender = normalize_whatsapp_number(sender_number)
        except ValidationAppError:
            normalized_sender = sender_number.strip()

        digits = normalized_sender.lstrip("+")
        mock_wa = MockWhatsAppGateway()
        intake = MessageIntakeService(
            self._db,
            whatsapp=mock_wa,
            ai_provider=ai_provider,
            sales_order_gateway=sales_order_gateway,
            inventory_max_age_minutes=settings.inventory_max_age_minutes,
            quotation_validity_hours=settings.quotation_validity_hours,
            auto_approve_max_total=settings.auto_approve_max_total,
        )
        payload: dict[str, object] = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "demo-booth",
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "messaging_product": "whatsapp",
                                "messages": [
                                    {
                                        "id": f"wamid.booth.{uuid4().hex[:12]}",
                                        "from": digits,
                                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                                        "type": "text",
                                        "text": {"body": text_body.strip()},
                                    }
                                ],
                            },
                        }
                    ],
                }
            ],
        }
        result = intake.process_webhook(payload)
        conv = ConversationRepository(self._db).get_by_thread(
            channel="whatsapp",
            external_thread_id=normalized_sender,
        )
        AuditService(self._db).record(
            actor_type=ActorType.USER,
            actor_id=str(actor_id),
            action="demo.message_simulated",
            entity_type="conversation",
            entity_id=str(conv.id) if conv is not None else normalized_sender,
            details={"sender": normalized_sender, "text": text_body.strip()[:120]},
        )
        self._db.commit()
        return {
            "processed_messages": result.processed_messages,
            "order_task_ids": result.order_task_ids,
            "conversation_id": conv.id if conv is not None else None,
            "reply_texts": [str(item.get("text") or "") for item in mock_wa.store.sent_messages],
        }

    def reset_demo_transactions(
        self,
        *,
        settings: Settings,
        actor_id: UUID,
    ) -> dict[str, int]:
        """Clear transactional demo rows while preserving master data and re-seeding."""
        if settings.app_env.strip().lower() == "production":
            raise AuthorizationError(
                code="DEMO_DISABLED_IN_PRODUCTION",
                message="Demo reset is disabled in production environments",
            )

        # Detach optional FK before deleting order_tasks; preserve append-only audit history.
        self._db.execute(update(AuditLogModel).values(order_task_id=None))
        for model in (
            SalesOrderItemModel,
            SalesOrderModel,
            ApprovalModel,
            CustomerConfirmationModel,
            QuotationModel,
            MessageModel,
            ConversationModel,
            OutboxEventModel,
            ToolExecutionModel,
            WorkflowEventModel,
            OrderItemModel,
            OrderDraftModel,
            OrderTaskModel,
        ):
            self._db.execute(delete(model))
        self._db.commit()

        summary = seed_demo_data(self._db)
        AuditService(self._db).record(
            actor_type=ActorType.USER,
            actor_id=str(actor_id),
            action="demo.reset_completed",
            entity_type="system",
            entity_id="demo_dataset",
            details={"order_tasks": summary.order_tasks},
        )
        self._db.commit()
        return {
            "users": summary.users,
            "products": summary.products,
            "customers": summary.customers,
            "order_tasks": summary.order_tasks,
        }
