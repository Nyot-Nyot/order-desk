"""Settings API Pydantic schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class AutomationPolicyOut(BaseModel):
    """Serialized automation policy rule."""

    id: UUID
    policy_key: str
    policy_value: dict[str, Any] = Field(default_factory=dict)
    description: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UpdateAutomationPolicyRequest(BaseModel):
    """Payload to update an automation policy rule."""

    policy_value: dict[str, Any] = Field(default_factory=dict)
    description: str | None = Field(default=None, max_length=500)
    is_active: bool = True
