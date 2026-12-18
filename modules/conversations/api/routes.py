"""Conversations API routes for thread listing, takeover, and manual operator replies."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.dependencies import (
    get_ai_provider,
    get_sales_order_gateway,
    get_stt_provider,
    get_whatsapp_gateway,
    require_permission,
)
from modules.agent.application.ports import AIProvider
from modules.conversations.api.schemas import (
    ConversationDetailOut,
    ConversationSummaryOut,
    MessageOut,
    QuickRegisterCustomerRequest,
    SendOperatorMessageRequest,
)
from modules.conversations.application.services import ConversationService
from modules.conversations.infrastructure.models import ConversationModel
from modules.customers.infrastructure.models import CustomerModel
from modules.integrations.stt.ports import STTProvider
from modules.integrations.whatsapp.contracts import WhatsAppGateway
from modules.integrations.whatsapp.policy import MessagingPolicy
from modules.messaging.application.services import MessageIntakeService
from modules.orders.application.ports import SalesOrderGateway
from modules.orders.infrastructure.models import OrderTaskModel
from modules.tenants.application.services import resolve_tenant_for_user
from modules.users.domain.entities import AuthenticatedUser
from shared.config import Settings, get_settings
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/conversations", tags=["conversations"])


def _enrich_conversations(
    db: Session, convs: list[ConversationModel]
) -> tuple[dict[UUID, CustomerModel], dict[UUID, OrderTaskModel]]:
    customer_ids = {c.customer_id for c in convs if c.customer_id is not None}
    conv_ids = [c.id for c in convs]

    customers_by_id: dict[UUID, CustomerModel] = {}
    if customer_ids:
        for cust in db.scalars(select(CustomerModel).where(CustomerModel.id.in_(customer_ids))):
            customers_by_id[cust.id] = cust

    latest_task_by_conv: dict[UUID, OrderTaskModel] = {}
    if conv_ids:
        tasks = list(
            db.scalars(
                select(OrderTaskModel)
                .where(OrderTaskModel.conversation_id.in_(conv_ids))
                .order_by(OrderTaskModel.updated_at.desc())
            ).all()
        )
        for task in tasks:
            if task.conversation_id is not None and task.conversation_id not in latest_task_by_conv:
                latest_task_by_conv[task.conversation_id] = task

    return customers_by_id, latest_task_by_conv


def _to_summary(
    conv: ConversationModel,
    *,
    customers_by_id: dict[UUID, CustomerModel],
    latest_task_by_conv: dict[UUID, OrderTaskModel],
) -> ConversationSummaryOut:
    cust = customers_by_id.get(conv.customer_id) if conv.customer_id else None
    task = latest_task_by_conv.get(conv.id)
    preview: str | None = None
    if conv.messages:
        last_msg = conv.messages[-1]
        raw_text = last_msg.content.get("text")
        if isinstance(raw_text, str):
            preview = raw_text[:140]
    return ConversationSummaryOut(
        id=conv.id,
        customer_id=conv.customer_id,
        customer_name=cust.name if cust else None,
        customer_code=cust.customer_code if cust else None,
        channel=conv.channel,
        external_thread_id=conv.external_thread_id,
        status=conv.status,
        unread_count=conv.unread_count,
        last_message_at=conv.last_message_at,
        last_message_preview=preview,
        active_order_task_id=task.id if task else None,
        active_order_task_number=task.task_number if task else None,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


def _to_detail(db: Session, conv: ConversationModel) -> ConversationDetailOut:
    customers_by_id, latest_task_by_conv = _enrich_conversations(db, [conv])
    summary = _to_summary(
        conv,
        customers_by_id=customers_by_id,
        latest_task_by_conv=latest_task_by_conv,
    )
    return ConversationDetailOut(
        **summary.model_dump(),
        messages=[MessageOut.model_validate(m) for m in conv.messages],
    )


@router.get("", response_model=ApiResponse[PaginatedData[ConversationSummaryOut]])
def list_conversations(
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_CONVERSATIONS))],
    db: Annotated[Session, Depends(get_db)],
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ApiResponse[PaginatedData[ConversationSummaryOut]]:
    """List WhatsApp/messaging conversation threads ordered by recent activity."""
    items, total = ConversationService(
        db, tenant=resolve_tenant_for_user(db, _user.id)
    ).list_conversations(
        status=status,
        limit=limit,
        offset=offset,
    )
    customers_by_id, latest_task_by_conv = _enrich_conversations(db, items)
    return ok(
        PaginatedData(
            items=[
                _to_summary(
                    item,
                    customers_by_id=customers_by_id,
                    latest_task_by_conv=latest_task_by_conv,
                )
                for item in items
            ],
            meta=PaginatedMeta(total=total, limit=limit, offset=offset),
        )
    )


@router.get("/{conversation_id}", response_model=ApiResponse[ConversationDetailOut])
def get_conversation(
    conversation_id: UUID,
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_CONVERSATIONS))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[ConversationDetailOut]:
    """Fetch conversation thread and chronological message history."""
    conv = ConversationService(db, tenant=resolve_tenant_for_user(db, _user.id)).get_conversation(
        conversation_id
    )
    return ok(_to_detail(db, conv))


@router.post("/{conversation_id}/takeover", response_model=ApiResponse[ConversationDetailOut])
def takeover_conversation(
    conversation_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_CONVERSATIONS))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[ConversationDetailOut]:
    """Switch conversation into human_takeover mode so AI stops auto-replying."""
    conv = ConversationService(db, tenant=resolve_tenant_for_user(db, user.id)).takeover(
        conversation_id, operator=user
    )
    return ok(_to_detail(db, conv))


@router.post("/{conversation_id}/release", response_model=ApiResponse[ConversationDetailOut])
def release_conversation_takeover(
    conversation_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_CONVERSATIONS))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[ConversationDetailOut]:
    """Release human takeover and return conversation to automated AI handling."""
    conv = ConversationService(db, tenant=resolve_tenant_for_user(db, user.id)).release_takeover(
        conversation_id, operator=user
    )
    return ok(_to_detail(db, conv))


@router.post("/{conversation_id}/messages", response_model=ApiResponse[MessageOut])
def send_operator_message(
    conversation_id: UUID,
    body: SendOperatorMessageRequest,
    user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_CONVERSATIONS))],
    db: Annotated[Session, Depends(get_db)],
    whatsapp: Annotated[WhatsAppGateway, Depends(get_whatsapp_gateway)],
) -> ApiResponse[MessageOut]:
    """Send a manual outbound reply as a human operator via WhatsApp."""
    msg = ConversationService(
        db, whatsapp=whatsapp, tenant=resolve_tenant_for_user(db, user.id)
    ).send_operator_message(
        conversation_id,
        text=body.text,
        operator=user,
        order_task_id=body.order_task_id,
    )
    return ok(MessageOut.model_validate(msg))


@router.post("/{conversation_id}/quick-register", response_model=ApiResponse[ConversationDetailOut])
def quick_register_conversation_customer(
    conversation_id: UUID,
    body: QuickRegisterCustomerRequest,
    user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.MANAGE_CUSTOMERS))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    whatsapp: Annotated[WhatsAppGateway, Depends(get_whatsapp_gateway)],
    ai_provider: Annotated[AIProvider, Depends(get_ai_provider)],
    sales_order_gateway: Annotated[SalesOrderGateway, Depends(get_sales_order_gateway)],
    stt_provider: Annotated[STTProvider, Depends(get_stt_provider)],
) -> ApiResponse[ConversationDetailOut]:
    """Register an unknown WhatsApp visitor inline and reprocess their latest order."""
    # Tenant guard: the conversation must belong to the caller's tenant.
    ConversationService(db, tenant=resolve_tenant_for_user(db, user.id)).get_conversation(
        conversation_id
    )
    intake = MessageIntakeService(
        db,
        whatsapp=whatsapp,
        ai_provider=ai_provider,
        sales_order_gateway=sales_order_gateway,
        stt_provider=stt_provider,
        inventory_max_age_minutes=settings.inventory_max_age_minutes,
        quotation_validity_hours=settings.quotation_validity_hours,
        auto_approve_max_total=settings.auto_approve_max_total,
        policy=MessagingPolicy.from_settings(settings),
        allow_demo_self_onboarding=settings.app_env.strip().lower() != "production",
        tenant=resolve_tenant_for_user(db, user.id),
        nudge_exclude_numbers=settings.whatsapp_nudge_exclude_numbers_list,
    )
    conv = intake.quick_register_customer(
        conversation_id=conversation_id,
        name=body.name,
        delivery_address=body.delivery_address,
        reprocess_last_order=body.reprocess_last_order,
        actor_id=user.id,
    )
    return ok(_to_detail(db, conv))
