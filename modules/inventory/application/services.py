"""Inventory application service for stock updates and freshness-aware validation."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from modules.inventory.domain.rules import (
    InventoryCheckStatus,
    InventoryStockStatus,
    is_inventory_fresh,
)
from modules.inventory.infrastructure.models import InventoryRecordModel
from modules.inventory.infrastructure.repositories import InventoryRepository
from modules.pricing.domain.rules import ensure_utc
from modules.products.application.services import ProductService
from modules.products.domain.rules import normalize_unit
from modules.products.infrastructure.models import ProductModel
from modules.tenants.infrastructure.models import TenantModel
from shared.database.base import utc_now
from shared.exceptions.errors import ConflictError, ValidationAppError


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


@dataclass(frozen=True, slots=True)
class StockReservationRequest:
    """Line item requested for stock reservation."""

    product_id: UUID
    quantity: Decimal
    unit: str


@dataclass(frozen=True, slots=True)
class StockReservation:
    """Quantity actually reserved in the inventory record's own unit."""

    product_id: UUID
    quantity: Decimal
    unit: str
    warehouse_id: str


@dataclass(frozen=True, slots=True)
class InventoryStockEntry:
    """Tenant-scoped stock view for one product and warehouse."""

    product: ProductModel
    record: InventoryRecordModel | None
    is_fresh: bool
    stock_status: InventoryStockStatus

    @property
    def sellable_quantity(self) -> Decimal | None:
        """Sellable stock (`available - reserved`) when a record exists."""
        if self.record is None:
            return None
        return max(
            Decimal("0"),
            Decimal(self.record.available_quantity) - Decimal(self.record.reserved_quantity),
        )


@dataclass(frozen=True, slots=True)
class InventoryStockSummary:
    """Aggregate stock status counts for a tenant catalog."""

    total_products: int
    available_count: int
    out_of_stock_count: int
    stale_count: int
    unrecorded_count: int


