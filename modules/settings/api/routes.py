"""Settings API endpoints (/api/v1/settings/policies)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.api.dependencies import require_permission
from modules.integrations.whatsapp.runtime import (
    WHATSAPP_RUNTIME_POLICY_KEY,
    mask_whatsapp_runtime_policy_value,
)
from modules.settings.api.schemas import AutomationPolicyOut, UpdateAutomationPolicyRequest
from modules.settings.application.services import AutomationPolicyService
from modules.tenants.application.services import resolve_tenant_for_user
from modules.users.domain.entities import AuthenticatedUser
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/settings", tags=["settings"])


def _to_policy_out(policy) -> AutomationPolicyOut:
    policy_value = policy.policy_value
    if policy.policy_key == WHATSAPP_RUNTIME_POLICY_KEY:
        # Never expose the stored bridge secret through the settings API.
        policy_value = mask_whatsapp_runtime_policy_value(policy_value)
    return AutomationPolicyOut(
        id=policy.id,
        policy_key=policy.policy_key,
        policy_value=policy_value,
        description=policy.description,
        is_active=policy.is_active,
        created_at=policy.created_at,
        updated_at=policy.updated_at,
    )


@router.get("/policies", response_model=ApiResponse[PaginatedData[AutomationPolicyOut]])
def list_automation_policies(
    _user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_AUTOMATION_POLICIES))
    ],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ApiResponse[PaginatedData[AutomationPolicyOut]]:
    """List the caller tenant's automation policy rules."""
    tenant = resolve_tenant_for_user(db, _user.id)
    items = AutomationPolicyService(db, tenant=tenant).list_policies()
    return ok(
        PaginatedData(
            items=[_to_policy_out(p) for p in items[offset : offset + limit]],
            meta=PaginatedMeta(total=len(items), limit=limit, offset=offset),
        )
    )


@router.put("/policies/{policy_key}", response_model=ApiResponse[AutomationPolicyOut])
def upsert_automation_policy(
    policy_key: str,
    payload: UpdateAutomationPolicyRequest,
    _user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_AUTOMATION_POLICIES))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[AutomationPolicyOut]:
    """Insert or update a single automation policy rule (Owner and Manager only)."""
    tenant = resolve_tenant_for_user(db, _user.id)
    policy = AutomationPolicyService(db, tenant=tenant).upsert_policy(
        policy_key=policy_key,
        policy_value=payload.policy_value,
        description=payload.description,
        is_active=payload.is_active,
    )
    return ok(_to_policy_out(policy))


@router.delete("/policies/{policy_key}", response_model=ApiResponse[dict[str, str]])
def delete_automation_policy(
    policy_key: str,
    _user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_AUTOMATION_POLICIES))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[dict[str, str]]:
    """Delete an automation policy rule by its key (Owner and Manager only)."""
    tenant = resolve_tenant_for_user(db, _user.id)
    AutomationPolicyService(db, tenant=tenant).delete_policy(policy_key)
    return ok({"status": "deleted", "policy_key": policy_key})
