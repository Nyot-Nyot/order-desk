"""Customers repository operations."""

from typing import Any, TypeVar, cast
from uuid import UUID

from sqlalchemy import Delete, delete, func, or_, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select

from modules.approvals.infrastructure.models import ApprovalModel
from modules.audit.infrastructure.models import AuditLogModel
from modules.conversations.infrastructure.models import ConversationModel, MessageModel
from modules.customers.infrastructure.models import CustomerModel
from modules.orders.infrastructure.models import (
    OrderDraftModel,
    OrderItemModel,
    OrderTaskModel,
    SalesOrderItemModel,
    SalesOrderModel,
)
from modules.quotations.infrastructure.models import CustomerConfirmationModel, QuotationModel
from modules.tenants.application.services import tenant_id_filter
from modules.tenants.infrastructure.models import TenantModel
from modules.workflows.infrastructure.models import (
    OutboxEventModel,
    ToolExecutionModel,
    WorkflowEventModel,
)

_T = TypeVar("_T")


class CustomerRepository:
    """Data access layer for customer accounts."""

    def __init__(self, db: Session, tenant: TenantModel | None = None) -> None:
        self._db = db
        self._tenant = tenant

    def _scoped(
        self,
        stmt: Select[_T],
        column=CustomerModel.tenant_id,  # noqa: ANN001
    ) -> Select[_T]:
        if self._tenant is None:
            return stmt
        return stmt.where(tenant_id_filter(column, self._tenant))

    def get_by_id(self, customer_id: UUID) -> CustomerModel | None:
        """Return customer by UUID."""
        if self._tenant is None:
            return self._db.get(CustomerModel, customer_id)
        stmt = select(CustomerModel).where(
            CustomerModel.id == customer_id,
            tenant_id_filter(CustomerModel.tenant_id, self._tenant),
        )
        return self._db.scalar(stmt)

    def get_by_code(self, customer_code: str) -> CustomerModel | None:
        """Return customer by unique customer_code."""
        stmt = select(CustomerModel).where(CustomerModel.customer_code == customer_code.strip())
        return self._db.scalar(self._scoped(stmt))

    def find_by_whatsapp(self, normalized_number: str) -> list[CustomerModel]:
        """Return all customer rows matching a normalized WhatsApp number."""
        stmt = (
            select(CustomerModel)
            .where(CustomerModel.whatsapp_number == normalized_number)
            .order_by(CustomerModel.customer_code.asc())
        )
        return list(self._db.scalars(self._scoped(stmt)).all())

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
        if self._tenant is not None:
            filters.append(tenant_id_filter(CustomerModel.tenant_id, self._tenant))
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

    def count_transaction_references(self, customer_id: UUID) -> dict[str, int]:
        """Count rows that permanently reference this customer (FK RESTRICT)."""
        counts: dict[str, int] = {}
        for label, model in (
            ("order_tasks", OrderTaskModel),
            ("order_drafts", OrderDraftModel),
            ("quotations", QuotationModel),
            ("sales_orders", SalesOrderModel),
        ):
            customer_column = model.__table__.c.customer_id
            stmt = select(func.count()).select_from(model).where(customer_column == customer_id)
            counts[label] = int(self._db.scalar(stmt) or 0)
        return counts

    def delete(self, customer: CustomerModel) -> None:
        """Delete a customer row (flushed; caller commits)."""
        self._db.delete(customer)
        self._db.flush()

    def delete_customer_tree(self, customer_id: UUID) -> dict[str, int]:
        """Delete every transactional row belonging to a customer (demo force-delete).

        Order respects RESTRICT foreign keys: sales-order lines and sales
        orders first, then confirmations/approvals/quotations, then chat
        rows, then workflow rows, and finally tasks/drafts. Audit rows are
        preserved with their order link detached (same pattern as demo reset).
        Returns per-table deleted row counts. Caller deletes the customer
        row itself and commits.
        """
        task_ids = (
            select(OrderTaskModel.id)
            .where(OrderTaskModel.__table__.c.customer_id == customer_id)
            .subquery()
        )
        quotation_ids = (
            select(QuotationModel.id)
            .where(QuotationModel.__table__.c.customer_id == customer_id)
            .subquery()
        )
        sales_order_ids = (
            select(SalesOrderModel.id)
            .where(SalesOrderModel.__table__.c.customer_id == customer_id)
            .subquery()
        )
        draft_ids = (
            select(OrderDraftModel.id)
            .where(OrderDraftModel.__table__.c.customer_id == customer_id)
            .subquery()
        )
        conversation_ids = (
            select(ConversationModel.id)
            .where(ConversationModel.customer_id == customer_id)
            .subquery()
        )

        counts: dict[str, int] = {}

        def _delete(label: str, stmt: Delete) -> None:
            result = cast("CursorResult[Any]", self._db.execute(stmt))
            counts[label] = int(result.rowcount or 0)

        self._db.execute(
            update(AuditLogModel)
            .where(AuditLogModel.order_task_id.in_(select(task_ids.c.id)))
            .values(order_task_id=None)
        )
        _delete(
            "sales_order_items",
            delete(SalesOrderItemModel).where(
                SalesOrderItemModel.sales_order_id.in_(select(sales_order_ids.c.id))
            ),
        )
        _delete(
            "sales_orders",
            delete(SalesOrderModel).where(SalesOrderModel.__table__.c.customer_id == customer_id),
        )
        _delete(
            "customer_confirmations",
            delete(CustomerConfirmationModel).where(
                or_(
                    CustomerConfirmationModel.order_task_id.in_(select(task_ids.c.id)),
                    CustomerConfirmationModel.quotation_id.in_(select(quotation_ids.c.id)),
                )
            ),
        )
        _delete(
            "approvals",
            delete(ApprovalModel).where(ApprovalModel.order_task_id.in_(select(task_ids.c.id))),
        )
        _delete(
            "quotations",
            delete(QuotationModel).where(QuotationModel.__table__.c.customer_id == customer_id),
        )
        _delete(
            "messages",
            delete(MessageModel).where(
                MessageModel.conversation_id.in_(select(conversation_ids.c.id))
            ),
        )
        _delete(
            "conversations",
            delete(ConversationModel).where(ConversationModel.customer_id == customer_id),
        )
        _delete(
            "workflow_events",
            delete(WorkflowEventModel).where(
                WorkflowEventModel.order_task_id.in_(select(task_ids.c.id))
            ),
        )
        _delete(
            "tool_executions",
            delete(ToolExecutionModel).where(
                ToolExecutionModel.order_task_id.in_(select(task_ids.c.id))
            ),
        )
        _delete(
            "outbox_events",
            delete(OutboxEventModel).where(
                OutboxEventModel.order_task_id.in_(select(task_ids.c.id))
            ),
        )
        _delete(
            "order_items",
            delete(OrderItemModel).where(OrderItemModel.order_draft_id.in_(select(draft_ids.c.id))),
        )
        _delete(
            "order_drafts",
            delete(OrderDraftModel).where(OrderDraftModel.__table__.c.customer_id == customer_id),
        )
        _delete(
            "order_tasks",
            delete(OrderTaskModel).where(OrderTaskModel.__table__.c.customer_id == customer_id),
        )
        return counts

    def mark_whatsapp_conflict(self, normalized_number: str, has_conflict: bool) -> None:
        """Synchronize whatsapp_conflict flag across all rows sharing a number."""
        stmt = (
            update(CustomerModel)
            .where(CustomerModel.whatsapp_number == normalized_number)
            .values(whatsapp_conflict=has_conflict)
        )
        if self._tenant is not None:
            stmt = stmt.where(tenant_id_filter(CustomerModel.tenant_id, self._tenant))
        self._db.execute(stmt)
