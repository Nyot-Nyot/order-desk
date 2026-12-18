"""Inventory API Pydantic schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from shared.schemas.api import PaginatedMeta


class InventoryItemResponse(BaseModel):
    """Serialized stock overview for a catalog product."""

    product_id: UUID
    sku: str
    product_name: str
    product_status: str
    base_unit: str
    selling_unit: str
    warehouse_id: str
    has_inventory_record: bool
    available_quantity: Decimal | None
    reserved_quantity: Decimal | None
    sellable_quantity: Decimal | None
    unit: str | None
    recorded_at: datetime | None
    is_fresh: bool
    stock_status: str


class InventorySummaryResponse(BaseModel):
    """Aggregate stock counters for a tenant catalog."""

    total_products: int
    available_count: int
    out_of_stock_count: int
    stale_count: int
    unrecorded_count: int


class InventoryListResponse(BaseModel):
    """Paginated inventory list with tenant stock summary."""

    items: list[InventoryItemResponse]
    meta: PaginatedMeta
    summary: InventorySummaryResponse


class SetInventoryStockRequest(BaseModel):
    """Payload to set absolute available stock for a product."""

    available_quantity: Decimal = Field(ge=0, allow_inf_nan=False)
    unit: str | None = Field(default=None, max_length=50)
    warehouse_id: str = Field(default="MAIN", min_length=1, max_length=64)


class AdjustInventoryStockRequest(BaseModel):
    """Payload to apply a signed stock adjustment (positive = in, negative = out)."""

    delta: Decimal = Field(allow_inf_nan=False)
    unit: str | None = Field(default=None, max_length=50)
    warehouse_id: str = Field(default="MAIN", min_length=1, max_length=64)
