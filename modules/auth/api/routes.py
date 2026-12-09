"""Authentication REST endpoints (/api/v1/auth/*)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from apps.api.dependencies import extract_bearer_token, get_auth_service, get_current_user
from modules.auth.api.schemas import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    RefreshTokenRequest,
    RefreshTokenResponse,
    UserProfileResponse,
)
from modules.auth.application.services import AuthService
from modules.users.domain.entities import AuthenticatedUser
from shared.schemas.api import ApiResponse, ok

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_user_profile(user: AuthenticatedUser) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
    )


@router.post("/login", response_model=ApiResponse[LoginResponse])
def login(
    payload: LoginRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> ApiResponse[LoginResponse]:
    """Authenticate a dashboard user via Supabase Auth."""
    session, user = auth_service.login(email=payload.email, password=payload.password)
    return ok(
        LoginResponse(
            access_token=session.access_token,
            refresh_token=session.refresh_token,
            token_type=session.token_type,
            expires_in=session.expires_in,
            user=_to_user_profile(user),
        )
    )


@router.post("/refresh", response_model=ApiResponse[RefreshTokenResponse])
def refresh(
    payload: RefreshTokenRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> ApiResponse[RefreshTokenResponse]:
    """Rotate an expiring session using the stored refresh token."""
    session, user = auth_service.refresh(payload.refresh_token)
    return ok(
        RefreshTokenResponse(
            access_token=session.access_token,
            refresh_token=session.refresh_token,
            token_type=session.token_type,
            expires_in=session.expires_in,
            user=_to_user_profile(user),
        )
    )


@router.post("/logout", response_model=ApiResponse[LogoutResponse])
def logout(
    token: Annotated[str, Depends(extract_bearer_token)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> ApiResponse[LogoutResponse]:
    """Invalidate the active session."""
    auth_service.logout(token)
    return ok(LogoutResponse(logged_out=True))


@router.get("/me", response_model=ApiResponse[UserProfileResponse])
def me(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> ApiResponse[UserProfileResponse]:
    """Return the currently authenticated user profile and role."""
    return ok(_to_user_profile(current_user))
