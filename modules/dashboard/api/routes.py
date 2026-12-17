"""Dashboard API endpoints (/dashboard/summary, /exceptions, /activity, /system-status, /demo/*)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.api.dependencies import get_ai_provider, get_sales_order_gateway, require_permission
from modules.agent.application.ports import AIProvider
from modules.dashboard.api.schemas import (
    ActivityItemOut,
    DashboardSummaryOut,
    DemoResetOut,
    ExceptionItemOut,
    SimulateDemoMessageOut,
    SimulateDemoMessageRequest,
    SystemStatusOut,
    WhatsAppLiveOut,
    WhatsAppLiveUpdateRequest,
)
from modules.dashboard.application.services import DashboardService
from modules.orders.application.ports import SalesOrderGateway
from modules.tenants.application.services import resolve_tenant_for_user
from modules.users.domain.entities import AuthenticatedUser
from shared.config import Settings, get_settings
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission, has_permission

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=ApiResponse[DashboardSummaryOut])
def get_dashboard_summary(
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[DashboardSummaryOut]:
    """Return high-level operational dashboard counters and workflow breakdown."""
    data = DashboardService(db, tenant=resolve_tenant_for_user(db, _user.id)).get_summary()
    return ok(DashboardSummaryOut.model_validate(data))


@router.get("/exceptions", response_model=ApiResponse[PaginatedData[ExceptionItemOut]])
def get_dashboard_exceptions(
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ApiResponse[PaginatedData[ExceptionItemOut]]:
    """Return order tasks needing operator intervention or clarification."""
    items, total = DashboardService(
        db, tenant=resolve_tenant_for_user(db, _user.id)
    ).list_exceptions(limit=limit, offset=offset)
    return ok(
        PaginatedData(
            items=[ExceptionItemOut.model_validate(item) for item in items],
            meta=PaginatedMeta(total=total, limit=limit, offset=offset),
        )
    )


@router.get("/activity", response_model=ApiResponse[PaginatedData[ActivityItemOut]])
def get_dashboard_activity(
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ApiResponse[PaginatedData[ActivityItemOut]]:
    """Return recent append-only audit activity entries."""
    items, total = DashboardService(db, tenant=resolve_tenant_for_user(db, _user.id)).list_activity(
        limit=limit, offset=offset
    )
    return ok(
        PaginatedData(
            items=[ActivityItemOut.model_validate(item) for item in items],
            meta=PaginatedMeta(total=total, limit=limit, offset=offset),
        )
    )


@router.get("/system-status", response_model=ApiResponse[SystemStatusOut])
def get_system_status(
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[SystemStatusOut]:
    """Return sanitized runtime integration & demo booth status."""
    status_data = DashboardService(
        db, tenant=resolve_tenant_for_user(db, _user.id)
    ).get_system_status(settings)
    return ok(SystemStatusOut.model_validate(status_data))


@router.post("/demo/simulate-message", response_model=ApiResponse[SimulateDemoMessageOut])
def simulate_demo_message(
    body: SimulateDemoMessageRequest,
    user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.EDIT_ORDER_DRAFT))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    ai_provider: Annotated[AIProvider, Depends(get_ai_provider)],
    sales_order_gateway: Annotated[SalesOrderGateway, Depends(get_sales_order_gateway)],
) -> ApiResponse[SimulateDemoMessageOut]:
    """Trigger an inbound WhatsApp message simulation for non-production booth demos."""
    res = DashboardService(db).simulate_whatsapp_message(
        sender_number=body.sender_number,
        text_body=body.text,
        settings=settings,
        ai_provider=ai_provider,
        sales_order_gateway=sales_order_gateway,
        actor_id=user.id,
    )
    return ok(SimulateDemoMessageOut.model_validate(res))


@router.post("/demo/reset", response_model=ApiResponse[DemoResetOut])
def reset_demo_dataset(
    user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_AUTOMATION_POLICIES))
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[DemoResetOut]:
    """Reset transactional demo workflows and re-seed sample conversations/orders cleanly."""
    res = DashboardService(db).reset_demo_transactions(settings=settings, actor_id=user.id)
    return ok(DemoResetOut.model_validate(res))


@router.get("/whatsapp-live", response_model=ApiResponse[WhatsAppLiveOut])
def get_whatsapp_live_status(
    user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[WhatsAppLiveOut]:
    """Return live WhatsApp bridge status, QR pairing image (managers+), and visitor link."""
    include_qr = has_permission(user.role, Permission.MANAGE_AUTOMATION_POLICIES)
    res = DashboardService(
        db, tenant=resolve_tenant_for_user(db, user.id)
    ).get_whatsapp_live_status(settings, include_qr=include_qr)
    return ok(WhatsAppLiveOut.model_validate(res))


@router.put("/whatsapp-live", response_model=ApiResponse[WhatsAppLiveOut])
def update_whatsapp_live_config(
    body: WhatsAppLiveUpdateRequest,
    user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_AUTOMATION_POLICIES))
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[WhatsAppLiveOut]:
    """Update runtime demo WhatsApp transport/bridge URL without redeploying backend."""
    res = DashboardService(
        db, tenant=resolve_tenant_for_user(db, user.id)
    ).update_whatsapp_live_config(
        settings=settings,
        actor_id=user.id,
        whatsapp_mode=body.whatsapp_mode,
        bridge_url=body.bridge_url,
        bridge_secret=body.bridge_secret,
        whatsapp_access_token=body.whatsapp_access_token,
        whatsapp_phone_number_id=body.whatsapp_phone_number_id,
        whatsapp_app_secret=body.whatsapp_app_secret,
        whatsapp_verify_token=body.whatsapp_verify_token,
    )
    return ok(WhatsAppLiveOut.model_validate(res))


@router.post("/whatsapp-live/relink", response_model=ApiResponse[WhatsAppLiveOut])
def relink_whatsapp_bridge(
    user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_AUTOMATION_POLICIES))
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[WhatsAppLiveOut]:
    """Clear current WhatsApp Web session and trigger a fresh pairing QR code."""
    res = DashboardService(db, tenant=resolve_tenant_for_user(db, user.id)).relink_whatsapp_bridge(
        settings=settings, actor_id=user.id
    )
    return ok(WhatsAppLiveOut.model_validate(res))
