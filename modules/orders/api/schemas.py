"""Orders API Pydantic schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class OrderItemRequest(BaseModel):
    """Structured item payload for creating or updating an order draft."""

    product_query: str = Field(min_length=1, max_length=255)
    sku: str | None = Field(default=None, max_length=100)
    quantity: Decimal = Field(gt=0)
    unit: str = Field(min_length=1, max_length=50)


class CreateOrderDraftRequest(BaseModel):
    """Payload to create and validate a structured order draft."""

    customer_identifier: str | None = None
    whatsapp_number: str | None = None
    delivery_address: str | None = None
    items: list[OrderItemRequest] = Field(min_length=1)


class UpdateOrderDraftRequest(BaseModel):
    """Payload to modify draft items or delivery address and re-validate."""

    delivery_address: str | None = None
    items: list[OrderItemRequest] | None = None


class OrderItemResponse(BaseModel):
    """Serialized draft line item with validation details."""

    id: UUID
    line_number: int
    requested_name: str
    product_id: UUID | None
    product_sku: str | None = None
    product_name: str | None = None
    requested_quantity: Decimal
    requested_unit: str
    normalized_quantity: Decimal | None
    normalized_unit: str | None
    unit_price: Decimal | None
    discount_amount: Decimal
    subtotal_amount: Decimal
    price_source_id: UUID | None
    validation_status: str
    validation_reasons: list[str]
    match_metadata: dict[str, object]


class OrderDraftResponse(BaseModel):
    """Serialized order draft with calculated totals."""

    id: UUID
    customer_id: UUID | None
    delivery_address: str | None
    currency: str
    subtotal_amount: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    validation_status: str
    validation_summary: dict[str, object]
    items: list[OrderItemResponse]


class OrderTaskResponse(BaseModel):
    """Serialized order task with nested draft."""

    id: UUID
    task_number: str
    customer_id: UUID | None
    customer_name: str | None = None
    customer_code: str | None = None
    conversation_id: UUID | None = None
    workflow_state: str
    validation_status: str
    requires_attention: bool
    attention_reason: str | None
    created_at: datetime
    updated_at: datetime
    draft: OrderDraftResponse | None


class SalesOrderItemResponse(BaseModel):
    """Serialized finalized sales order line item."""

    id: UUID
    product_id: UUID
    sku: str
    product_name: str
    quantity: Decimal
    unit: str
    unit_price: Decimal
    discount_amount: Decimal
    subtotal_amount: Decimal
    price_source_id: UUID | None


class SalesOrderResponse(BaseModel):
    """Serialized finalized sales order."""

    id: UUID
    order_number: str
    idempotency_key: str
    order_task_id: UUID
    quotation_id: UUID
    confirmation_id: UUID
    customer_id: UUID
    currency: str
    subtotal_amount: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    delivery_address: str | None
    status: str
    external_reference: str | None
    created_at: datetime
    items: list[SalesOrderItemResponse]


class CreateSalesOrderRequest(BaseModel):
    """Optional custom idempotency key for sales order creation."""

    idempotency_key: str | None = Field(default=None, min_length=1, max_length=255)


class CreateSalesOrderResponse(BaseModel):
    """Result of idempotent sales order creation."""

    sales_order: SalesOrderResponse
    deduplicated: bool
