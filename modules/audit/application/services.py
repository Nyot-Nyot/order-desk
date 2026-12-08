"""Append-only Audit service."""

from uuid import UUID

from sqlalchemy.orm import Session

from modules.audit.domain.enums import ActorType
from modules.audit.infrastructure.models import AuditLogModel
from modules.audit.infrastructure.repositories import AuditRepository


class AuditService:
    """Records immutable audit trail entries inside the caller's transaction."""

    def __init__(self, db: Session, repo: AuditRepository | None = None) -> None:
        self._db = db
        self._repo = repo or AuditRepository(db)

    def record(
        self,
        *,
        actor_type: ActorType,
        action: str,
        entity_type: str,
        entity_id: str,
        order_task_id: UUID | None = None,
        actor_id: str | None = None,
        details: dict[str, object] | None = None,
    ) -> AuditLogModel:
        """Append an audit log entry (flushed in current transaction)."""
        entry = AuditLogModel(
            order_task_id=order_task_id,
            actor_type=actor_type.value,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details or {},
        )
        return self._repo.append(entry)

    def list_logs(
        self,
        *,
        order_task_id: UUID | None = None,
        entity_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AuditLogModel], int]:
        """List audit logs with optional filtering."""
        return self._repo.list_logs(
            order_task_id=order_task_id,
            entity_type=entity_type,
            limit=limit,
            offset=offset,
        )

    def list_for_order(self, order_task_id: UUID) -> list[AuditLogModel]:
        """Return chronological audit trail for a single order task."""
        return self._repo.list_for_order_chronological(order_task_id)
