"""Customers repository operations."""

from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from modules.customers.infrastructure.models import CustomerModel


class CustomerRepository:
    """Data access layer for customer accounts."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, customer_id: UUID) -> CustomerModel | None:
        """Return customer by UUID."""
        return self._db.get(CustomerModel, customer_id)

    def get_by_code(self, customer_code: str) -> CustomerModel | None:
        """Return customer by unique customer_code."""
        stmt = select(CustomerModel).where(CustomerModel.customer_code == customer_code.strip())
        return self._db.scalar(stmt)

    def find_by_whatsapp(self, normalized_number: str) -> list[CustomerModel]:
        """Return all customer rows matching a normalized WhatsApp number."""
        stmt = (
            select(CustomerModel)
            .where(CustomerModel.whatsapp_number == normalized_number)
            .order_by(CustomerModel.customer_code.asc())
        )
        return list(self._db.scalars(stmt).all())

    def list_customers(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[CustomerModel], int]:
        """Return paginated customers and total count."""
        stmt = select(CustomerModel)
        count_stmt = select(func.count()).select_from(CustomerModel)

        filters = []
        if status:
            filters.append(CustomerModel.status == status)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    CustomerModel.customer_code.ilike(pattern),
                    CustomerModel.name.ilike(pattern),
                    CustomerModel.whatsapp_number.ilike(pattern),
                )
            )
        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int(self._db.scalar(count_stmt) or 0)
        items = list(
            self._db.scalars(
                stmt.order_by(CustomerModel.customer_code.asc()).limit(limit).offset(offset)
            ).all()
        )
        return items, total

    def create(self, customer: CustomerModel) -> CustomerModel:
        """Persist a new customer row."""
        self._db.add(customer)
        self._db.flush()
        return customer

    def mark_whatsapp_conflict(self, normalized_number: str, has_conflict: bool) -> None:
        """Synchronize whatsapp_conflict flag across all rows sharing a number."""
        stmt = (
            update(CustomerModel)
            .where(CustomerModel.whatsapp_number == normalized_number)
            .values(whatsapp_conflict=has_conflict)
        )
        self._db.execute(stmt)
