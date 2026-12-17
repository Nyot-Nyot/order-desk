"""Products REST endpoints (/api/v1/products/*)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from apps.api.dependencies import get_current_user, require_permission
from modules.products.api.schemas import (
    CreateProductAliasRequest,
    CreateProductAliasResponse,
    CreateProductRequest,
    CreateProductResponse,
    CreateUnitConversionRequest,
    ProductAliasResponse,
    ProductImportResponse,
    ProductImportRowErrorResponse,
    ProductResponse,
    ProductSearchCandidateResponse,
    ProductSearchResponse,
    UnitConversionResponse,
    UpdateProductRequest,
    UpdateProductResponse,
)
from modules.products.application.services import ProductService
from modules.products.infrastructure.models import (
    ProductAliasModel,
    ProductModel,
    UnitConversionModel,
)
from modules.tenants.application.services import resolve_tenant_for_user
from modules.users.domain.entities import AuthenticatedUser
from shared.database.session import get_db
from shared.exceptions.errors import NotFoundError, ValidationAppError
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/products", tags=["products"])


def _to_alias_response(alias: ProductAliasModel) -> ProductAliasResponse:
    return ProductAliasResponse(
        id=alias.id,
        alias=alias.alias,
        normalized_alias=alias.normalized_alias,
        created_at=alias.created_at,
    )


def _to_product_response(product: ProductModel) -> ProductResponse:
    return ProductResponse(
        id=product.id,
        sku=product.sku,
        name=product.name,
        brand=product.brand,
        description=product.description,
        base_unit=product.base_unit,
        selling_unit=product.selling_unit,
        status=product.status,
        aliases=[_to_alias_response(a) for a in product.aliases],
        created_at=product.created_at,
        updated_at=product.updated_at,
    )


def _to_conversion_response(conv: UnitConversionModel) -> UnitConversionResponse:
    return UnitConversionResponse(
        id=conv.id,
        product_id=conv.product_id,
        from_unit=conv.from_unit,
        to_unit=conv.to_unit,
        factor=conv.factor,
        is_active=conv.is_active,
        created_at=conv.created_at,
    )


@router.get("", response_model=ApiResponse[PaginatedData[ProductResponse]])
def list_products(
    _current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    search: Annotated[str | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApiResponse[PaginatedData[ProductResponse]]:
    """List products from the official catalog."""
    items, total = ProductService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).list_products(
        search=search,
        status=status,
        limit=limit,
        offset=offset,
    )
    return ok(
        PaginatedData(
            items=[_to_product_response(item) for item in items],
            meta=PaginatedMeta(total=total, limit=limit, offset=offset),
        )
    )


@router.get("/search", response_model=ApiResponse[ProductSearchResponse])
def search_products(
    q: Annotated[str, Query(min_length=1)],
    _current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    include_inactive: Annotated[bool, Query()] = False,
) -> ApiResponse[ProductSearchResponse]:
    """Search products by SKU, official name, configured alias, or fuzzy fallback."""
    result = ProductService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).search_products(q, include_inactive=include_inactive)
    return ok(
        ProductSearchResponse(
            query=result.query,
            is_ambiguous=result.is_ambiguous,
            candidates=[
                ProductSearchCandidateResponse(
                    product=_to_product_response(match.product),
                    match_type=match.match_type,
                    matched_term=match.matched_term,
                    score=match.score,
                )
                for match in result.candidates
            ],
        )
    )


@router.get("/unit-conversions", response_model=ApiResponse[list[UnitConversionResponse]])
def list_unit_conversions(
    _current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    product_identifier: Annotated[str | None, Query()] = None,
) -> ApiResponse[list[UnitConversionResponse]]:
    """List configured unit conversion rules."""
    items = ProductService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).list_unit_conversions(product_identifier=product_identifier)
    return ok([_to_conversion_response(item) for item in items])


@router.post("/unit-conversions", response_model=ApiResponse[UnitConversionResponse])
def create_unit_conversion(
    payload: CreateUnitConversionRequest,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_PRODUCTS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[UnitConversionResponse]:
    """Register a unit conversion rule (Owner and Manager only)."""
    conversion = ProductService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).register_unit_conversion(
        from_unit=payload.from_unit,
        to_unit=payload.to_unit,
        factor=payload.factor,
        product_identifier=payload.product_identifier,
    )
    return ok(_to_conversion_response(conversion))


@router.get("/{product_id}", response_model=ApiResponse[ProductResponse])
def get_product(
    product_id: str,
    _current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[ProductResponse]:
    """Retrieve a single product by UUID or SKU."""
    product = ProductService(db, tenant=resolve_tenant_for_user(db, _current_user.id)).get_product(
        product_id
    )
    return ok(_to_product_response(product))


@router.post("", response_model=ApiResponse[CreateProductResponse])
def create_product(
    payload: CreateProductRequest,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_PRODUCTS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[CreateProductResponse]:
    """Create a single catalog product manually (Owner and Manager only)."""
    product = ProductService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).create_product(
        sku=payload.sku,
        name=payload.name,
        brand=payload.brand,
        description=payload.description,
        base_unit=payload.base_unit,
        selling_unit=payload.selling_unit,
        status=payload.status,
    )
    return ok(
        CreateProductResponse(
            product=_to_product_response(product),
        )
    )


@router.patch("/{product_id}", response_model=ApiResponse[UpdateProductResponse])
def update_product(
    product_id: str,
    payload: UpdateProductRequest,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_PRODUCTS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[UpdateProductResponse]:
    """Update fields of an existing catalog product (Owner and Manager only)."""
    try:
        product_uuid = UUID(product_id)
    except ValueError as exc:
        raise NotFoundError(
            code="PRODUCT_NOT_FOUND", message=f"Product '{product_id}' was not found"
        ) from exc
    product = ProductService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).update_product(
        product_uuid,
        name=payload.name,
        brand=payload.brand,
        description=payload.description,
        base_unit=payload.base_unit,
        selling_unit=payload.selling_unit,
        status=payload.status,
    )
    return ok(
        UpdateProductResponse(
            product=_to_product_response(product),
        )
    )


@router.post("/import", response_model=ApiResponse[ProductImportResponse])
async def import_products(
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_PRODUCTS))
    ],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),  # noqa: B008
) -> ApiResponse[ProductImportResponse]:
    """Import products from a CSV upload (Owner and Manager only)."""
    raw_bytes = await file.read()
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationAppError(
            code="INVALID_CSV_ENCODING",
            message="CSV file must be UTF-8 encoded",
        ) from exc

    result = ProductService(db, tenant=resolve_tenant_for_user(db, _current_user.id)).import_csv(
        text
    )
    return ok(
        ProductImportResponse(
            created=result.created,
            rejected=result.rejected,
            errors=[
                ProductImportRowErrorResponse(
                    row_number=err.row_number,
                    sku=err.sku,
                    reason=err.reason,
                )
                for err in result.errors
            ],
        )
    )


@router.post("/{product_id}/aliases", response_model=ApiResponse[CreateProductAliasResponse])
def add_product_alias(
    product_id: str,
    payload: CreateProductAliasRequest,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.MANAGE_PRODUCTS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[CreateProductAliasResponse]:
    """Add an alternative alias to a product (Owner and Manager only)."""
    result = ProductService(db, tenant=resolve_tenant_for_user(db, _current_user.id)).add_alias(
        product_id, payload.alias
    )
    return ok(
        CreateProductAliasResponse(
            alias=_to_alias_response(result.alias),
            is_ambiguous=result.is_ambiguous,
            ambiguous_with_skus=result.ambiguous_with_skus,
        )
    )
