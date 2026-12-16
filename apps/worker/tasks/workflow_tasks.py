"""Celery background tasks for durable workflow execution."""

from apps.api.dependencies import get_ai_provider
from modules.integrations.whatsapp.adapter import MockWhatsAppGateway, WhatsAppCloudAdapter
from modules.integrations.whatsapp.contracts import OutboundSendResult
from modules.orders.infrastructure.models import OrderTaskModel
from modules.workflows.application.services import WorkflowService
from modules.workflows.infrastructure.models import OutboxEventModel
from shared.config import get_settings
from shared.database.session import get_session_factory
from shared.queue.celery_app import celery_app


def _provide_whatsapp_gateway(settings) -> object:
    """Build the configured WhatsAppGateway adapter for Celery background jobs."""
    if settings.whatsapp_mode.strip().lower() == "cloud":
        return WhatsAppCloudAdapter(settings)
    return MockWhatsAppGateway(app_secret=settings.whatsapp_app_secret)


def _publish_outbox_event(db, whatsapp, event: OutboxEventModel) -> None:
    """Publish a single due outbox event through the WhatsApp gateway.

    Only WhatsApp-addressable event types (clarification.requested,
    quotation.ready) produce outbound messages. Other event types are
    acknowledged as published without a side-effect so the outbox row can
    advance past them deterministically.
    """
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
    if event.event_type == "clarification.requested":
        text = str(event.payload.get("message") or "")
    elif event.event_type == "quotation.ready":
        order_task_id = event.payload.get("order_task_id") or str(
            event.order_task_id or ""
        )
        text = f"Pesanan {order_task_id} telah tervalidasi dan siap untuk dikonfirmasi."

    if not recipient or not text:
        return

    result: OutboundSendResult = whatsapp.send_text(recipient, text)
    if result.status != "sent" and result.error_message:
        raise RuntimeError(result.error_message or "WhatsApp send failed")


@celery_app.task(name="orderdesk.workflows.process_customer_reply")
def process_customer_reply_task(
    order_task_id: str,
    message: str,
    idempotency_key: str,
) -> dict[str, object]:
    """Resume a waiting_for_customer workflow from persisted PostgreSQL state."""
    settings = get_settings()
    factory = get_session_factory(settings)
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
        return {
            "order_task_id": str(result.task.id),
            "workflow_state": result.task.workflow_state,
            "deduplicated": result.deduplicated,
        }


@celery_app.task(name="orderdesk.workflows.expire_timed_out")
def expire_timed_out_workflows_task() -> dict[str, int]:
    """Expire waiting_for_customer workflows whose deadline has passed."""
    settings = get_settings()
    factory = get_session_factory(settings)
    with factory() as db:
        expired = WorkflowService(db).expire_timed_out_workflows()
        return {"expired_count": len(expired)}


@celery_app.task(name="orderdesk.workflows.publish_outbox")
def publish_pending_outbox_task() -> dict[str, int]:
    """Publish due transactional outbox events via the configured WhatsAppGateway."""
    settings = get_settings()
    factory = get_session_factory(settings)
    with factory() as db:
        whatsapp = _provide_whatsapp_gateway(settings)
        published, failed = WorkflowService(db).publish_pending_outbox(
            lambda ev: _publish_outbox_event(db, whatsapp, ev)
        )
        return {"published": published, "failed": failed}
