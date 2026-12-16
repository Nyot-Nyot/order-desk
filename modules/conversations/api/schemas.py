"""Pydantic schemas for Conversations endpoints."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MessageOut(BaseModel):
    """Message representation inside a conversation thread."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    order_task_id: UUID | None
    external_message_id: str | None
    direction: str
    sender_type: str
    sender_id: str | None
    message_type: str
    content: dict[str, object]
    delivery_status: str
    error_message: str | None
    received_at: datetime
    created_at: datetime


class ConversationSummaryOut(BaseModel):
    """Conversation thread summary row."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID | None
    customer_name: str | None = None
    customer_code: str | None = None
    channel: str
    external_thread_id: str
    status: str
    unread_count: int
    last_message_at: datetime
    last_message_preview: str | None = None
    active_order_task_id: UUID | None = None
    active_order_task_number: str | None = None
    created_at: datetime
    updated_at: datetime


class ConversationDetailOut(ConversationSummaryOut):
    """Conversation detail including chronological messages."""

    messages: list[MessageOut] = Field(default_factory=list)


class SendOperatorMessageRequest(BaseModel):
    """Operator manual message request payload."""

    text: str = Field(min_length=1, max_length=4000)
    order_task_id: UUID | None = None


class QuickRegisterCustomerRequest(BaseModel):
    """One-click registration payload from conversation panel for unknown visitors."""

    name: str = Field(min_length=2, max_length=120)
    delivery_address: str | None = Field(default=None, max_length=300)
    reprocess_last_order: bool = True
