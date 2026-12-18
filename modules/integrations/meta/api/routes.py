"""Meta Embedded Signup endpoints (/api/v1/integrations/whatsapp/meta/*)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from apps.api.dependencies import require_permission
from modules.integrations.meta.api.schemas import (
    EmbeddedSignupOut,
    EmbeddedSignupRequest,
    MetaSignupConfigOut,
)
from modules.integrations.meta.embedded_signup import MetaEmbeddedSignupService
from modules.tenants.application.services import resolve_tenant_for_user
from modules.users.domain.entities import AuthenticatedUser
from shared.config import Settings, get_settings
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/integrations/whatsapp", tags=["integrations"])


@router.get("/meta/config", response_model=ApiResponse[MetaSignupConfigOut])
def get_meta_signup_config(
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[MetaSignupConfigOut]:
    """Return non-secret Embedded Signup availability for the dashboard."""
    return ok(
        MetaSignupConfigOut(
            enabled=settings.meta_embedded_signup_enabled,
            app_id=settings.meta_app_id.strip() or None,
            config_id=settings.meta_embedded_signup_config_id.strip() or None,
            graph_api_version=settings.meta_graph_api_version,
        )
    )


@router.post("/meta/embedded-signup", response_model=ApiResponse[EmbeddedSignupOut])
def complete_embedded_signup(
    body: EmbeddedSignupRequest,
    user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_AUTOMATION_POLICIES))
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[EmbeddedSignupOut]:
    """Exchange an Embedded Signup code for the tenant's official WhatsApp credentials."""
    tenant = resolve_tenant_for_user(db, user.id)
    result = MetaEmbeddedSignupService(db, settings).exchange_code(
        tenant_id=tenant.id,
        actor_id=user.id,
        code=body.code,
        waba_id_hint=body.waba_id,
    )
    return ok(
        EmbeddedSignupOut(
            phone_number_id=result.phone_number_id,
            display_phone_number=result.display_phone_number,
            waba_id=result.waba_id,
            waba_name=result.waba_name,
        )
    )