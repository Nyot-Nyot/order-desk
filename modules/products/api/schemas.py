"""Products API Pydantic schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from modules.products.domain.rules import MatchType


class ProductAliasResponse(BaseModel):
    """Serialized product alias."""

    id: UUID
    alias: str
    normalized_alias: str
    created_at: datetime


class ProductResponse(BaseModel):
    """Serialized catalog product."""

    id: UUID
    sku: str
    name: str
    brand: str | None
    description: str | None
    base_unit: str
    selling_unit: str
    status: str
    aliases: list[ProductAliasResponse]
    created_at: datetime
    updated_at: datetime


class ProductImportRowErrorResponse(BaseModel):
    """Error reported for a rejected product CSV row."""

    row_number: int
    sku: str | None
    reason: str


class ProductImportResponse(BaseModel):
    """Summary returned after product CSV import."""

    created: int
    rejected: int
    errors: list[ProductImportRowErrorResponse]


class CreateProductAliasRequest(BaseModel):
    """Payload to register an alternative product alias."""

    alias: str = Field(min_length=1, max_length=255)


class CreateProductAliasResponse(BaseModel):
    """Alias creation outcome including ambiguity warning."""

    alias: ProductAliasResponse
    is_ambiguous: bool
    ambiguous_with_skus: list[str]


class ProductSearchCandidateResponse(BaseModel):
    """Matched product candidate in search results."""

    product: ProductResponse
    match_type: MatchType
    matched_term: str
    score: float


class ProductSearchResponse(BaseModel):
    """Search response exposing ambiguity flag when multiple SKUs match."""

    query: str
    is_ambiguous: bool
    candidates: list[ProductSearchCandidateResponse]


class CreateUnitConversionRequest(BaseModel):
    """Payload to configure a unit conversion rule."""

    product_identifier: str | None = None
    from_unit: str = Field(min_length=1, max_length=50)
    to_unit: str = Field(min_length=1, max_length=50)
    factor: Decimal = Field(gt=0)


class UnitConversionResponse(BaseModel):
    """Serialized unit conversion rule."""

    id: UUID
    product_id: UUID | None
    from_unit: str
    to_unit: str
    factor: Decimal
    is_active: bool
    created_at: datetime


class CreateProductRequest(BaseModel):
    """Payload to create a single catalog product manually."""

    sku: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    brand: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    base_unit: str = Field(min_length=1, max_length=50)
    selling_unit: str = Field(min_length=1, max_length=50)
    status: str = Field(default="active", max_length=50)


class CreateProductResponse(BaseModel):
    """Result of creating a single catalog product."""

    product: ProductResponse


class UpdateProductRequest(BaseModel):
    """Payload to update a single catalog product manually."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    brand: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    base_unit: str | None = Field(default=None, min_length=1, max_length=50)
    selling_unit: str | None = Field(default=None, min_length=1, max_length=50)
    status: str | None = Field(default=None, max_length=50)


class UpdateProductResponse(BaseModel):
    """Result of updating a single catalog product."""

    product: ProductResponse
