"""Customers REST endpoints (/api/v1/customers/*)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from apps.api.dependencies import get_current_user, require_permission
from modules.customers.api.schemas import (
    CreateCustomerRequest,
    CreateCustomerResponse,
    CustomerImportResponse,
    CustomerImportRowErrorResponse,
    CustomerResponse,
    UpdateCustomerRequest,
    UpdateCustomerResponse,
)
from modules.customers.application.services import CustomerService
from modules.customers.infrastructure.models import CustomerModel
from modules.tenants.application.services import resolve_tenant_for_user
from modules.users.domain.entities import AuthenticatedUser
from shared.config import get_settings
from shared.database.session import get_db
from shared.exceptions.errors import NotFoundError, ValidationAppError
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/customers", tags=["customers"])


def _to_customer_response(model: CustomerModel) -> CustomerResponse:
    return CustomerResponse(
        id=model.id,
        customer_code=model.customer_code,
        name=model.name,
        whatsapp_number=model.whatsapp_number,
        whatsapp_conflict=model.whatsapp_conflict,
        status=model.status,
        default_delivery_address=model.default_delivery_address,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


@router.get("", response_model=ApiResponse[PaginatedData[CustomerResponse]])
def list_customers(
    _current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    search: Annotated[str | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApiResponse[PaginatedData[CustomerResponse]]:
    """List customer accounts with optional search and status filter."""
    service = CustomerService(db, tenant=resolve_tenant_for_user(db, _current_user.id))
    items, total = service.list_customers(search=search, status=status, limit=limit, offset=offset)
    return ok(
        PaginatedData(
            items=[_to_customer_response(item) for item in items],
            meta=PaginatedMeta(total=total, limit=limit, offset=offset),
        )
    )


@router.get("/{customer_id}", response_model=ApiResponse[CustomerResponse])
def get_customer(
    customer_id: str,
    _current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[CustomerResponse]:
    """Fetch a single customer by UUID or customer_code."""
    customer = CustomerService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).get_customer(customer_id)
    return ok(_to_customer_response(customer))


@router.post("", response_model=ApiResponse[CreateCustomerResponse])
def create_customer(
    payload: CreateCustomerRequest,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_CUSTOMERS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[CreateCustomerResponse]:
    """Create a single customer account manually (Owner and Manager only)."""
    customer = CustomerService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).create_customer(
        customer_code=payload.customer_code,
        name=payload.name,
        whatsapp_number=payload.whatsapp_number,
        status=payload.status,
        default_delivery_address=payload.default_delivery_address,
    )
    return ok(
        CreateCustomerResponse(
            customer=_to_customer_response(customer),
        )
    )


@router.patch("/{customer_id}", response_model=ApiResponse[UpdateCustomerResponse])
def update_customer(
    customer_id: str,
    payload: UpdateCustomerRequest,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_CUSTOMERS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[UpdateCustomerResponse]:
    """Update fields of an existing customer account (Owner and Manager only)."""
    try:
        customer_uuid = UUID(customer_id)
    except ValueError as exc:
        raise NotFoundError(
            code="CUSTOMER_NOT_FOUND", message=f"Customer '{customer_id}' was not found"
        ) from exc
    customer = CustomerService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).update_customer(
        customer_uuid,
        name=payload.name,
        whatsapp_number=payload.whatsapp_number,
        status=payload.status,
        default_delivery_address=payload.default_delivery_address,
    )
    return ok(
        UpdateCustomerResponse(
            customer=_to_customer_response(customer),
        )
    )


@router.delete("/{customer_id}", response_model=ApiResponse[dict[str, str]])
def delete_customer(
    customer_id: str,
    current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_CUSTOMERS))
    ],
    db: Annotated[Session, Depends(get_db)],
    force: Annotated[bool, Query()] = False,
) -> ApiResponse[dict[str, str]]:
    """Permanently delete a customer (Owner/Manager).

    Plain deletes refuse customers with transactional history (409
    ``CUSTOMER_HAS_HISTORY``). ``?force=true`` also deletes their history
    tree, but is restricted to non-production demo environments so test
    accounts can be cleaned up at a booth without enabling dangerous
    deletes in production.
    """
    try:
        customer_uuid = UUID(customer_id)
    except ValueError as exc:
        raise NotFoundError(
            code="CUSTOMER_NOT_FOUND", message=f"Customer '{customer_id}' was not found"
        ) from exc
    allow_force = get_settings().app_env.strip().lower() != "production"
    result = CustomerService(
        db, tenant=resolve_tenant_for_user(db, current_user.id)
    ).delete_customer(
        customer_uuid,
        actor_id=current_user.id,
        force=force,
        allow_force=allow_force,
    )
    return ok(
        {
            "status": "deleted",
            "customer_id": str(result.id),
            "customer_code": result.customer_code,
            "forced": "true" if result.forced else "false",
        }
    )


@router.post("/import", response_model=ApiResponse[CustomerImportResponse])
async def import_customers(
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_CUSTOMERS))
    ],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),  # noqa: B008
) -> ApiResponse[CustomerImportResponse]:
    """Import customers from a CSV upload (Owner and Manager only)."""
    raw_bytes = await file.read()
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationAppError(
            code="INVALID_CSV_ENCODING",
            message="CSV file must be UTF-8 encoded",
        ) from exc

    result = CustomerService(db, tenant=resolve_tenant_for_user(db, _current_user.id)).import_csv(
        text
    )
    return ok(
        CustomerImportResponse(
            created=result.created,
            rejected=result.rejected,
            conflicts=result.conflicts,
            errors=[
                CustomerImportRowErrorResponse(
                    row_number=err.row_number,
                    customer_code=err.customer_code,
                    reason=err.reason,
                )
                for err in result.errors
            ],
        )
    )
