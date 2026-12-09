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


class CreateUserRequest(BaseModel):
    """Payload to create a dashboard user and provision its identity account."""

    email: str = Field(min_length=5, max_length=255)
    full_name: str = Field(min_length=1, max_length=255)
    role: Role = Field(default=Role.STAFF, description="RBAC role: owner, manager, or staff")
    password: str | None = Field(
        default=None,
        min_length=8,
        max_length=255,
        description="Optional initial password; a temporary one is generated when omitted",
    )


class CreateUserResponse(BaseModel):
    """Result of creating a dashboard user."""

    user: UserOut
    temporary_password: str | None = None


class SyncUserAuthRequest(BaseModel):
    """Payload for synchronising identity-provider accounts into OrderDesk."""

    default_role: Role = Field(
        default=Role.STAFF,
        description="RBAC role assigned to newly synchronised profiles",
    )


class SyncUserAuthResponse(BaseModel):
    """Result of an identity-provider synchronisation run."""

    created: list[UUID]
    created_count: int
    existing: int
    total: int


class SyncUserAccountResponse(BaseModel):
    """Result of ensuring a single user has an identity-provider account."""

    user: UserOut
    temporary_password: str | None = None
