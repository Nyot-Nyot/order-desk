"""Inventory REST endpoints (/api/v1/inventory/*)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.api.dependencies import get_current_user, require_permission
from modules.audit.application.services import AuditService
from modules.audit.domain.enums import ActorType
from modules.inventory.api.schemas import (
    AdjustInventoryStockRequest,
    InventoryItemResponse,
    InventoryListResponse,
    InventorySummaryResponse,
    SetInventoryStockRequest,
)
from modules.inventory.application.services import InventoryService, InventoryStockEntry
from modules.inventory.domain.rules import InventoryStockStatus
from modules.tenants.application.services import resolve_tenant_for_user
from modules.tenants.infrastructure.models import TenantModel
from modules.users.domain.entities import AuthenticatedUser
from shared.config import get_settings
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/inventory", tags=["inventory"])


def _service(db: Session, tenant: TenantModel) -> InventoryService:
    return InventoryService(
        db,
        tenant=tenant,
        max_age_minutes=get_settings().inventory_max_age_minutes,
    )


def _to_item_response(
    entry: InventoryStockEntry,
    *,
    warehouse_id: str,
) -> InventoryItemResponse:
    product = entry.product
    record = entry.record
    return InventoryItemResponse(
        product_id=product.id,
        sku=product.sku,
        product_name=product.name,
        product_status=product.status,
        base_unit=product.base_unit,
        selling_unit=product.selling_unit,
        warehouse_id=record.warehouse_id if record is not None else warehouse_id,
        has_inventory_record=record is not None,
        available_quantity=record.available_quantity if record is not None else None,
        reserved_quantity=record.reserved_quantity if record is not None else None,
        sellable_quantity=entry.sellable_quantity,
        unit=record.unit if record is not None else None,
        recorded_at=record.recorded_at if record is not None else None,
        is_fresh=entry.is_fresh,
        stock_status=entry.stock_status.value,
    )


def _audit_stock_change(
    db: Session,
    *,
    tenant: TenantModel,
    current_user: AuthenticatedUser,
    entry: InventoryStockEntry,
    action: str,
    details: dict[str, object],
) -> None:
    record = entry.record
    AuditService(db, tenant=tenant).record(
        actor_type=ActorType.USER,
        actor_id=str(current_user.id),
        action=action,
        entity_type="inventory_record",
        entity_id=str(record.id) if record is not None else str(entry.product.id),
        details=details,
    )
    db.commit()


@router.get("", response_model=ApiResponse[InventoryListResponse])
def list_inventory(
    _current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    search: Annotated[str | None, Query()] = None,
    status: Annotated[InventoryStockStatus | None, Query()] = None,
    warehouse_id: Annotated[str, Query(min_length=1, max_length=64)] = "MAIN",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApiResponse[InventoryListResponse]:
    """List catalog products with stock levels, freshness, and summary counters."""
    tenant = resolve_tenant_for_user(db, _current_user.id)
    entries, total, summary = _service(db, tenant).list_stock(
        search=search,
        status=status.value if status is not None else None,
        warehouse_id=warehouse_id,
        limit=limit,
        offset=offset,
    )
    return ok(
        InventoryListResponse(
            items=[_to_item_response(entry, warehouse_id=warehouse_id) for entry in entries],
            meta=PaginatedMeta(total=total, limit=limit, offset=offset),
            summary=InventorySummaryResponse(
                total_products=summary.total_products,
                available_count=summary.available_count,
                out_of_stock_count=summary.out_of_stock_count,
                stale_count=summary.stale_count,
                unrecorded_count=summary.unrecorded_count,
            ),
        )
    )


@router.get("/{product_id}", response_model=ApiResponse[InventoryItemResponse])
def get_inventory_item(
    product_id: str,
    _current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    warehouse_id: Annotated[str, Query(min_length=1, max_length=64)] = "MAIN",
) -> ApiResponse[InventoryItemResponse]:
    """Retrieve stock status for one product by UUID or SKU."""
    tenant = resolve_tenant_for_user(db, _current_user.id)
    entry = _service(db, tenant).get_stock(product_id, warehouse_id=warehouse_id)
    return ok(_to_item_response(entry, warehouse_id=warehouse_id))


@router.put("/{product_id}", response_model=ApiResponse[InventoryItemResponse])
def set_inventory_stock(
    product_id: str,
    payload: SetInventoryStockRequest,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_PRODUCTS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[InventoryItemResponse]:
    """Set absolute available stock for a product (Owner and Manager only)."""
    tenant = resolve_tenant_for_user(db, _current_user.id)
    entry = _service(db, tenant).set_stock(
        product_id,
        available_quantity=payload.available_quantity,
        unit=payload.unit,
        warehouse_id=payload.warehouse_id,
    )
    record = entry.record
    _audit_stock_change(
        db,
        tenant=tenant,
        current_user=_current_user,
        entry=entry,
        action="inventory.stock_updated",
        details={
            "product_id": str(entry.product.id),
            "sku": entry.product.sku,
            "available_quantity": str(record.available_quantity) if record is not None else None,
            "reserved_quantity": str(record.reserved_quantity) if record is not None else None,
            "unit": record.unit if record is not None else None,
            "warehouse_id": payload.warehouse_id,
        },
    )
    return ok(_to_item_response(entry, warehouse_id=payload.warehouse_id))


@router.post("/{product_id}/adjust", response_model=ApiResponse[InventoryItemResponse])
def adjust_inventory_stock(
    product_id: str,
    payload: AdjustInventoryStockRequest,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_PRODUCTS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[InventoryItemResponse]:
    """Add to or subtract from available stock for a product (Owner and Manager only)."""
    tenant = resolve_tenant_for_user(db, _current_user.id)
    entry = _service(db, tenant).adjust_stock(
        product_id,
        delta=payload.delta,
        unit=payload.unit,
        warehouse_id=payload.warehouse_id,
    )
    record = entry.record
    _audit_stock_change(
        db,
        tenant=tenant,
        current_user=_current_user,
        entry=entry,
        action="inventory.stock_adjusted",
        details={
            "product_id": str(entry.product.id),
            "sku": entry.product.sku,
            "delta": str(payload.delta),
            "adjustment_unit": payload.unit or (record.unit if record is not None else None),
            "available_quantity": str(record.available_quantity) if record is not None else None,
            "unit": record.unit if record is not None else None,
            "warehouse_id": payload.warehouse_id,
        },
    )
    return ok(_to_item_response(entry, warehouse_id=payload.warehouse_id))
