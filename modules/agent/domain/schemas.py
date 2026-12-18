"""Validated schemas and context contracts for the AI Agent layer."""

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class MessageIntent(StrEnum):
    """Supported customer message intents (PRD FR-ORD-01 & TDD 8.7)."""

    CREATE_ORDER = "create_order"
    CLARIFICATION_REPLY = "clarification_reply"
    CONFIRM_ORDER = "confirm_order"
    REQUEST_CHANGE = "request_change"
    CANCEL_ORDER = "cancel_order"
    INQUIRY = "inquiry"
    DELIVERY_INQUIRY = "delivery_inquiry"
    DELIVERY_CONFIRMED = "delivery_confirmed"
    NON_ORDER = "non_order"
    MANIPULATION_ATTEMPT = "manipulation_attempt"


class ExtractedOrderItem(BaseModel):
    """Single line item extracted from an unstructured customer message."""

    mentioned_name: str = Field(min_length=1, max_length=255)
    quantity: Decimal | None = Field(default=None, gt=0)
    unit: str | None = Field(default=None, max_length=50)
    quantity_unclear: bool = False
    unit_unclear: bool = False
    attributes: list[str] = Field(default_factory=list)
    source_excerpt: str | None = None

    @model_validator(mode="after")
    def _sync_unclear_flags(self) -> "ExtractedOrderItem":
        if self.quantity is None:
            self.quantity_unclear = True
        if self.unit is None or not self.unit.strip():
            self.unit = None
            self.unit_unclear = True
        else:
            self.unit = self.unit.strip()
        return self


class OrderExtractionOutput(BaseModel):
    """Structured order interpretation returned by AIProvider and validated by backend."""

    intent: MessageIntent
    items: list[ExtractedOrderItem] = Field(default_factory=list)
    unparsed_segments: list[str] = Field(default_factory=list)
    delivery_request: str | None = None
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    reasoning_summary: str | None = None


class IntentClassificationOutput(BaseModel):
    """Structured intent classification output."""

    intent: MessageIntent
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    reason: str = ""


class ProductCandidateChoiceOutput(BaseModel):
    """Optional AI candidate ranking constrained to official catalog SKUs."""

    selected_sku: str | None = None
    is_ambiguous: bool = True
    reason: str = ""


class ClarificationMessageOutput(BaseModel):
    """Structured Indonesian clarification message targeting concrete validation gaps."""

    message: str = Field(min_length=1)
    questions: list[str] = Field(default_factory=list)


class RegistrationReplyOutput(BaseModel):
    """Structured extraction of a store-registration reply (onboarding prompt answer)."""

    is_registration: bool = False
    store_name: str | None = Field(default=None, max_length=120)
    delivery_address: str | None = Field(default=None, max_length=200)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class AgentContext(BaseModel):
    """Minimal step-scoped context passed to the AI provider (TDD Section 8.8)."""

    customer_name: str | None = None
    customer_code: str | None = None
    current_workflow_state: str | None = None
    pending_clarifications: list[str] = Field(default_factory=list)
    draft_items_summary: list[dict[str, object]] = Field(default_factory=list)
    candidate_products: list[dict[str, object]] = Field(default_factory=list)
    validation_issues: list[str] = Field(default_factory=list)
