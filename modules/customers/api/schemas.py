"""Customers API Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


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


class CreateCustomerRequest(BaseModel):
    """Payload to create a single customer account manually."""

    customer_code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    whatsapp_number: str = Field(min_length=1, max_length=50)
    status: str = Field(default="active", max_length=50)
    default_delivery_address: str | None = Field(default=None, max_length=500)


class CreateCustomerResponse(BaseModel):
    """Result of creating a single customer account."""

    customer: CustomerResponse


class UpdateCustomerRequest(BaseModel):
    """Payload to update a single customer account manually."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    whatsapp_number: str | None = Field(default=None, min_length=1, max_length=50)
    status: str | None = Field(default=None, max_length=50)
    default_delivery_address: str | None = Field(default=None, max_length=500)


class UpdateCustomerResponse(BaseModel):
    """Result of updating a single customer account."""

    customer: CustomerResponse
