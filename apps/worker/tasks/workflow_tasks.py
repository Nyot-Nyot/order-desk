"""Celery background tasks for durable workflow execution."""

import time
from uuid import uuid4

from apps.api.dependencies import get_ai_provider
from modules.integrations.whatsapp.contracts import OutboundSendResult
from modules.integrations.whatsapp.factory import build_whatsapp_gateway
from modules.integrations.whatsapp.policy import MessagingPolicy
from modules.integrations.whatsapp.runtime import resolve_whatsapp_settings
from modules.orders.infrastructure.models import OrderTaskModel
from modules.workflows.application.services import WorkflowService
from modules.workflows.infrastructure.models import OutboxEventModel
from shared.config import get_settings
from shared.database.session import get_session_factory
from shared.logging import bind_request_id, get_logger, reset_request_id
from shared.queue.celery_app import celery_app

logger = get_logger("orderdesk.worker")


def _provide_whatsapp_gateway(settings, db=None) -> object:
    """Build the configured WhatsAppGateway adapter for Celery background jobs."""
    effective = resolve_whatsapp_settings(settings, db) if db is not None else settings
    return build_whatsapp_gateway(effective)


def _publish_outbox_event(db, whatsapp, event: OutboxEventModel) -> None:
    """Publish a single due outbox event through the WhatsApp gateway.

    Only WhatsApp-addressable event types (clarification.requested,
    quotation.ready) produce outbound messages. Other event types are
    acknowledged as published without a side-effect so the outbox row can
    advance past them deterministically.
    """
    settings = get_settings()
    policy = MessagingPolicy.from_settings(settings)
    task: OrderTaskModel | None = None
    if event.order_task_id is not None:
        task = db.get(OrderTaskModel, event.order_task_id)

    recipient: str | None = None
    if task is not None and task.customer_id is not None:
        from modules.customers.infrastructure.models import CustomerModel

        customer = db.get(CustomerModel, task.customer_id)
        if customer is not None:
            recipient = customer.whatsapp_number

    text: str | None = None
    template_kind: str | None = None
    if event.event_type == "clarification.requested":
        text = str(event.payload.get("message") or "")
        template_kind = "clarification"
    elif event.event_type == "quotation.ready":
        order_task_id = event.payload.get("order_task_id") or str(event.order_task_id or "")
        text = f"Pesanan {order_task_id} telah tervalidasi dan siap untuk dikonfirmasi."
        template_kind = "quotation"

    if not recipient or not text:
        return

    effective_whatsapp = whatsapp
    if task is not None and task.tenant_id is not None:
        effective_settings = resolve_whatsapp_settings(settings, db, tenant_id=task.tenant_id)
        effective_whatsapp = build_whatsapp_gateway(effective_settings)

    result: OutboundSendResult = _deliver_outbound(
        whatsapp=effective_whatsapp,
        recipient=recipient,
        text=text,
        template_kind=template_kind,
        policy=policy,
        db=db,
        task=task,
    )
    if result.status != "sent" and result.error_message:
        raise RuntimeError(result.error_message or "WhatsApp send failed")


def _deliver_outbound(
    *,
    whatsapp,
    recipient: str,
    text: str,
    template_kind: str | None,
    policy: MessagingPolicy,
    db,
    task: OrderTaskModel | None,
) -> OutboundSendResult:
    """Send an outbox message, switching to an approved template when required."""
    if template_kind is not None and task is not None and task.conversation_id is not None:
        from modules.conversations.infrastructure.repositories import ConversationRepository

        last_inbound = ConversationRepository(db).get_last_inbound_at(task.conversation_id)
        if policy.window_expired(last_inbound):
            template_name = policy.template_for(template_kind)
            if template_name:
                template_result: OutboundSendResult = whatsapp.send_template(
                    recipient,
                    template_name,
                    policy.template_language(),
                    [text],
                )
                if template_result.status == "sent":
                    return template_result
                fallback: OutboundSendResult = whatsapp.send_text(recipient, text)
                if fallback.status == "sent":
                    return fallback
                return OutboundSendResult(
                    external_message_id=None,
                    status="failed",
                    error_message=(
                        f"template '{template_name}' failed: {template_result.error_message}; "
                        f"free-form fallback failed: {fallback.error_message}"
                    ),
                    error_code=template_result.error_code,
                )
    result: OutboundSendResult = whatsapp.send_text(recipient, text)
    return result


@celery_app.task(name="orderdesk.workflows.process_customer_reply")
def process_customer_reply_task(
    order_task_id: str,
    message: str,
    idempotency_key: str,
) -> dict[str, object]:
    """Resume a waiting_for_customer workflow from persisted PostgreSQL state."""
    settings = get_settings()
    factory = get_session_factory(settings)
    token = bind_request_id(f"celery:{order_task_id}")
    started = time.perf_counter()
    try:
        with factory() as db:
            service = WorkflowService(
                db,
                ai_provider=get_ai_provider(settings),
                inventory_max_age_minutes=settings.inventory_max_age_minutes,
            )
            result = service.handle_customer_reply(
                order_task_id,
                message=message,
                idempotency_key=idempotency_key,
            )
            logger.info(
                "workflow_resumed",
                extra={
                    "order_task_id": order_task_id,
                    "workflow_state": result.task.workflow_state,
                    "deduplicated": result.deduplicated,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )
            return {
                "order_task_id": str(result.task.id),
                "workflow_state": result.task.workflow_state,
                "deduplicated": result.deduplicated,
            }
    finally:
        reset_request_id(token)


@celery_app.task(name="orderdesk.workflows.expire_timed_out")
def expire_timed_out_workflows_task() -> dict[str, int]:
    """Expire waiting_for_customer workflows whose deadline has passed."""
    settings = get_settings()
    factory = get_session_factory(settings)
    token = bind_request_id(f"celery:expire:{uuid4().hex[:8]}")
    try:
        with factory() as db:
            expired = WorkflowService(db).expire_timed_out_workflows()
            logger.info(
                "workflows_expired",
                extra={"expired_count": len(expired)},
            )
            return {"expired_count": len(expired)}
    finally:
        reset_request_id(token)


@celery_app.task(name="orderdesk.workflows.publish_outbox")
def publish_pending_outbox_task() -> dict[str, int]:
    """Publish due transactional outbox events via the configured WhatsAppGateway."""
    settings = get_settings()
    factory = get_session_factory(settings)
    token = bind_request_id(f"celery:outbox:{uuid4().hex[:8]}")
    try:
        with factory() as db:
            whatsapp = _provide_whatsapp_gateway(settings, db=db)
            published, failed = WorkflowService(db).publish_pending_outbox(
                lambda ev: _publish_outbox_event(db, whatsapp, ev)
            )
            logger.info(
                "outbox_published",
                extra={"published": published, "failed": failed},
            )
            return {"published": published, "failed": failed}
    finally:
        reset_request_id(token)
