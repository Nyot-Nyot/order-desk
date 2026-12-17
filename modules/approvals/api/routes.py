"""Approvals REST endpoints (/api/v1/approvals/*)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.dependencies import require_permission
from modules.approvals.api.schemas import ApprovalDecisionRequest, ApprovalResponse
from modules.approvals.application.services import ApprovalService
from modules.approvals.infrastructure.models import ApprovalModel
from modules.customers.infrastructure.models import CustomerModel
from modules.orders.infrastructure.models import OrderTaskModel
from modules.tenants.application.services import resolve_tenant_for_user
from modules.users.domain.entities import AuthenticatedUser
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/approvals", tags=["approvals"])


def _load_approval_context(
    db: Session, models: list[ApprovalModel]
) -> tuple[dict[UUID, OrderTaskModel], dict[UUID, CustomerModel]]:
    task_ids = {m.order_task_id for m in models}
    tasks_by_id: dict[UUID, OrderTaskModel] = {}
    customer_ids: set[UUID] = set()
    if task_ids:
        for task in db.scalars(select(OrderTaskModel).where(OrderTaskModel.id.in_(task_ids))):
            tasks_by_id[task.id] = task
            if task.customer_id is not None:
                customer_ids.add(task.customer_id)
    customers_by_id: dict[UUID, CustomerModel] = {}
    if customer_ids:
        for cust in db.scalars(select(CustomerModel).where(CustomerModel.id.in_(customer_ids))):
            customers_by_id[cust.id] = cust
    return tasks_by_id, customers_by_id


def _to_approval_response(
    model: ApprovalModel,
    *,
    db: Session | None = None,
    tasks_by_id: dict[UUID, OrderTaskModel] | None = None,
    customers_by_id: dict[UUID, CustomerModel] | None = None,
) -> ApprovalResponse:
    if db is not None and (tasks_by_id is None or customers_by_id is None):
        tasks_by_id, customers_by_id = _load_approval_context(db, [model])
    tasks_by_id = tasks_by_id or {}
    customers_by_id = customers_by_id or {}
    task = tasks_by_id.get(model.order_task_id)
    customer = customers_by_id.get(task.customer_id) if task and task.customer_id else None
    return ApprovalResponse(
        id=model.id,
        order_task_id=model.order_task_id,
        task_number=task.task_number if task else None,
        customer_name=customer.name if customer else None,
        workflow_state=task.workflow_state if task else None,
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
    items, total = ApprovalService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).list_approvals(
        status=status,
        order_task_id=order_task_id,
        limit=limit,
        offset=offset,
    )
    tasks_by_id, customers_by_id = _load_approval_context(db, items)
    return ok(
        PaginatedData(
            items=[
                _to_approval_response(
                    item,
                    tasks_by_id=tasks_by_id,
                    customers_by_id=customers_by_id,
                )
                for item in items
            ],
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
    rec = ApprovalService(db, tenant=resolve_tenant_for_user(db, _current_user.id)).get_approval(
        approval_id
    )
    return ok(_to_approval_response(rec, db=db))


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
    rec = ApprovalService(db, tenant=resolve_tenant_for_user(db, current_user.id)).approve(
        approval_id,
        actor=current_user,
        note=payload.note if payload else None,
    )
    return ok(_to_approval_response(rec, db=db))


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
    rec = ApprovalService(db, tenant=resolve_tenant_for_user(db, current_user.id)).reject(
        approval_id,
        actor=current_user,
        note=payload.note if payload else None,
    )
    return ok(_to_approval_response(rec, db=db))
