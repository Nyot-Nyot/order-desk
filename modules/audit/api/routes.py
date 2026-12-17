"""Audit REST endpoints (/api/v1/audit-logs)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.api.dependencies import require_permission
from modules.audit.api.schemas import AuditLogResponse
from modules.audit.application.services import AuditService
from modules.tenants.application.services import resolve_tenant_for_user
from modules.users.domain.entities import AuthenticatedUser
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=ApiResponse[PaginatedData[AuditLogResponse]])
def list_audit_logs(
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.VIEW_AUDIT_LOGS))
    ],
    db: Annotated[Session, Depends(get_db)],
    order_task_id: Annotated[UUID | None, Query()] = None,
    entity_type: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApiResponse[PaginatedData[AuditLogResponse]]:
    """Query append-only audit logs."""
    items, total = AuditService(db, tenant=resolve_tenant_for_user(db, _current_user.id)).list_logs(
        order_task_id=order_task_id,
        entity_type=entity_type,
        limit=limit,
        offset=offset,
    )
    return ok(
        PaginatedData(
            items=[
                AuditLogResponse(
                    id=item.id,
                    order_task_id=item.order_task_id,
                    actor_type=item.actor_type,
                    actor_id=item.actor_id,
                    action=item.action,
                    entity_type=item.entity_type,
                    entity_id=item.entity_id,
                    details=item.details,
                    created_at=item.created_at,
                )
                for item in items
            ],
            meta=PaginatedMeta(total=total, limit=limit, offset=offset),
        )
    )
