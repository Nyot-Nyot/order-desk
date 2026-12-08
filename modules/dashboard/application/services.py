"""Dashboard metrics, exception queue, and activity feed read service."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from modules.approvals.infrastructure.models import ApprovalModel
from modules.audit.infrastructure.models import AuditLogModel
from modules.conversations.infrastructure.models import ConversationModel
from modules.customers.infrastructure.models import CustomerModel
from modules.orders.domain.rules import WorkflowState
from modules.orders.infrastructure.models import OrderDraftModel, OrderTaskModel, SalesOrderModel

ATTENTION_STATES = (
    WorkflowState.HUMAN_REQUIRED.value,
    WorkflowState.WAITING_FOR_CUSTOMER.value,
    WorkflowState.BLOCKED.value,
    WorkflowState.FAILED.value,
)


class DashboardService:
    """Computes operational KPIs, exception queues, and recent audit activity."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_summary(self) -> dict[str, object]:
        """Return overview metrics for TDD 11.8 GET /dashboard/summary."""
        today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        today_start_naive = today_start.replace(tzinfo=None)

        orders_received_today = int(
            self._db.scalar(
                select(func.count(OrderTaskModel.id)).where(
                    or_(
                        OrderTaskModel.created_at >= today_start,
                        OrderTaskModel.created_at >= today_start_naive,
                    )
                )
            )
            or 0
        )

        orders_needing_attention = int(
            self._db.scalar(
                select(func.count(OrderTaskModel.id)).where(
                    or_(
                        OrderTaskModel.requires_attention.is_(True),
                        OrderTaskModel.workflow_state.in_(ATTENTION_STATES),
                    )
                )
            )
            or 0
        )

        pending_approvals = int(
            self._db.scalar(
                select(func.count(ApprovalModel.id)).where(ApprovalModel.status == "pending")
            )
            or 0
        )

        auto_processed_orders = int(
            self._db.scalar(
                select(func.count(OrderTaskModel.id)).where(
                    OrderTaskModel.workflow_state == WorkflowState.COMPLETED.value,
                    OrderTaskModel.requires_attention.is_(False),
                )
            )
            or 0
        )

        sales_orders_created_today = int(
            self._db.scalar(
                select(func.count(SalesOrderModel.id)).where(
                    or_(
                        SalesOrderModel.created_at >= today_start,
                        SalesOrderModel.created_at >= today_start_naive,
                    )
                )
            )
            or 0
        )

        open_conversations = int(
            self._db.scalar(
                select(func.count(ConversationModel.id)).where(
                    ConversationModel.status.in_(("open", "human_takeover"))
                )
            )
            or 0
        )

        state_rows = self._db.execute(
            select(OrderTaskModel.workflow_state, func.count(OrderTaskModel.id)).group_by(
                OrderTaskModel.workflow_state
            )
        ).all()
        state_counts = {str(state): int(cnt) for state, cnt in state_rows}

        return {
            "orders_received_today": orders_received_today,
            "orders_needing_attention": orders_needing_attention,
            "pending_approvals": pending_approvals,
            "auto_processed_orders": auto_processed_orders,
            "sales_orders_created_today": sales_orders_created_today,
            "open_conversations": open_conversations,
            "state_counts": state_counts,
        }

    def list_exceptions(
        self, *, limit: int = 50, offset: int = 0
    ) -> tuple[list[dict[str, object]], int]:
        """Return order tasks requiring human review or clarification."""
        condition = or_(
            OrderTaskModel.requires_attention.is_(True),
            OrderTaskModel.workflow_state.in_(ATTENTION_STATES),
        )
        total = int(self._db.scalar(select(func.count(OrderTaskModel.id)).where(condition)) or 0)
        rows = list(
            self._db.scalars(
                select(OrderTaskModel)
                .where(condition)
                .order_by(OrderTaskModel.updated_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        items: list[dict[str, object]] = []
        for task in rows:
            customer_name: str | None = None
            if task.customer_id is not None:
                customer_name = self._db.scalar(
                    select(CustomerModel.name).where(CustomerModel.id == task.customer_id)
                )
            draft_total = self._db.scalar(
                select(OrderDraftModel.total_amount).where(OrderDraftModel.order_task_id == task.id)
            )
            items.append(
                {
                    "order_task_id": task.id,
                    "task_number": task.task_number,
                    "customer_id": task.customer_id,
                    "customer_name": customer_name,
                    "workflow_state": task.workflow_state,
                    "validation_status": task.validation_status,
                    "attention_reason": task.attention_reason,
                    "total_amount": draft_total if draft_total is not None else Decimal("0.00"),
                    "updated_at": task.updated_at,
                }
            )
        return items, total

    def list_activity(self, *, limit: int = 50, offset: int = 0) -> tuple[list[AuditLogModel], int]:
        """Return recent audit activity logs for the operations overview feed."""
        total = int(self._db.scalar(select(func.count(AuditLogModel.id))) or 0)
        rows = list(
            self._db.scalars(
                select(AuditLogModel)
                .order_by(AuditLogModel.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total
