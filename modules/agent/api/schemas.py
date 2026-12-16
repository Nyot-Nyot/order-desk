"""AI interpretation API request and response schemas."""

from pydantic import BaseModel, Field

from modules.agent.domain.schemas import (
    ClarificationMessageOutput,
    MessageIntent,
    OrderExtractionOutput,
)
from modules.orders.api.schemas import OrderTaskResponse


class InterpretOrderRequest(BaseModel):
    """Unstructured customer message submitted for AI interpretation + validation."""

    message: str = Field(min_length=1, max_length=4000)
    customer_identifier: str | None = None
    whatsapp_number: str | None = None
    delivery_address: str | None = None


class InterpretOrderResponse(BaseModel):
    """Structured interpretation outcome paired with validated draft (if order intent)."""

    intent: MessageIntent
    extracted: OrderExtractionOutput
    order_task: OrderTaskResponse | None
    clarification: ClarificationMessageOutput | None
    reply_text: str | None
