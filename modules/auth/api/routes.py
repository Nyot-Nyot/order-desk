"""Authentication REST endpoints (/api/v1/auth/*)."""

from dataclasses import replace
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from apps.api.dependencies import (
    extract_bearer_token,
    get_auth_service,
    get_current_user,
    get_user_provisioning_service,
)
from modules.auth.api.schemas import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    RefreshTokenRequest,
    RefreshTokenResponse,
    RegisterRequest,
    UserProfileResponse,
)
from modules.auth.application.services import AuthService
from modules.tenants.application.services import create_tenant_for_user, resolve_tenant_for_user
from modules.users.application.services import UserProvisioningService
from modules.users.domain.entities import AuthenticatedUser
from shared.config import Settings, get_settings
from shared.database.session import get_db
from shared.exceptions.errors import AuthorizationError
from shared.schemas.api import ApiResponse, ok
from shared.security.rbac import Role

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_user_profile(user: AuthenticatedUser) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        tenant_id=user.tenant_id,
        tenant_name=user.tenant_name,
    )


def _with_tenant(db: Session, user: AuthenticatedUser) -> AuthenticatedUser:
    tenant = resolve_tenant_for_user(db, user.id)
    return replace(user, tenant_id=tenant.id, tenant_name=tenant.name)


@router.post("/login", response_model=ApiResponse[LoginResponse])
def login(
    payload: LoginRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[LoginResponse]:
    """Authenticate a dashboard user via Supabase Auth."""
    session, user = auth_service.login(email=payload.email, password=payload.password)
    user = _with_tenant(db, user)
    return ok(
        LoginResponse(
            access_token=session.access_token,
            refresh_token=session.refresh_token,
            token_type=session.token_type,
            expires_in=session.expires_in,
            user=_to_user_profile(user),
        )
    )


@router.post("/register", response_model=ApiResponse[LoginResponse])
def register(
    payload: RegisterRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    provisioning: Annotated[UserProvisioningService, Depends(get_user_provisioning_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[LoginResponse]:
    """Register a new business owner account and start a session immediately.

    Self-registration is only available outside production (consistent with the
    demo-auth restriction). In production, accounts are provisioned by an admin
    through ``POST /api/v1/users``.
    """
    if settings.app_env.strip().lower() == "production":
        raise AuthorizationError(
            code="REGISTRATION_DISABLED",
            message="Pendaftaran akun mandiri dinonaktifkan pada environment production",
        )
    profile, _temporary_password = provisioning.create_user(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        role=Role.OWNER,
    )
    tenant = create_tenant_for_user(
        db,
        owner_id=profile.id,
        name=payload.tenant_name or payload.full_name,
    )
    # Link the owner account to its own tenant so user management and other
    # tenant-scoped queries resolve without relying on tenant ownership alone.
    profile.tenant_id = tenant.id
    db.commit()
    session, user = auth_service.login(email=payload.email, password=payload.password)
    user = _with_tenant(db, user)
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
