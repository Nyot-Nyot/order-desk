"""Celery application configuration backed by Redis (TDD Section 3.5 & 16.2)."""

from celery import Celery
from celery.signals import setup_logging

from shared.config import get_settings
from shared.logging import configure_logging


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
        task_track_started=True,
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

    @setup_logging.connect
    def _configure_worker_logging(**_kwargs: object) -> None:
        """Keep worker logs structured and correlated with request ids."""
        configure_logging(
            level="DEBUG" if settings.app_debug else "INFO",
            json_output=not settings.app_debug,
            force=True,
        )

    return app


celery_app = create_celery_app()
