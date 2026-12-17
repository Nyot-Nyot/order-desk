"""Auth API request and response schemas."""

from uuid import UUID

from pydantic import BaseModel, Field

from shared.security.rbac import Role


class LoginRequest(BaseModel):
    """Email + password login payload."""

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=255)


class RegisterRequest(BaseModel):
    """Self-registration payload for a new business owner account."""

    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=255)
    full_name: str = Field(min_length=1, max_length=255)
    tenant_name: str | None = Field(
        default=None,
        max_length=255,
        description="Business/store name; defaults to full_name when omitted",
    )


class UserProfileResponse(BaseModel):
    """Authenticated user profile returned by auth endpoints."""

    id: UUID
    email: str
    full_name: str
    role: Role
    is_active: bool
    tenant_id: UUID | None = None
    tenant_name: str | None = None


class LoginResponse(BaseModel):
    """Login success payload."""

    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int
    user: UserProfileResponse


class RefreshTokenRequest(BaseModel):
    """Refresh token rotation payload."""

    refresh_token: str = Field(min_length=1, max_length=2048)


class RefreshTokenResponse(BaseModel):
    """Rotated session payload returned by the refresh endpoint."""

    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int
    user: UserProfileResponse


class LogoutResponse(BaseModel):
    """Logout success payload."""

    logged_out: bool = True
