"""Customers API Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class CustomerResponse(BaseModel):
    """Serialized customer account."""

    id: UUID
    customer_code: str
    name: str
    whatsapp_number: str
    whatsapp_conflict: bool
    status: str
    default_delivery_address: str | None
    created_at: datetime
    updated_at: datetime


class CustomerImportRowErrorResponse(BaseModel):
    """Error reported for a rejected CSV row."""

    row_number: int
    customer_code: str | None
    reason: str


class CustomerImportResponse(BaseModel):
    """Summary returned after CSV customer import."""

    created: int
    rejected: int
    conflicts: int
    errors: list[CustomerImportRowErrorResponse]
