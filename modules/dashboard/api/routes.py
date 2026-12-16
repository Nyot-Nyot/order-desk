"""Dashboard API endpoints (/dashboard/summary, /exceptions, /activity)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.api.dependencies import require_permission
from modules.dashboard.api.schemas import ActivityItemOut, DashboardSummaryOut, ExceptionItemOut
from modules.dashboard.application.services import DashboardService
from modules.users.domain.entities import AuthenticatedUser
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=ApiResponse[DashboardSummaryOut])
def get_dashboard_summary(
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[DashboardSummaryOut]:
    """Return high-level operational dashboard counters and workflow breakdown."""
    data = DashboardService(db).get_summary()
    return ok(DashboardSummaryOut.model_validate(data))


@router.get("/exceptions", response_model=ApiResponse[PaginatedData[ExceptionItemOut]])
def get_dashboard_exceptions(
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_DASHBOARD))],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ApiResponse[PaginatedData[ExceptionItemOut]]:
    """Return order tasks needing operator intervention or clarification."""
    items, total = DashboardService(db).list_exceptions(limit=limit, offset=offset)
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
    items, total = DashboardService(db).list_activity(limit=limit, offset=offset)
    return ok(
        PaginatedData(
            items=[ActivityItemOut.model_validate(item) for item in items],
            meta=PaginatedMeta(total=total, limit=limit, offset=offset),
        )
    )
