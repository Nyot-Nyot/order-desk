"""Products REST endpoints (/api/v1/products/*)."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from apps.api.dependencies import get_current_user, require_permission
from modules.products.api.schemas import (
    CreateProductAliasRequest,
    CreateProductAliasResponse,
    ProductAliasResponse,
    ProductImportResponse,
    ProductImportRowErrorResponse,
    ProductResponse,
    ProductSearchCandidateResponse,
    ProductSearchResponse,
)
from modules.products.application.services import ProductService
from modules.products.infrastructure.models import ProductAliasModel, ProductModel
from modules.users.domain.entities import AuthenticatedUser
from shared.database.session import get_db
from shared.exceptions.errors import ValidationAppError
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
    items, total = ProductService(db).list_products(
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
    """Search products by SKU, official name, or configured alias."""
    result = ProductService(db).search_products(q, include_inactive=include_inactive)
    return ok(
        ProductSearchResponse(
            query=result.query,
            is_ambiguous=result.is_ambiguous,
            candidates=[
                ProductSearchCandidateResponse(
                    product=_to_product_response(match.product),
                    match_type=match.match_type,
                    matched_term=match.matched_term,
                )
                for match in result.candidates
            ],
        )
    )


@router.get("/{product_id}", response_model=ApiResponse[ProductResponse])
def get_product(
    product_id: str,
    _current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[ProductResponse]:
    """Retrieve a single product by UUID or SKU."""
    product = ProductService(db).get_product(product_id)
    return ok(_to_product_response(product))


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

    result = ProductService(db).import_csv(text)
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
    result = ProductService(db).add_alias(product_id, payload.alias)
    return ok(
        CreateProductAliasResponse(
            alias=_to_alias_response(result.alias),
            is_ambiguous=result.is_ambiguous,
            ambiguous_with_skus=result.ambiguous_with_skus,
        )
    )
