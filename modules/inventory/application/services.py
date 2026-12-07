"""Inventory application service for stock updates and freshness-aware validation."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from modules.inventory.domain.rules import InventoryCheckStatus, is_inventory_fresh
from modules.inventory.infrastructure.models import InventoryRecordModel
from modules.inventory.infrastructure.repositories import InventoryRepository
from modules.pricing.domain.rules import ensure_utc
from modules.products.application.services import ProductService
from modules.products.domain.rules import normalize_unit
from shared.database.base import utc_now
from shared.exceptions.errors import ValidationAppError


@dataclass(frozen=True, slots=True)
class InventoryCheckResult:
    """Authoritative stock availability outcome."""

    status: InventoryCheckStatus
    is_available: bool
    sellable_quantity: Decimal | None
    requested_quantity: Decimal
    unit: str
    recorded_at: datetime | None
    reason: str | None = None


class InventoryService:
    """Validates stock availability against recorded snapshots and freshness bounds."""

    def __init__(
        self,
        db: Session,
        *,
        repo: InventoryRepository | None = None,
        product_service: ProductService | None = None,
        max_age_minutes: int = 1440,
    ) -> None:
        self._db = db
        self._repo = repo or InventoryRepository(db)
        self._products = product_service or ProductService(db)
        self._max_age_minutes = max_age_minutes

    def upsert_stock(
        self,
        *,
        product_id: UUID,
        available_quantity: Decimal,
        unit: str,
        reserved_quantity: Decimal = Decimal("0"),
        warehouse_id: str = "MAIN",
        recorded_at: datetime | None = None,
    ) -> InventoryRecordModel:
        """Create or update an inventory record for a product and warehouse."""
        if available_quantity < 0 or reserved_quantity < 0:
            raise ValidationAppError(
                code="INVALID_INVENTORY_QUANTITY",
                message="Inventory quantities cannot be negative",
            )
        norm_unit = normalize_unit(unit)
        ts = ensure_utc(recorded_at or utc_now())
        existing = self._repo.get_record(product_id=product_id, warehouse_id=warehouse_id)
        if existing is None:
            record = InventoryRecordModel(
                product_id=product_id,
                warehouse_id=warehouse_id,
                available_quantity=available_quantity,
                reserved_quantity=reserved_quantity,
                unit=norm_unit,
                recorded_at=ts,
            )
        else:
            existing.available_quantity = available_quantity
            existing.reserved_quantity = reserved_quantity
            existing.unit = norm_unit
            existing.recorded_at = ts
            record = existing
        self._repo.save(record)
        self._db.commit()
        return record

    def check_availability(
        self,
        *,
        product_id: UUID,
        requested_quantity: Decimal,
        requested_unit: str,
        warehouse_id: str = "MAIN",
        as_of: datetime | None = None,
    ) -> InventoryCheckResult:
        """Check whether sellable stock covers the requested quantity and is fresh."""
        check_time = ensure_utc(as_of or utc_now())
        norm_req_unit = normalize_unit(requested_unit)
        record = self._repo.get_record(product_id=product_id, warehouse_id=warehouse_id)

        if record is None:
            return InventoryCheckResult(
                status=InventoryCheckStatus.SOURCE_UNAVAILABLE,
                is_available=False,
                sellable_quantity=None,
                requested_quantity=requested_quantity,
                unit=norm_req_unit,
                recorded_at=None,
                reason="No inventory record found",
            )

        rec_time = ensure_utc(record.recorded_at)
        if not is_inventory_fresh(
            recorded_at=rec_time,
            as_of=check_time,
            max_age_minutes=self._max_age_minutes,
        ):
            return InventoryCheckResult(
                status=InventoryCheckStatus.SOURCE_UNAVAILABLE,
                is_available=False,
                sellable_quantity=None,
                requested_quantity=requested_quantity,
                unit=record.unit,
                recorded_at=rec_time,
                reason="Inventory snapshot is stale and exceeds freshness threshold",
            )

        try:
            converted = self._products.convert_quantity(
                product_id=product_id,
                quantity=requested_quantity,
                from_unit=norm_req_unit,
                to_unit=record.unit,
            )
        except ValidationAppError as exc:
            return InventoryCheckResult(
                status=InventoryCheckStatus.SOURCE_UNAVAILABLE,
                is_available=False,
                sellable_quantity=None,
                requested_quantity=requested_quantity,
                unit=record.unit,
                recorded_at=rec_time,
                reason=exc.message,
            )

        sellable = max(
            Decimal("0"),
            Decimal(record.available_quantity) - Decimal(record.reserved_quantity),
        )
        needed = converted.normalized_quantity
        if sellable >= needed:
            return InventoryCheckResult(
                status=InventoryCheckStatus.AVAILABLE,
                is_available=True,
                sellable_quantity=sellable,
                requested_quantity=needed,
                unit=record.unit,
                recorded_at=rec_time,
            )

        return InventoryCheckResult(
            status=InventoryCheckStatus.INSUFFICIENT,
            is_available=False,
            sellable_quantity=sellable,
            requested_quantity=needed,
            unit=record.unit,
            recorded_at=rec_time,
            reason=f"Requested {needed} {record.unit}, only {sellable} {record.unit} sellable",
        )