class InventoryService:
    """Validates stock availability against recorded snapshots and freshness bounds."""

    def __init__(
        self,
        db: Session,
        *,
        repo: InventoryRepository | None = None,
        product_service: ProductService | None = None,
        max_age_minutes: int = 1440,
        tenant: TenantModel | None = None,
    ) -> None:
        self._db = db
        self._tenant = tenant
        self._repo = repo or InventoryRepository(db)
        self._products = product_service or ProductService(db, tenant=tenant)
        self._max_age_minutes = max_age_minutes

    def upsert_stock(
        self,
        *,
        product_id: UUID,
        available_quantity: Decimal,
        unit: str,
        reserved_quantity: Decimal | None = None,
        warehouse_id: str = "MAIN",
        recorded_at: datetime | None = None,
    ) -> InventoryRecordModel:
        """Create or update an inventory record for a product and warehouse.

        `reserved_quantity` tracks OrderDesk commitments, so it is preserved on update
        unless explicitly provided by the caller.
        """
        if available_quantity < 0 or (reserved_quantity is not None and reserved_quantity < 0):
            raise ValidationAppError(
                code="INVALID_INVENTORY_QUANTITY",
                message="Inventory quantities cannot be negative",
            )
        norm_unit = normalize_unit(unit)
        if not norm_unit:
            raise ValidationAppError(
                code="INVALID_INVENTORY_UNIT",
                message="Inventory unit cannot be empty",
            )
        ts = ensure_utc(recorded_at or utc_now())
        existing = self._repo.get_record(product_id=product_id, warehouse_id=warehouse_id)
        effective_reserved = (
            Decimal(reserved_quantity)
            if reserved_quantity is not None
            else Decimal(existing.reserved_quantity)
            if existing is not None
            else Decimal("0")
        )
        if available_quantity < effective_reserved:
            raise ConflictError(
                code="INVENTORY_BELOW_RESERVED",
                message=(
                    f"Available stock ({available_quantity} {norm_unit}) cannot be lower than "
                    f"reserved stock ({effective_reserved} {norm_unit})"
                ),
                details={
                    "available_quantity": str(available_quantity),
                    "reserved_quantity": str(effective_reserved),
                    "unit": norm_unit,
                },
            )
        if (
            existing is not None
            and normalize_unit(existing.unit) != norm_unit
            and effective_reserved > 0
        ):
            raise ConflictError(
                code="INVENTORY_UNIT_LOCKED",
                message=(
                    f"Inventory unit cannot change from '{existing.unit}' to '{norm_unit}' "
                    "while stock is reserved"
                ),
                details={"current_unit": existing.unit, "requested_unit": norm_unit},
            )
        if existing is None:
            record = InventoryRecordModel(
                product_id=product_id,
                warehouse_id=warehouse_id,
                available_quantity=available_quantity,
                reserved_quantity=effective_reserved,
                unit=norm_unit,
                recorded_at=ts,
            )
        else:
            existing.available_quantity = available_quantity
            if reserved_quantity is not None:
                existing.reserved_quantity = reserved_quantity
            existing.unit = norm_unit
            existing.recorded_at = ts
            record = existing
        self._repo.save(record)
        self._db.commit()
        return record

    # -- Stock management (dashboard admin) ---------------------------------

    def _build_entry(
        self,
        *,
        product: ProductModel,
        record: InventoryRecordModel | None,
        as_of: datetime,
    ) -> InventoryStockEntry:
        """Build a stock view with freshness-aware status for a product."""
        if record is None:
            return InventoryStockEntry(
                product=product,
                record=None,
                is_fresh=False,
                stock_status=InventoryStockStatus.UNRECORDED,
            )
        fresh = is_inventory_fresh(
            recorded_at=ensure_utc(record.recorded_at),
            as_of=as_of,
            max_age_minutes=self._max_age_minutes,
        )
        sellable = Decimal(record.available_quantity) - Decimal(record.reserved_quantity)
        if not fresh:
            status = InventoryStockStatus.STALE
        elif sellable > 0:
            status = InventoryStockStatus.AVAILABLE
        else:
            status = InventoryStockStatus.OUT_OF_STOCK
        return InventoryStockEntry(
            product=product,
            record=record,
            is_fresh=fresh,
            stock_status=status,
        )

    @staticmethod
    def _summarize(entries: list[InventoryStockEntry]) -> InventoryStockSummary:
        counts = {status: 0 for status in InventoryStockStatus}
        for entry in entries:
            counts[entry.stock_status] += 1
        return InventoryStockSummary(
            total_products=len(entries),
            available_count=counts[InventoryStockStatus.AVAILABLE],
            out_of_stock_count=counts[InventoryStockStatus.OUT_OF_STOCK],
            stale_count=counts[InventoryStockStatus.STALE],
            unrecorded_count=counts[InventoryStockStatus.UNRECORDED],
        )

    def list_stock(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        warehouse_id: str = "MAIN",
        limit: int = 50,
        offset: int = 0,
        as_of: datetime | None = None,
    ) -> tuple[list[InventoryStockEntry], int, InventoryStockSummary]:
        """List tenant catalog products with stock status, freshness, and summary."""
        if limit < 1 or offset < 0:
            raise ValidationAppError(
                code="INVALID_PAGINATION",
                message="limit must be positive and offset cannot be negative",
            )
        check_time = ensure_utc(as_of or utc_now())
        rows = self._repo.list_products_with_records(
            warehouse_id=warehouse_id,
            tenant=self._tenant,
        )
        all_entries = [
            self._build_entry(product=product, record=record, as_of=check_time)
            for product, record in rows
        ]
        summary = self._summarize(all_entries)
        entries = all_entries
        if search and search.strip():
            needle = search.strip().lower()
            entries = [
                entry
                for entry in entries
                if needle in entry.product.sku.lower()
                or needle in entry.product.name.lower()
                or needle in (entry.product.brand or "").lower()
            ]
        if status:
            try:
                wanted = InventoryStockStatus(status.strip().lower())
            except ValueError as exc:
                raise ValidationAppError(
                    code="INVALID_STOCK_STATUS",
                    message=f"Unknown stock status '{status}'",
                ) from exc
            entries = [entry for entry in entries if entry.stock_status == wanted]
        total = len(entries)
        return entries[offset : offset + limit], total, summary

    def get_stock(
        self,
        product_identifier: str,
        *,
        warehouse_id: str = "MAIN",
        as_of: datetime | None = None,
    ) -> InventoryStockEntry:
        """Return stock status for one tenant-scoped product (UUID or SKU)."""
        product = self._products.get_product(product_identifier)
        record = self._repo.get_record(product_id=product.id, warehouse_id=warehouse_id)
        return self._build_entry(
            product=product,
            record=record,
            as_of=ensure_utc(as_of or utc_now()),
        )

    def set_stock(
        self,
        product_identifier: str,
        *,
        available_quantity: Decimal,
        unit: str | None = None,
        warehouse_id: str = "MAIN",
        as_of: datetime | None = None,
    ) -> InventoryStockEntry:
        """Set absolute available stock for a product (stock opname)."""
        product = self._products.get_product(product_identifier)
        timestamp = ensure_utc(as_of or utc_now())
        existing = self._repo.get_record(product_id=product.id, warehouse_id=warehouse_id)
        if unit is not None:
            resolved_unit = normalize_unit(unit)
        elif existing is not None:
            resolved_unit = normalize_unit(existing.unit)
        else:
            resolved_unit = normalize_unit(product.selling_unit)
        record = self.upsert_stock(
            product_id=product.id,
            available_quantity=available_quantity,
            unit=resolved_unit,
            warehouse_id=warehouse_id,
            recorded_at=timestamp,
        )
        return self._build_entry(product=product, record=record, as_of=timestamp)

    def adjust_stock(
        self,
        product_identifier: str,
        *,
        delta: Decimal,
        unit: str | None = None,
        warehouse_id: str = "MAIN",
        as_of: datetime | None = None,
    ) -> InventoryStockEntry:
        """Apply a signed stock adjustment (stock in/out) to a product."""
        product = self._products.get_product(product_identifier)
        if delta == 0:
            raise ValidationAppError(
                code="INVALID_STOCK_ADJUSTMENT",
                message="Stock adjustment delta must not be zero",
            )
        if unit is not None and not normalize_unit(unit):
            raise ValidationAppError(
                code="INVALID_INVENTORY_UNIT",
                message="Inventory unit cannot be empty",
            )
        timestamp = ensure_utc(as_of or utc_now())
        existing = self._repo.get_record(product_id=product.id, warehouse_id=warehouse_id)
        requested_unit = normalize_unit(unit) if unit is not None else None
        if existing is None:
            if delta < 0:
                raise ConflictError(
                    code="INVENTORY_RECORD_MISSING",
                    message=(
                        f"No inventory record for product '{product.sku}' in warehouse "
                        f"'{warehouse_id}'"
                    ),
                )
            record = self.upsert_stock(
                product_id=product.id,
                available_quantity=delta,
                unit=requested_unit or normalize_unit(product.selling_unit),
                warehouse_id=warehouse_id,
                recorded_at=timestamp,
            )
            return self._build_entry(product=product, record=record, as_of=timestamp)

        record_unit = normalize_unit(existing.unit)
        convert_from = requested_unit or record_unit
        if convert_from == record_unit:
            converted = delta
        else:
            try:
                magnitude = self._products.convert_quantity(
                    product_id=product.id,
                    quantity=abs(delta),
                    from_unit=convert_from,
                    to_unit=record_unit,
                ).normalized_quantity
            except ValidationAppError as exc:
                raise ConflictError(
                    code="STOCK_UNIT_CONVERSION_UNSUPPORTED",
                    message=exc.message,
                    details={"product_id": str(product.id), "unit": convert_from},
                ) from exc
            converted = magnitude if delta > 0 else -magnitude

        new_available = Decimal(existing.available_quantity) + converted
        if new_available < 0:
            raise ConflictError(
                code="INVENTORY_INSUFFICIENT_TO_REMOVE",
                message=(
                    f"Cannot remove {-converted} {record_unit}; only "
                    f"{existing.available_quantity} {record_unit} available"
                ),
                details={
                    "available_quantity": str(existing.available_quantity),
                    "requested_delta": str(delta),
                    "unit": record_unit,
                },
            )
        record = self.upsert_stock(
            product_id=product.id,
            available_quantity=new_available,
            unit=record_unit,
            warehouse_id=warehouse_id,
            recorded_at=timestamp,
        )
        return self._build_entry(product=product, record=record, as_of=timestamp)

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

    def reserve_stock(
        self,
        requests: list[StockReservationRequest],
        *,
        warehouse_id: str = "MAIN",
        as_of: datetime | None = None,
    ) -> list[StockReservation]:
        """Reserve stock for order lines deterministically using row-level locking.

        Each requested line is converted into the inventory record's own unit before the
        sellable quantity (`available - reserved`) is checked. Reservations are flushed
        but not committed so the caller can persist them in the same transaction as the
        resulting sales order.
        """
        if not requests:
            return []

        check_time = ensure_utc(as_of or utc_now())
        reservations: list[StockReservation] = []
        pending: list[tuple[InventoryRecordModel, Decimal]] = []

        for request in requests:
            if request.quantity <= 0:
                raise ValidationAppError(
                    code="INVALID_QUANTITY",
                    message="Reservation quantity must be greater than zero",
                )
            record = self._repo.get_record_for_update(
                product_id=request.product_id,
                warehouse_id=warehouse_id,
            )
            if record is None:
                raise ConflictError(
                    code="INVENTORY_RECORD_MISSING",
                    message=(
                        f"No inventory record for product '{request.product_id}' "
                        f"in warehouse '{warehouse_id}'"
                    ),
                )
            rec_time = ensure_utc(record.recorded_at)
            if not is_inventory_fresh(
                recorded_at=rec_time,
                as_of=check_time,
                max_age_minutes=self._max_age_minutes,
            ):
                raise ConflictError(
                    code="INVENTORY_STALE",
                    message=(
                        f"Inventory snapshot for product '{request.product_id}' is stale; "
                        "stock cannot be reserved"
                    ),
                    details={"recorded_at": rec_time.isoformat()},
                )

            needed = self._convert_to_record_unit(request=request, record=record)
            sellable = max(
                Decimal("0"),
                Decimal(record.available_quantity) - Decimal(record.reserved_quantity),
            )
            if sellable < needed:
                raise ConflictError(
                    code="INSUFFICIENT_STOCK",
                    message=(
                        f"Requested {needed} {record.unit}, only {sellable} {record.unit} sellable"
                    ),
                    details={
                        "product_id": str(request.product_id),
                        "requested_quantity": str(needed),
                        "sellable_quantity": str(sellable),
                        "unit": record.unit,
                    },
                )

            pending.append((record, needed))
            reservations.append(
                StockReservation(
                    product_id=request.product_id,
                    quantity=needed,
                    unit=record.unit,
                    warehouse_id=warehouse_id,
                )
            )

        for record, needed in pending:
            record.reserved_quantity = Decimal(record.reserved_quantity) + needed
            self._repo.save(record)

        self._db.flush()
        return reservations

    def release_stock_requests(
        self,
        requests: list[StockReservationRequest],
        *,
        warehouse_id: str = "MAIN",
    ) -> None:
        """Release reserved stock for the given request lines back to the sellable pool.

        Quantities are converted into each inventory record's own unit before the
        reservation is reduced, mirroring :meth:`reserve_stock`.
        """
        for request in requests:
            record = self._repo.get_record_for_update(
                product_id=request.product_id,
                warehouse_id=warehouse_id,
            )
            if record is None:
                continue
            needed = self._convert_to_record_unit(request=request, record=record)
            record.reserved_quantity = max(
                Decimal("0"),
                Decimal(record.reserved_quantity) - needed,
            )
            self._repo.save(record)
        self._db.flush()

    def _convert_to_record_unit(
        self,
        *,
        request: StockReservationRequest,
        record: InventoryRecordModel,
    ) -> Decimal:
        """Convert a requested quantity into the inventory record's own unit."""
        try:
            converted = self._products.convert_quantity(
                product_id=request.product_id,
                quantity=request.quantity,
                from_unit=normalize_unit(request.unit),
                to_unit=record.unit,
            )
        except ValidationAppError as exc:
            raise ConflictError(
                code="STOCK_UNIT_CONVERSION_UNSUPPORTED",
                message=exc.message,
                details={"product_id": str(request.product_id), "unit": request.unit},
            ) from exc
        return converted.normalized_quantity
