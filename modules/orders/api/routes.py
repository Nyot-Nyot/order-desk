"""Orders REST endpoints (/api/v1/orders/*)."""

import csv
import io
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from apps.api.dependencies import get_sales_order_gateway, require_permission
from modules.customers.infrastructure.models import CustomerModel
from modules.orders.api.schemas import (
    CreateOrderDraftRequest,
    CreateSalesOrderRequest,
    CreateSalesOrderResponse,
    OrderDraftResponse,
    OrderItemRequest,
    OrderItemResponse,
    OrderTaskResponse,
    SalesOrderItemResponse,
    SalesOrderResponse,
    UpdateOrderDraftRequest,
)
from modules.orders.application.ports import SalesOrderGateway
from modules.orders.application.sales_orders import SalesOrderService
from modules.orders.application.services import OrderDraftService, OrderItemInput
from modules.orders.infrastructure.models import OrderTaskModel, SalesOrderModel
from modules.products.infrastructure.models import ProductModel
from modules.tenants.application.services import resolve_tenant_for_user, tenant_id_filter
from modules.users.domain.entities import AuthenticatedUser
from shared.config import Settings, get_settings
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/orders", tags=["orders"])


def _load_order_lookups(
    db: Session,
    tasks: list[OrderTaskModel],
) -> tuple[dict[UUID, CustomerModel], dict[UUID, ProductModel]]:
    customer_ids = {task.customer_id for task in tasks if task.customer_id is not None}
    product_ids: set[UUID] = set()
    for task in tasks:
        if task.draft is not None:
            for item in task.draft.items:
                if item.product_id is not None:
                    product_ids.add(item.product_id)

    customers_by_id: dict[UUID, CustomerModel] = {}
    if customer_ids:
        for cust in db.scalars(select(CustomerModel).where(CustomerModel.id.in_(customer_ids))):
            customers_by_id[cust.id] = cust

    products_by_id: dict[UUID, ProductModel] = {}
    if product_ids:
        for prod in db.scalars(select(ProductModel).where(ProductModel.id.in_(product_ids))):
            products_by_id[prod.id] = prod

    return customers_by_id, products_by_id


