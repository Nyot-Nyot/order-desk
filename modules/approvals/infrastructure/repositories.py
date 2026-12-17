"""Approvals repository operations."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from modules.approvals.domain.enums import ApprovalStatus
from modules.approvals.infrastructure.models import ApprovalModel
from modules.tenants.application.services import tenant_id_filter
from modules.tenants.infrastructure.models import TenantModel


class ApprovalRepository:
    """Data access layer for human approval queue."""

    def __init__(self, db: Session, tenant: TenantModel | None = None) -> None:
        self._db = db
        self._tenant = tenant

    def get_by_id(self, approval_id: UUID) -> ApprovalModel | None:
        """Fetch an approval request by UUID."""
        if self._tenant is None:
            return self._db.get(ApprovalModel, approval_id)
        stmt = select(ApprovalModel).where(
            ApprovalModel.id == approval_id,
            tenant_id_filter(ApprovalModel.tenant_id, self._tenant),
        )
        return self._db.scalar(stmt)

    def list_approvals(
        self,
        *,
        status: str | None = None,
        order_task_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ApprovalModel], int]:
        """List approval requests with optional status and order filters."""
        stmt = select(ApprovalModel)
        count_stmt = select(func.count()).select_from(ApprovalModel)

        filters = []
        if self._tenant is not None:
            filters.append(tenant_id_filter(ApprovalModel.tenant_id, self._tenant))
        if status:
            filters.append(ApprovalModel.status == status)
        if order_task_id is not None:
            filters.append(ApprovalModel.order_task_id == order_task_id)
        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int(self._db.scalar(count_stmt) or 0)
        items = list(
            self._db.scalars(
                stmt.order_by(ApprovalModel.created_at.desc()).limit(limit).offset(offset)
            ).all()
        )
        return items, total

    def list_for_order(self, order_task_id: UUID) -> list[ApprovalModel]:
        """Return all approval records for an order task."""
        stmt = (
            select(ApprovalModel)
            .where(ApprovalModel.order_task_id == order_task_id)
            .order_by(ApprovalModel.created_at.asc())
        )
        return list(self._db.scalars(stmt).all())

    def invalidate_outdated(self, *, order_task_id: UUID, current_quotation_id: UUID) -> int:
        """Invalidate pending/approved decisions tied to superseded quotation versions."""
        stmt = select(ApprovalModel).where(
            ApprovalModel.order_task_id == order_task_id,
            ApprovalModel.quotation_id != current_quotation_id,
            ApprovalModel.status.in_([ApprovalStatus.PENDING.value, ApprovalStatus.APPROVED.value]),
        )
        records = list(self._db.scalars(stmt).all())
        for rec in records:
            rec.status = ApprovalStatus.INVALIDATED.value
        return len(records)

    def create(self, approval: ApprovalModel) -> ApprovalModel:
        """Persist a new approval request."""
        self._db.add(approval)
        self._db.flush()
        return approval
