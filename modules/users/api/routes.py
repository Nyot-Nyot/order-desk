"""Users API endpoints (/api/v1/users) for user/role management."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from apps.api.dependencies import get_user_provisioning_service, require_permission
from modules.tenants.application.services import (
    can_access_tenant,
    resolve_tenant_for_user,
    tenant_id_filter,
)
from modules.users.api.schemas import (
    CreateUserRequest,
    CreateUserResponse,
    SyncUserAccountResponse,
    SyncUserAuthRequest,
    SyncUserAuthResponse,
    UpdateUserRoleRequest,
    UpdateUserRoleResponse,
    UserOut,
)
from modules.users.application.services import UserProvisioningService
from modules.users.domain.entities import AuthenticatedUser
from modules.users.infrastructure.models import RoleModel, UserModel
from shared.database.session import get_db
from shared.exceptions.errors import NotFoundError
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/users", tags=["users"])


def _to_user_out(user: UserModel) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role_id,  # type: ignore[arg-type]
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


@router.get("", response_model=ApiResponse[PaginatedData[UserOut]])
def list_users(
    current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_AUTOMATION_POLICIES))
    ],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ApiResponse[PaginatedData[UserOut]]:
    """List dashboard users of the caller's tenant with their RBAC roles."""
    tenant = resolve_tenant_for_user(db, current_user.id)
    scope = tenant_id_filter(UserModel.tenant_id, tenant)
    total = db.scalar(select(func.count(UserModel.id)).where(scope)) or 0
    stmt = (
        select(UserModel)
        .where(scope)
        .order_by(UserModel.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    items = list(db.scalars(stmt).all())
    return ok(
        PaginatedData(
            items=[_to_user_out(u) for u in items],
            meta=PaginatedMeta(total=total, limit=limit, offset=offset),
        )
    )


@router.post("", response_model=ApiResponse[CreateUserResponse])
def create_user(
    payload: CreateUserRequest,
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.MANAGE_USERS))],
    provisioning: Annotated[UserProvisioningService, Depends(get_user_provisioning_service)],
) -> ApiResponse[CreateUserResponse]:
    """Create a dashboard user in the caller's tenant with a fresh auth account."""
    user, temporary_password = provisioning.create_user(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        role=payload.role,
        tenant_id=_user.tenant_id,
    )
    return ok(
        CreateUserResponse(
            user=_to_user_out(user),
            temporary_password=temporary_password,
        )
    )


@router.post("/sync-auth", response_model=ApiResponse[SyncUserAuthResponse])
def sync_auth_accounts(
    payload: SyncUserAuthRequest,
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.MANAGE_USERS))],
    provisioning: Annotated[UserProvisioningService, Depends(get_user_provisioning_service)],
) -> ApiResponse[SyncUserAuthResponse]:
    """Create missing local profiles for Supabase Auth accounts."""
    result = provisioning.sync_from_identity_provider(
        default_role=payload.default_role, tenant_id=_user.tenant_id
    )
    return ok(
        SyncUserAuthResponse(
            created=result.created,
            created_count=result.created_count,
            existing=result.existing,
            total=result.total,
        )
    )


@router.post("/{user_id}/sync-auth", response_model=ApiResponse[SyncUserAccountResponse])
def sync_auth_account(
    user_id: str,
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.MANAGE_USERS))],
    provisioning: Annotated[UserProvisioningService, Depends(get_user_provisioning_service)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[SyncUserAccountResponse]:
    """Ensure a dashboard user has a matching Supabase Auth account."""
    user = provisioning.get_user(user_id)
    tenant = resolve_tenant_for_user(db, _user.id)
    if not can_access_tenant(user.tenant_id, tenant):
        raise NotFoundError(code="USER_NOT_FOUND", message=f"User '{user_id}' was not found")
    temporary_password = provisioning.ensure_identity_account(user)
    return ok(
        SyncUserAccountResponse(
            user=_to_user_out(user),
            temporary_password=temporary_password,
        )
    )


@router.patch("/{user_id}/role", response_model=ApiResponse[UpdateUserRoleResponse])
def update_user_role(
    user_id: str,
    payload: UpdateUserRoleRequest,
    _user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_AUTOMATION_POLICIES))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[UpdateUserRoleResponse]:
    """Update a user's RBAC role (Owner and Manager only)."""
    try:
        target_uuid = __import__("uuid").UUID(user_id)
    except ValueError as exc:
        raise NotFoundError(
            code="USER_NOT_FOUND", message=f"User '{user_id}' was not found"
        ) from exc

    user = db.get(UserModel, target_uuid)
    tenant = resolve_tenant_for_user(db, _user.id)
    if user is None or not can_access_tenant(user.tenant_id, tenant):
        raise NotFoundError(code="USER_NOT_FOUND", message=f"User '{user_id}' was not found")

    role = db.get(RoleModel, payload.role.value)
    if role is None:
        raise NotFoundError(
            code="ROLE_NOT_FOUND", message=f"Role '{payload.role.value}' does not exist"
        )

    user.role_id = payload.role.value
    db.commit()
    db.refresh(user)
    return ok(UpdateUserRoleResponse(user=_to_user_out(user)))
