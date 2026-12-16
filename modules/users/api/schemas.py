"""Users API Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from shared.security.rbac import Role


class UserOut(BaseModel):
    """Serialized dashboard user profile with RBAC role."""

    id: UUID
    email: str
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UpdateUserRoleRequest(BaseModel):
    """Payload to change a user's RBAC role."""

    role: Role = Field(description="New RBAC role: owner, manager, or staff")


class UpdateUserRoleResponse(BaseModel):
    """Result of updating a user's role."""

    user: UserOut
