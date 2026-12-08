"""Quotations API schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from modules.quotations.domain.enums import ConfirmationDecision


class CustomerConfirmationResponse(BaseModel):
    """Serialized customer confirmation record."""

    id: UUID
    quotation_id: UUID
    decision: str
    raw_response: str | None
    source_message_id: str | None
    confirmed_at: datetime


class QuotationResponse(BaseModel):
    """Serialized versioned quotation."""

    id: UUID
    order_task_id: UUID
    order_draft_id: UUID
    quotation_number: str
    version: int
    customer_id: UUID
    currency: str
    subtotal_amount: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    delivery_address: str | None
    items_snapshot: list[dict[str, object]]
    status: str
    valid_until: datetime | None
    sent_at: datetime | None
    created_at: datetime
    confirmations: list[CustomerConfirmationResponse]


class ConfirmQuotationRequest(BaseModel):
    """Customer confirmation payload for a specific quotation version."""

    decision: ConfirmationDecision
    idempotency_key: str = Field(min_length=1, max_length=255)
    raw_response: str | None = None
    source_message_id: str | None = None


class ConfirmQuotationResponse(BaseModel):
    """Outcome of recording a customer confirmation decision."""

    quotation: QuotationResponse
    confirmation: CustomerConfirmationResponse
    deduplicated: bool
