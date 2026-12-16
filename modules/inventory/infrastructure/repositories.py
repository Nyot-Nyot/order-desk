"""Inventory repository operations."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.inventory.infrastructure.models import InventoryRecordModel


class InventoryRepository:
    """Data access layer for inventory snapshots."""

    def __init__(self, db: Session) -> None:
        self._db = db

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
