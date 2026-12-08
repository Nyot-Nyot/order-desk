"""Workflows API schemas."""

from datetime import datetime

from pydantic import BaseModel, Field

from modules.agent.domain.schemas import ClarificationMessageOutput
from modules.orders.api.schemas import OrderTaskResponse


class TimelineEntryResponse(BaseModel):
    """Single item in an order task's workflow and audit timeline."""

    entry_type: str
    title: str
    actor_type: str
    from_state: str | None
    to_state: str | None
    details: dict[str, object]
    occurred_at: datetime


class CustomerReplyRequest(BaseModel):
    """Customer clarification reply payload to resume a waiting workflow."""

    message: str = Field(min_length=1, max_length=4000)
    idempotency_key: str = Field(min_length=1, max_length=255)


class CustomerReplyResponse(BaseModel):
    """Outcome of resuming a durable workflow from a customer reply."""

    order_task: OrderTaskResponse
    deduplicated: bool
    clarification: ClarificationMessageOutput | None
    reply_text: str | None
