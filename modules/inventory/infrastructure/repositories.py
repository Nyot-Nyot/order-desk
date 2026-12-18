"""Inventory repository operations."""

from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from modules.inventory.infrastructure.models import InventoryRecordModel
from modules.products.infrastructure.models import ProductModel
from modules.tenants.application.services import tenant_id_filter
from modules.tenants.infrastructure.models import TenantModel


class InventoryRepository:
    """Data access layer for inventory snapshots."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def list_products_with_records(
        self,
        *,
        warehouse_id: str = "MAIN",
        tenant: TenantModel | None = None,
    ) -> list[tuple[ProductModel, InventoryRecordModel | None]]:
        """List catalog products outer-joined with their stock record for a warehouse."""
        stmt = (
            select(ProductModel, InventoryRecordModel)
            .outerjoin(
                InventoryRecordModel,
                and_(
                    InventoryRecordModel.product_id == ProductModel.id,
                    InventoryRecordModel.warehouse_id == warehouse_id,
                ),
            )
            .order_by(ProductModel.sku.asc())
        )
        if tenant is not None:
            stmt = stmt.where(tenant_id_filter(ProductModel.tenant_id, tenant))
        rows = self._db.execute(stmt).all()
        return [(row[0], row[1]) for row in rows]

    def get_record(
        self, *, product_id: UUID, warehouse_id: str = "MAIN"
    ) -> InventoryRecordModel | None:
        """Fetch stock record for a product and warehouse."""
        stmt = select(InventoryRecordModel).where(
            InventoryRecordModel.product_id == product_id,
            InventoryRecordModel.warehouse_id == warehouse_id,
        )
        return self._db.scalar(stmt)

    def get_record_for_update(
        self, *, product_id: UUID, warehouse_id: str = "MAIN"
    ) -> InventoryRecordModel | None:
        """Fetch stock record for a product with a row lock for deterministic reservation."""
        stmt = (
            select(InventoryRecordModel)
            .where(
                InventoryRecordModel.product_id == product_id,
                InventoryRecordModel.warehouse_id == warehouse_id,
            )
            .with_for_update()
        )
        return self._db.scalar(stmt)

    def save(self, record: InventoryRecordModel) -> InventoryRecordModel:
        """Persist or update an inventory snapshot."""
        self._db.add(record)
        self._db.flush()
        return record
