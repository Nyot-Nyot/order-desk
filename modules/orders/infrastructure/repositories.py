"""Orders repository operations."""

from typing import TypeVar
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql import Select

from modules.customers.infrastructure.models import CustomerModel
from modules.orders.infrastructure.models import (
    OrderDraftModel,
    OrderTaskModel,
    SalesOrderModel,
)
from modules.tenants.application.services import tenant_id_filter
from modules.tenants.infrastructure.models import TenantModel

_T = TypeVar("_T")


class OrderRepository:
    """Data access layer for order tasks, drafts, and items."""

    def __init__(self, db: Session, tenant: TenantModel | None = None) -> None:
        self._db = db
        self._tenant = tenant

    def _scoped(
        self,
        stmt: Select[_T],
        column=OrderTaskModel.tenant_id,  # noqa: ANN001
    ) -> Select[_T]:
        if self._tenant is None:
            return stmt
        return stmt.where(tenant_id_filter(column, self._tenant))

    def get_task_by_id(self, task_id: UUID) -> OrderTaskModel | None:
        """Fetch an order task with its draft and items eagerly loaded."""
        stmt = (
            select(OrderTaskModel)
            .options(selectinload(OrderTaskModel.draft).selectinload(OrderDraftModel.items))
            .where(OrderTaskModel.id == task_id)
        )
        return self._db.scalar(self._scoped(stmt))

    def get_task_by_number(self, task_number: str) -> OrderTaskModel | None:
        """Fetch an order task by unique task_number."""
        stmt = (
            select(OrderTaskModel)
            .options(selectinload(OrderTaskModel.draft).selectinload(OrderDraftModel.items))
            .where(OrderTaskModel.task_number == task_number.strip())
        )
        return self._db.scalar(self._scoped(stmt))

    def list_tasks(
        self,
        *,
        workflow_state: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[OrderTaskModel], int]:
        """List order tasks with optional state and search filters."""
        stmt = select(OrderTaskModel).options(
            selectinload(OrderTaskModel.draft).selectinload(OrderDraftModel.items)
        )
        count_stmt = select(func.count()).select_from(OrderTaskModel)

        filters = []
        if self._tenant is not None:
            filters.append(tenant_id_filter(OrderTaskModel.tenant_id, self._tenant))
        if workflow_state:
            filters.append(OrderTaskModel.workflow_state == workflow_state)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            customer_stmt = select(CustomerModel.id).where(
                or_(
                    CustomerModel.name.ilike(pattern),
                    CustomerModel.customer_code.ilike(pattern),
                )
            )
            if self._tenant is not None:
                customer_stmt = customer_stmt.where(
                    tenant_id_filter(CustomerModel.tenant_id, self._tenant)
                )
            customer_ids = customer_stmt
            filters.append(
                or_(
                    OrderTaskModel.task_number.ilike(pattern),
                    OrderTaskModel.customer_id.in_(customer_ids),
                )
            )
        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int(self._db.scalar(count_stmt) or 0)
        items = list(
            self._db.scalars(
                stmt.order_by(OrderTaskModel.created_at.desc()).limit(limit).offset(offset)
            ).all()
        )
        return items, total

    def create_task(self, task: OrderTaskModel) -> OrderTaskModel:
        """Persist a new order task (and cascaded draft/items)."""
        self._db.add(task)
        self._db.flush()
        return task


class SalesOrderRepository:
    """Data access layer for finalized sales orders."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, sales_order_id: UUID) -> SalesOrderModel | None:
        """Fetch sales order by UUID with items."""
        stmt = (
            select(SalesOrderModel)
            .options(selectinload(SalesOrderModel.items))
            .where(SalesOrderModel.id == sales_order_id)
        )
        return self._db.scalar(stmt)

    def get_by_order_task(self, order_task_id: UUID) -> SalesOrderModel | None:
        """Fetch sales order by order_task_id."""
        stmt = (
            select(SalesOrderModel)
            .options(selectinload(SalesOrderModel.items))
            .where(SalesOrderModel.order_task_id == order_task_id)
        )
        return self._db.scalar(stmt)

    def get_by_idempotency_key(self, idempotency_key: str) -> SalesOrderModel | None:
        """Fetch sales order by idempotency_key."""
        stmt = (
            select(SalesOrderModel)
            .options(selectinload(SalesOrderModel.items))
            .where(SalesOrderModel.idempotency_key == idempotency_key)
        )
        return self._db.scalar(stmt)

    def get_by_order_number(self, order_number: str) -> SalesOrderModel | None:
        """Fetch sales order by unique order_number."""
        stmt = (
            select(SalesOrderModel)
            .options(selectinload(SalesOrderModel.items))
            .where(SalesOrderModel.order_number == order_number.strip())
        )
        return self._db.scalar(stmt)

    def create(self, sales_order: SalesOrderModel) -> SalesOrderModel:
        """Persist a finalized sales order and its items."""
        self._db.add(sales_order)
        self._db.flush()
        return sales_order
