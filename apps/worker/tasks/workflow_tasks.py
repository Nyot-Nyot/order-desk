"""Celery background tasks for durable workflow execution."""

from apps.api.dependencies import get_ai_provider
from modules.workflows.application.services import WorkflowService
from shared.config import get_settings
from shared.database.session import get_session_factory
from shared.queue.celery_app import celery_app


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
    """Publish due transactional outbox events."""
    settings = get_settings()
    factory = get_session_factory(settings)
    with factory() as db:
        published, failed = WorkflowService(db).publish_pending_outbox(lambda _ev: None)
        return {"published": published, "failed": failed}
