"""Workflows repository operations."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from modules.orders.domain.rules import WorkflowState
from modules.orders.infrastructure.models import OrderTaskModel
from modules.workflows.infrastructure.models import (
    OutboxEventModel,
    ToolExecutionModel,
    WorkflowEventModel,
)


class WorkflowRepository:
    """Data access layer for workflow events, tool executions, and transactional outbox."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_event_by_idempotency_key(self, idempotency_key: str) -> WorkflowEventModel | None:
        """Return an existing workflow event if already recorded for the key."""
        stmt = select(WorkflowEventModel).where(
            WorkflowEventModel.idempotency_key == idempotency_key
        )
        return self._db.scalar(stmt)

    def add_event(self, event: WorkflowEventModel) -> WorkflowEventModel:
        """Persist a workflow event."""
        self._db.add(event)
        self._db.flush()
        return event

    def list_events_for_order(self, order_task_id: UUID) -> list[WorkflowEventModel]:
        """Return workflow events for an order task ordered chronologically."""
        stmt = (
            select(WorkflowEventModel)
            .where(WorkflowEventModel.order_task_id == order_task_id)
            .order_by(WorkflowEventModel.created_at.asc())
        )
        return list(self._db.scalars(stmt).all())

    def add_tool_execution(self, execution: ToolExecutionModel) -> ToolExecutionModel:
        """Persist a tool execution trace record."""
        self._db.add(execution)
        self._db.flush()
        return execution

    def enqueue_outbox(self, outbox: OutboxEventModel) -> OutboxEventModel:
        """Persist an outbox event in the active transaction."""
        self._db.add(outbox)
        self._db.flush()
        return outbox

    def list_pending_outbox(
        self,
        *,
        as_of: datetime,
        limit: int = 50,
    ) -> list[OutboxEventModel]:
        """Return pending outbox events due for publishing."""
        stmt = (
            select(OutboxEventModel)
            .where(
                OutboxEventModel.status == "pending",
                or_(
                    OutboxEventModel.next_retry_at.is_(None),
                    OutboxEventModel.next_retry_at <= as_of,
                ),
            )
            .order_by(OutboxEventModel.created_at.asc())
            .limit(limit)
        )
        return list(self._db.scalars(stmt).all())

    def find_expired_waiting_tasks(self, *, as_of: datetime) -> list[OrderTaskModel]:
        """Return order tasks in waiting_for_customer whose deadline has elapsed."""
        stmt = select(OrderTaskModel).where(
            OrderTaskModel.workflow_state == WorkflowState.WAITING_FOR_CUSTOMER.value,
            OrderTaskModel.expires_at.is_not(None),
            OrderTaskModel.expires_at <= as_of,
        )
        return list(self._db.scalars(stmt).all())
