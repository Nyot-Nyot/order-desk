"""Orders REST endpoints (/api/v1/orders/*)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.api.dependencies import require_permission
from modules.orders.api.schemas import (
    CreateOrderDraftRequest,
    OrderDraftResponse,
    OrderItemRequest,
    OrderItemResponse,
    OrderTaskResponse,
    UpdateOrderDraftRequest,
)
from modules.orders.application.services import OrderDraftService, OrderItemInput
from modules.orders.infrastructure.models import OrderTaskModel
from modules.users.domain.entities import AuthenticatedUser
from shared.config import Settings, get_settings
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/orders", tags=["orders"])


def _to_order_response(task: OrderTaskModel) -> OrderTaskResponse:
    draft_resp: OrderDraftResponse | None = None
    if task.draft is not None:
        draft_resp = OrderDraftResponse(
            id=task.draft.id,
            customer_id=task.draft.customer_id,
            delivery_address=task.draft.delivery_address,
            currency=task.draft.currency,
            subtotal_amount=task.draft.subtotal_amount,
            discount_amount=task.draft.discount_amount,
            tax_amount=task.draft.tax_amount,
            total_amount=task.draft.total_amount,
            validation_status=task.draft.validation_status,
            validation_summary=task.draft.validation_summary,
            items=[
                OrderItemResponse(
                    id=item.id,
                    line_number=item.line_number,
                    requested_name=item.requested_name,
                    product_id=item.product_id,
                    requested_quantity=item.requested_quantity,
                    requested_unit=item.requested_unit,
                    normalized_quantity=item.normalized_quantity,
                    normalized_unit=item.normalized_unit,
                    unit_price=item.unit_price,
                    discount_amount=item.discount_amount,
                    subtotal_amount=item.subtotal_amount,
                    price_source_id=item.price_source_id,
                    validation_status=item.validation_status,
                    validation_reasons=item.validation_reasons,
                    match_metadata=item.match_metadata,
                )
                for item in task.draft.items
            ],
        )
    return OrderTaskResponse(
        id=task.id,
        task_number=task.task_number,
        customer_id=task.customer_id,
        workflow_state=task.workflow_state,
        validation_status=task.validation_status,
        requires_attention=task.requires_attention,
        attention_reason=task.attention_reason,
        created_at=task.created_at,
        updated_at=task.updated_at,
        draft=draft_resp,
    )


def _to_item_inputs(items: list[OrderItemRequest]) -> list[OrderItemInput]:
    return [
        OrderItemInput(
            product_query=item.product_query,
            sku=item.sku,
            quantity=item.quantity,
            unit=item.unit,
        )
        for item in items
    ]


@router.get("", response_model=ApiResponse[PaginatedData[OrderTaskResponse]])
def list_orders(
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.VIEW_ORDERS))
    ],
    db: Annotated[Session, Depends(get_db)],
    workflow_state: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApiResponse[PaginatedData[OrderTaskResponse]]:
    """List order tasks with optional workflow state and search filters."""
    items, total = OrderDraftService(db).list_orders(
        workflow_state=workflow_state,
        search=search,
        limit=limit,
        offset=offset,
    )
    return ok(
        PaginatedData(
            items=[_to_order_response(item) for item in items],
            meta=PaginatedMeta(total=total, limit=limit, offset=offset),
        )
    )


@router.post("/drafts", response_model=ApiResponse[OrderTaskResponse])
def create_order_draft(
    payload: CreateOrderDraftRequest,
    current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.EDIT_ORDER_DRAFT))
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[OrderTaskResponse]:
    """Create and deterministically validate a structured order draft."""
    service = OrderDraftService(
        db,
        inventory_max_age_minutes=settings.inventory_max_age_minutes,
    )
    task = service.create_structured_draft(
        items=_to_item_inputs(payload.items),
        customer_identifier=payload.customer_identifier,
        whatsapp_number=payload.whatsapp_number,
        delivery_address=payload.delivery_address,
        created_by_user_id=current_user.id,
    )
    return ok(_to_order_response(task))


@router.get("/{order_id}", response_model=ApiResponse[OrderTaskResponse])
def get_order(
    order_id: str,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.VIEW_ORDERS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[OrderTaskResponse]:
    """Retrieve order task and draft details by UUID or task_number."""
    task = OrderDraftService(db).get_order(order_id)
    return ok(_to_order_response(task))


@router.patch("/{order_id}/draft", response_model=ApiResponse[OrderTaskResponse])
def update_order_draft(
    order_id: str,
    payload: UpdateOrderDraftRequest,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.EDIT_ORDER_DRAFT))
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[OrderTaskResponse]:
    """Update draft items or delivery address and re-run deterministic validation."""
    service = OrderDraftService(
        db,
        inventory_max_age_minutes=settings.inventory_max_age_minutes,
    )
    task = service.update_draft(
        order_id,
        items=_to_item_inputs(payload.items) if payload.items is not None else None,
        delivery_address=payload.delivery_address,
    )
    return ok(_to_order_response(task))


@router.post("/{order_id}/cancel", response_model=ApiResponse[OrderTaskResponse])
def cancel_order(
    order_id: str,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.EDIT_ORDER_DRAFT))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[OrderTaskResponse]:
    """Cancel an active order task."""
    task = OrderDraftService(db).cancel_order(order_id)
    return ok(_to_order_response(task))
