"""Append-only audit repository (no update or delete operations)."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from modules.audit.infrastructure.models import AuditLogModel
from modules.tenants.application.services import tenant_id_filter
from modules.tenants.infrastructure.models import TenantModel


class AuditRepository:
    """Data access layer for append-only audit logs."""

    def __init__(self, db: Session, tenant: TenantModel | None = None) -> None:
        self._db = db
        self._tenant = tenant

    def append(self, log: AuditLogModel) -> AuditLogModel:
        """Append a new audit record."""
        self._db.add(log)
        self._db.flush()
        return log

    def list_logs(
        self,
        *,
        order_task_id: UUID | None = None,
        entity_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AuditLogModel], int]:
        """Query audit logs chronologically (newest first) or by order task."""
        stmt = select(AuditLogModel)
        count_stmt = select(func.count()).select_from(AuditLogModel)

        filters = []
        if self._tenant is not None:
            filters.append(tenant_id_filter(AuditLogModel.tenant_id, self._tenant))
        if order_task_id is not None:
            filters.append(AuditLogModel.order_task_id == order_task_id)
        if entity_type:
            filters.append(AuditLogModel.entity_type == entity_type)
        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int(self._db.scalar(count_stmt) or 0)
        items = list(
            self._db.scalars(
                stmt.order_by(AuditLogModel.created_at.desc()).limit(limit).offset(offset)
            ).all()
        )
        return items, total

    def list_for_order_chronological(self, order_task_id: UUID) -> list[AuditLogModel]:
        """Return all audit records for an order task in chronological order."""
        stmt = (
            select(AuditLogModel)
            .where(AuditLogModel.order_task_id == order_task_id)
            .order_by(AuditLogModel.created_at.asc())
        )
        return list(self._db.scalars(stmt).all())
