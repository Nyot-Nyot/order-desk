"""Products repository operations."""

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from modules.products.infrastructure.models import ProductAliasModel, ProductModel


class ProductRepository:
    """Data access layer for products and product aliases."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, product_id: UUID) -> ProductModel | None:
        """Fetch product by UUID with aliases loaded."""
        stmt = (
            select(ProductModel)
            .options(selectinload(ProductModel.aliases))
            .where(ProductModel.id == product_id)
        )
        return self._db.scalar(stmt)

    def get_by_sku(self, sku: str) -> ProductModel | None:
        """Fetch product by exact SKU (trimmed)."""
        stmt = (
            select(ProductModel)
            .options(selectinload(ProductModel.aliases))
            .where(func.lower(ProductModel.sku) == sku.strip().lower())
        )
        return self._db.scalar(stmt)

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
            .where(ProductAliasModel.normalized_alias == normalized_alias)
        )
        return list(self._db.scalars(stmt).all())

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
        return list(self._db.scalars(stmt.order_by(ProductModel.sku.asc())).all())
