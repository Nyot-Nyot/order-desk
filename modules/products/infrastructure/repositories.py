"""Products repository operations."""

from typing import TypeVar
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql import Select

from modules.products.infrastructure.models import (
    ProductAliasModel,
    ProductModel,
    UnitConversionModel,
)
from modules.tenants.application.services import tenant_id_filter
from modules.tenants.infrastructure.models import TenantModel

_T = TypeVar("_T")


class ProductRepository:
    """Data access layer for products, aliases, and unit conversions."""

    def __init__(self, db: Session, tenant: TenantModel | None = None) -> None:
        self._db = db
        self._tenant = tenant

    def _scoped(
        self,
        stmt: Select[_T],
        column=ProductModel.tenant_id,  # noqa: ANN001
    ) -> Select[_T]:
        if self._tenant is None:
            return stmt
        return stmt.where(tenant_id_filter(column, self._tenant))

    def get_by_id(self, product_id: UUID) -> ProductModel | None:
        """Fetch product by UUID with aliases loaded."""
        stmt = (
            select(ProductModel)
            .options(selectinload(ProductModel.aliases))
            .where(ProductModel.id == product_id)
        )
        return self._db.scalar(self._scoped(stmt))

    def get_by_sku(self, sku: str) -> ProductModel | None:
        """Fetch product by exact SKU (trimmed)."""
        stmt = (
            select(ProductModel)
            .options(selectinload(ProductModel.aliases))
            .where(func.lower(ProductModel.sku) == sku.strip().lower())
        )
        return self._db.scalar(self._scoped(stmt))

    def list_products(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ProductModel], int]:
        """Return paginated products and total count."""
        stmt = select(ProductModel).options(selectinload(ProductModel.aliases))
        count_stmt = select(func.count()).select_from(ProductModel)

        filters = []
        if self._tenant is not None:
            filters.append(tenant_id_filter(ProductModel.tenant_id, self._tenant))
        if status:
            filters.append(ProductModel.status == status)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    ProductModel.sku.ilike(pattern),
                    ProductModel.name.ilike(pattern),
                    ProductModel.brand.ilike(pattern),
                )
            )
        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int(self._db.scalar(count_stmt) or 0)
        items = list(
            self._db.scalars(
                stmt.order_by(ProductModel.sku.asc()).limit(limit).offset(offset)
            ).all()
        )
        return items, total

    def create(self, product: ProductModel) -> ProductModel:
        """Persist a new product."""
        self._db.add(product)
        self._db.flush()
        return product

    def find_aliases(self, normalized_alias: str) -> list[ProductAliasModel]:
        """Return all alias records matching a normalized alias across all SKUs."""
        stmt = (
            select(ProductAliasModel)
            .options(selectinload(ProductAliasModel.product))
            .join(ProductModel, ProductAliasModel.product_id == ProductModel.id)
            .where(ProductAliasModel.normalized_alias == normalized_alias)
        )
        return list(self._db.scalars(self._scoped(stmt)).all())

    def add_alias(self, alias: ProductAliasModel) -> ProductAliasModel:
        """Persist a new product alias."""
        self._db.add(alias)
        self._db.flush()
        return alias

    def search_candidates(
        self, query: str, *, include_inactive: bool = False
    ) -> list[ProductModel]:
        """Retrieve candidate products matching SKU, name, brand, or alias."""
        pattern = f"%{query.strip()}%"
        alias_product_ids = select(ProductAliasModel.product_id).where(
            ProductAliasModel.normalized_alias.ilike(pattern)
        )
        stmt = (
            select(ProductModel)
            .options(selectinload(ProductModel.aliases))
            .where(
                or_(
                    ProductModel.sku.ilike(pattern),
                    ProductModel.name.ilike(pattern),
                    ProductModel.brand.ilike(pattern),
                    ProductModel.id.in_(alias_product_ids),
                )
            )
        )
        if not include_inactive:
            stmt = stmt.where(ProductModel.status == "active")
        return list(self._db.scalars(self._scoped(stmt).order_by(ProductModel.sku.asc())).all())

    def list_all_for_fuzzy(self, *, include_inactive: bool = False) -> list[ProductModel]:
        """Load products with aliases for deterministic fuzzy fallback matching."""
        stmt = select(ProductModel).options(selectinload(ProductModel.aliases))
        if not include_inactive:
            stmt = stmt.where(ProductModel.status == "active")
        return list(self._db.scalars(self._scoped(stmt).order_by(ProductModel.sku.asc())).all())

    def get_unit_conversion(
        self,
        *,
        product_id: UUID | None,
        from_unit: str,
        to_unit: str,
    ) -> UnitConversionModel | None:
        """Look up an active conversion rule for a specific product or global scope."""
        stmt = select(UnitConversionModel).where(
            UnitConversionModel.from_unit == from_unit,
            UnitConversionModel.to_unit == to_unit,
            UnitConversionModel.is_active.is_(True),
        )
        if product_id is None:
            stmt = stmt.where(UnitConversionModel.product_id.is_(None))
        else:
            stmt = stmt.where(UnitConversionModel.product_id == product_id)
        return self._db.scalar(stmt)

    def create_unit_conversion(self, conversion: UnitConversionModel) -> UnitConversionModel:
        """Persist a unit conversion rule."""
        self._db.add(conversion)
        self._db.flush()
        return conversion

    def list_unit_conversions(self, product_id: UUID | None = None) -> list[UnitConversionModel]:
        """List configured unit conversion rules."""
        stmt = select(UnitConversionModel).where(UnitConversionModel.is_active.is_(True))
        if product_id is not None:
            stmt = stmt.where(
                or_(
                    UnitConversionModel.product_id == product_id,
                    UnitConversionModel.product_id.is_(None),
                )
            )
        elif self._tenant is not None:
            # No product selected: global rules plus this tenant's product rules.
            stmt = stmt.outerjoin(
                ProductModel, UnitConversionModel.product_id == ProductModel.id
            ).where(
                or_(
                    UnitConversionModel.product_id.is_(None),
                    tenant_id_filter(ProductModel.tenant_id, self._tenant),
                )
            )
        return list(self._db.scalars(stmt.order_by(UnitConversionModel.from_unit.asc())).all())
