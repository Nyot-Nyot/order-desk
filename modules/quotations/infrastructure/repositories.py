"""Quotations repository operations."""

from typing import TypeVar
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql import Select

from modules.quotations.domain.enums import QuotationStatus
from modules.quotations.infrastructure.models import CustomerConfirmationModel, QuotationModel
from modules.tenants.application.services import tenant_id_filter
from modules.tenants.infrastructure.models import TenantModel

_T = TypeVar("_T")


class QuotationRepository:
    """Data access layer for versioned quotations and customer confirmations."""

    def __init__(self, db: Session, tenant: TenantModel | None = None) -> None:
        self._db = db
        self._tenant = tenant

    def _scoped(
        self,
        stmt: Select[_T],
        column=QuotationModel.tenant_id,  # noqa: ANN001
    ) -> Select[_T]:
        if self._tenant is None:
            return stmt
        return stmt.where(tenant_id_filter(column, self._tenant))

    def get_by_id(self, quotation_id: UUID) -> QuotationModel | None:
        """Fetch quotation by UUID with confirmations loaded."""
        stmt = (
            select(QuotationModel)
            .options(selectinload(QuotationModel.confirmations))
            .execution_options(populate_existing=True)
            .where(QuotationModel.id == quotation_id)
        )
        return self._db.scalar(self._scoped(stmt))

    def get_by_number(self, quotation_number: str) -> QuotationModel | None:
        """Fetch quotation by unique quotation_number."""
        stmt = (
            select(QuotationModel)
            .options(selectinload(QuotationModel.confirmations))
            .execution_options(populate_existing=True)
            .where(QuotationModel.quotation_number == quotation_number.strip())
        )
        return self._db.scalar(self._scoped(stmt))

    def get_latest_for_order(self, order_task_id: UUID) -> QuotationModel | None:
        """Fetch the highest-version quotation for an order task."""
        stmt = (
            select(QuotationModel)
            .options(selectinload(QuotationModel.confirmations))
            .execution_options(populate_existing=True)
            .where(QuotationModel.order_task_id == order_task_id)
            .order_by(QuotationModel.version.desc())
            .limit(1)
        )
        return self._db.scalar(stmt)

    def list_for_order(self, order_task_id: UUID) -> list[QuotationModel]:
        """List all quotation versions for an order task ordered newest first."""
        stmt = (
            select(QuotationModel)
            .options(selectinload(QuotationModel.confirmations))
            .execution_options(populate_existing=True)
            .where(QuotationModel.order_task_id == order_task_id)
            .order_by(QuotationModel.version.desc())
        )
        return list(self._db.scalars(stmt).all())

    def get_max_version(self, order_task_id: UUID) -> int:
        """Return the highest existing quotation version for an order task (or 0)."""
        stmt = select(func.coalesce(func.max(QuotationModel.version), 0)).where(
            QuotationModel.order_task_id == order_task_id
        )
        return int(self._db.scalar(stmt) or 0)

    def supersede_previous(self, order_task_id: UUID) -> list[QuotationModel]:
        """Mark prior active/sent/confirmed quotations for the order task as superseded."""
        stmt = select(QuotationModel).where(
            QuotationModel.order_task_id == order_task_id,
            QuotationModel.status.in_(
                [
                    QuotationStatus.DRAFT.value,
                    QuotationStatus.SENT.value,
                    QuotationStatus.CONFIRMED.value,
                ]
            ),
        )
        prior = list(self._db.scalars(stmt).all())
        for qt in prior:
            qt.status = QuotationStatus.SUPERSEDED.value
        return prior

    def create(self, quotation: QuotationModel) -> QuotationModel:
        """Persist a new quotation version."""
        self._db.add(quotation)
        self._db.flush()
        return quotation

    def get_confirmation_by_key(self, idempotency_key: str) -> CustomerConfirmationModel | None:
        """Fetch confirmation by idempotency_key."""
        stmt = select(CustomerConfirmationModel).where(
            CustomerConfirmationModel.idempotency_key == idempotency_key
        )
        return self._db.scalar(stmt)

    def add_confirmation(
        self, confirmation: CustomerConfirmationModel
    ) -> CustomerConfirmationModel:
        """Persist a customer confirmation record."""
        self._db.add(confirmation)
        self._db.flush()
        return confirmation