def _to_order_response(
    task: OrderTaskModel,
    *,
    db: Session | None = None,
    customers_by_id: dict[UUID, CustomerModel] | None = None,
    products_by_id: dict[UUID, ProductModel] | None = None,
) -> OrderTaskResponse:
    if db is not None and (customers_by_id is None or products_by_id is None):
        customers_by_id, products_by_id = _load_order_lookups(db, [task])
    customers_by_id = customers_by_id or {}
    products_by_id = products_by_id or {}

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
                    product_sku=(
                        products_by_id[item.product_id].sku
                        if item.product_id and item.product_id in products_by_id
                        else None
                    ),
                    product_name=(
                        products_by_id[item.product_id].name
                        if item.product_id and item.product_id in products_by_id
                        else None
                    ),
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
    customer = customers_by_id.get(task.customer_id) if task.customer_id else None
    return OrderTaskResponse(
        id=task.id,
        task_number=task.task_number,
        customer_id=task.customer_id,
        customer_name=customer.name if customer else None,
        customer_code=customer.customer_code if customer else None,
        conversation_id=task.conversation_id,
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
    items, total = OrderDraftService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).list_orders(
        workflow_state=workflow_state,
        search=search,
        limit=limit,
        offset=offset,
    )
    customers_by_id, products_by_id = _load_order_lookups(db, items)
    return ok(
        PaginatedData(
            items=[
                _to_order_response(
                    item,
                    customers_by_id=customers_by_id,
                    products_by_id=products_by_id,
                )
                for item in items
            ],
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
        tenant=resolve_tenant_for_user(db, current_user.id),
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
    task = OrderDraftService(db, tenant=resolve_tenant_for_user(db, _current_user.id)).get_order(
        order_id
    )
    return ok(_to_order_response(task, db=db))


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
        tenant=resolve_tenant_for_user(db, _current_user.id),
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
    task = OrderDraftService(db, tenant=resolve_tenant_for_user(db, _current_user.id)).cancel_order(
        order_id
    )
    return ok(_to_order_response(task))


def _to_sales_order_response(so: SalesOrderModel) -> SalesOrderResponse:
    return SalesOrderResponse(
        id=so.id,
        order_number=so.order_number,
        idempotency_key=so.idempotency_key,
        order_task_id=so.order_task_id,
        quotation_id=so.quotation_id,
        confirmation_id=so.confirmation_id,
        customer_id=so.customer_id,
        currency=so.currency,
        subtotal_amount=so.subtotal_amount,
        discount_amount=so.discount_amount,
        tax_amount=so.tax_amount,
        total_amount=so.total_amount,
        delivery_address=so.delivery_address,
        status=so.status,
        external_reference=so.external_reference,
        created_at=so.created_at,
        items=[
            SalesOrderItemResponse(
                id=item.id,
                product_id=item.product_id,
                sku=item.sku,
                product_name=item.product_name,
                quantity=item.quantity,
                unit=item.unit,
                unit_price=item.unit_price,
                discount_amount=item.discount_amount,
                subtotal_amount=item.subtotal_amount,
                price_source_id=item.price_source_id,
            )
            for item in so.items
        ],
    )


@router.get("/{order_id}/sales-order", response_model=ApiResponse[SalesOrderResponse])
def get_sales_order(
    order_id: str,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.VIEW_ORDERS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[SalesOrderResponse]:
    """Retrieve the finalized sales order for an order task."""
    so = SalesOrderService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).get_sales_order_for_task(order_id)
    return ok(_to_sales_order_response(so))


@router.post("/{order_id}/sales-order", response_model=ApiResponse[CreateSalesOrderResponse])
def create_sales_order(
    order_id: str,
    current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.EDIT_ORDER_DRAFT))
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    gateway: Annotated[SalesOrderGateway, Depends(get_sales_order_gateway)],
    payload: CreateSalesOrderRequest | None = None,
) -> ApiResponse[CreateSalesOrderResponse]:
    """Create a sales order idempotently after confirmation and approval preconditions."""
    so, dedup = SalesOrderService(
        db, gateway=gateway, tenant=resolve_tenant_for_user(db, current_user.id)
    ).create_sales_order(
        order_id,
        idempotency_key=payload.idempotency_key if payload else None,
        max_auto_total=settings.auto_approve_max_total,
        actor_id=str(current_user.id),
    )
    return ok(
        CreateSalesOrderResponse(
            sales_order=_to_sales_order_response(so),
            deduplicated=dedup,
        )
    )


@router.post("/{order_id}/sales-order/reconcile", response_model=ApiResponse[SalesOrderResponse])
def reconcile_sales_order(
    order_id: str,
    current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.EDIT_ORDER_DRAFT))
    ],
    db: Annotated[Session, Depends(get_db)],
    gateway: Annotated[SalesOrderGateway, Depends(get_sales_order_gateway)],
) -> ApiResponse[SalesOrderResponse]:
    """Reconcile an uncertain sales order after a gateway timeout."""
    service = SalesOrderService(
        db, gateway=gateway, tenant=resolve_tenant_for_user(db, current_user.id)
    )
    existing = service.get_sales_order_for_task(order_id)
    reconciled = service.reconcile_sales_order(str(existing.id), actor_id=str(current_user.id))
    return ok(_to_sales_order_response(reconciled))


@router.get("/sales-orders/export")
def export_sales_orders_csv(
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.VIEW_ORDERS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Export all finalized sales orders as a CSV file."""
    stmt = (
        select(SalesOrderModel)
        .options(selectinload(SalesOrderModel.items))
        .where(
            tenant_id_filter(
                SalesOrderModel.tenant_id, resolve_tenant_for_user(db, _current_user.id)
            )
        )
        .order_by(SalesOrderModel.created_at.desc())
    )
    sales_orders = list(db.scalars(stmt).all())

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "order_number",
            "order_task_id",
            "quotation_id",
            "confirmation_id",
            "customer_id",
            "currency",
            "subtotal_amount",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "status",
            "delivery_address",
            "external_reference",
            "created_at",
        ]
    )
    for so in sales_orders:
        writer.writerow(
            [
                so.order_number,
                str(so.order_task_id),
                str(so.quotation_id),
                str(so.confirmation_id),
                str(so.customer_id),
                so.currency,
                str(so.subtotal_amount),
                str(so.discount_amount),
                str(so.tax_amount),
                str(so.total_amount),
                so.status,
                so.delivery_address or "",
                so.external_reference or "",
                so.created_at.isoformat(),
            ]
        )

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="sales_orders.csv"'},
    )
