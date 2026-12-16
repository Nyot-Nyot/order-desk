"""Unit tests for inventory freshness, reserved stock, and availability validation."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from modules.inventory.application.services import InventoryService
from modules.inventory.domain.rules import InventoryCheckStatus
from modules.products.application.services import ProductService
from modules.products.infrastructure.models import ProductModel


def test_inventory_checks_reserved_freshness_and_unit_conversion(db_session: Session) -> None:
    product = ProductModel(
        sku="MY001",
        name="Minyak Goreng 1 L",
        base_unit="botol",
        selling_unit="dus",
        status="active",
    )
    db_session.add(product)
    db_session.commit()

    products = ProductService(db_session)
    products.register_unit_conversion(
        from_unit="dus",
        to_unit="botol",
        factor=Decimal("12"),
        product_identifier="MY001",
    )

    now = datetime.now(UTC)
    inv = InventoryService(db_session, product_service=products, max_age_minutes=60)

    # Missing inventory -> source_unavailable
    missing = inv.check_availability(
        product_id=product.id,
        requested_quantity=Decimal("1"),
        requested_unit="dus",
        as_of=now,
    )
    assert missing.status == InventoryCheckStatus.SOURCE_UNAVAILABLE

    # 30 botol available, 10 reserved => 20 sellable. Ordering 1 dus (12 botol) succeeds.
    inv.upsert_stock(
        product_id=product.id,
        available_quantity=Decimal("30"),
        reserved_quantity=Decimal("10"),
        unit="botol",
        recorded_at=now - timedelta(minutes=15),
    )
    ok_res = inv.check_availability(
        product_id=product.id,
        requested_quantity=Decimal("1"),
        requested_unit="dus",
        as_of=now,
    )
    assert ok_res.status == InventoryCheckStatus.AVAILABLE
    assert ok_res.sellable_quantity == Decimal("20")

    # Ordering 2 dus (24 botol) => insufficient
    short_res = inv.check_availability(
        product_id=product.id,
        requested_quantity=Decimal("2"),
        requested_unit="dus",
        as_of=now,
    )
    assert short_res.status == InventoryCheckStatus.INSUFFICIENT
    assert short_res.sellable_quantity == Decimal("20")

    # Stale timestamp (> 60 min) => source_unavailable
    stale_res = inv.check_availability(
        product_id=product.id,
        requested_quantity=Decimal("1"),
        requested_unit="dus",
        as_of=now + timedelta(minutes=90),
    )
    assert stale_res.status == InventoryCheckStatus.SOURCE_UNAVAILABLE
