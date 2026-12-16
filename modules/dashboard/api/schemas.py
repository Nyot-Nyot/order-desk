"""Pydantic response schemas for Dashboard endpoints."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DashboardSummaryOut(BaseModel):
    """Operational KPI summary metrics."""

    orders_received_today: int
    orders_needing_attention: int
    pending_approvals: int
    auto_processed_orders: int
    sales_orders_created_today: int
    open_conversations: int
    state_counts: dict[str, int]


class ExceptionItemOut(BaseModel):
    """Order task requiring human attention."""

    order_task_id: UUID
    task_number: str
    customer_id: UUID | None
    customer_name: str | None
    workflow_state: str
    validation_status: str
    attention_reason: str | None
    total_amount: Decimal
    updated_at: datetime


class ActivityItemOut(BaseModel):
    """Recent operational audit event."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_task_id: UUID | None
    actor_type: str
    actor_id: str | None
    action: str
    entity_type: str
    entity_id: str
    details: dict[str, object]
    created_at: datetime
