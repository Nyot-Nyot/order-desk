"""Celery application configuration backed by Redis (TDD Section 3.5 & 16.2)."""

from celery import Celery

from shared.config import get_settings


def create_celery_app() -> Celery:
    """Create and configure Celery app for background worker and scheduler."""
    settings = get_settings()
    app = Celery(
        "orderdesk",
        broker=settings.celery_broker_url,
        backend=settings.celery_result_backend,
        include=["apps.worker.tasks.workflow_tasks"],
    )
    app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="Asia/Jakarta",
        enable_utc=True,
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        beat_schedule={
            "expire-timed-out-workflows": {
                "task": "orderdesk.workflows.expire_timed_out",
                "schedule": 300.0,
            },
            "publish-pending-outbox": {
                "task": "orderdesk.workflows.publish_outbox",
                "schedule": 15.0,
            },
        },
    )
    return app


celery_app = create_celery_app()
