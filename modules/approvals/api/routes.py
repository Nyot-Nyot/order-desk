"""Approvals REST endpoints (/api/v1/approvals/*)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.api.dependencies import require_permission
from modules.approvals.api.schemas import ApprovalDecisionRequest, ApprovalResponse
from modules.approvals.application.services import ApprovalService
from modules.approvals.infrastructure.models import ApprovalModel
from modules.users.domain.entities import AuthenticatedUser
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/approvals", tags=["approvals"])


def _to_approval_response(model: ApprovalModel) -> ApprovalResponse:
    return ApprovalResponse(
        id=model.id,
        order_task_id=model.order_task_id,
        quotation_id=model.quotation_id,
        approval_type=model.approval_type,
        reason=model.reason,
        policy_rule=model.policy_rule,
        requested_action=model.requested_action,
        context_snapshot=model.context_snapshot,
        status=model.status,
        decided_by_user_id=model.decided_by_user_id,
        decision_note=model.decision_note,
        decided_at=model.decided_at,
        created_at=model.created_at,
    )


@router.get("", response_model=ApiResponse[PaginatedData[ApprovalResponse]])
def list_approvals(
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.VIEW_ORDERS))
    ],
    db: Annotated[Session, Depends(get_db)],
    status: Annotated[str | None, Query()] = None,
    order_task_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApiResponse[PaginatedData[ApprovalResponse]]:
    """List approval queue items."""
    items, total = ApprovalService(db).list_approvals(
        status=status,
        order_task_id=order_task_id,
        limit=limit,
        offset=offset,
    )
    return ok(
        PaginatedData(
            items=[_to_approval_response(item) for item in items],
            meta=PaginatedMeta(total=total, limit=limit, offset=offset),
        )
    )


@router.get("/{approval_id}", response_model=ApiResponse[ApprovalResponse])
def get_approval(
    approval_id: UUID,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.VIEW_ORDERS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[ApprovalResponse]:
    """Retrieve details of a single approval request."""
    rec = ApprovalService(db).get_approval(approval_id)
    return ok(_to_approval_response(rec))


@router.post("/{approval_id}/approve", response_model=ApiResponse[ApprovalResponse])
def approve_request(
    approval_id: UUID,
    current_user: Annotated[
        AuthenticatedUser,
        Depends(require_permission(Permission.APPROVE_RESTRICTED_ACTIONS)),
    ],
    db: Annotated[Session, Depends(get_db)],
    payload: ApprovalDecisionRequest | None = None,
) -> ApiResponse[ApprovalResponse]:
    """Approve a pending restricted action (Owner and Manager only)."""
    rec = ApprovalService(db).approve(
        approval_id,
        actor=current_user,
        note=payload.note if payload else None,
    )
    return ok(_to_approval_response(rec))


@router.post("/{approval_id}/reject", response_model=ApiResponse[ApprovalResponse])
def reject_request(
    approval_id: UUID,
    current_user: Annotated[
        AuthenticatedUser,
        Depends(require_permission(Permission.APPROVE_RESTRICTED_ACTIONS)),
    ],
    db: Annotated[Session, Depends(get_db)],
    payload: ApprovalDecisionRequest | None = None,
) -> ApiResponse[ApprovalResponse]:
    """Reject a pending approval request (Owner and Manager only)."""
    rec = ApprovalService(db).reject(
        approval_id,
        actor=current_user,
        note=payload.note if payload else None,
    )
    return ok(_to_approval_response(rec))
