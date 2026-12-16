"""Unit tests for deterministic pricing lookup and calculation."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from modules.customers.infrastructure.models import CustomerModel
from modules.pricing.application.services import PricingService
from modules.pricing.domain.rules import PriceStatus, calculate_line_amounts
from modules.products.infrastructure.models import ProductModel


def test_pricing_prioritizes_customer_price_and_ignores_expired_or_inactive(
    db_session: Session,
) -> None:
    customer = CustomerModel(
        customer_code="CUS001",
        name="Toko Makmur",
        whatsapp_number="+6281234567890",
        status="active",
    )
    product = ProductModel(
        sku="BR001",
        name="Beras Premium 5 kg",
        base_unit="kg",
        selling_unit="karung",
        status="active",
    )
    db_session.add_all([customer, product])
    db_session.commit()

    pricing = PricingService(db_session)
    general_pl = pricing.create_price_list(code="GEN", name="General Price List", priority=100)
    vip_pl = pricing.create_price_list(
        code="VIP-CUS001",
        name="Toko Makmur VIP",
        customer_id=customer.id,
        priority=10,
    )

    now = datetime.now(UTC)
    # General active price: 100_000
    pricing.set_product_price(
        price_list_id=general_pl.id,
        product_id=product.id,
        selling_unit="karung",
        unit_price=Decimal("100000.00"),
        effective_from=now - timedelta(days=10),
    )
    # Expired customer price should be skipped
    pricing.set_product_price(
        price_list_id=vip_pl.id,
        product_id=product.id,
        selling_unit="karung",
        unit_price=Decimal("80000.00"),
        effective_from=now - timedelta(days=30),
        effective_to=now - timedelta(days=1),
    )
    # Inactive customer price should be skipped
    pricing.set_product_price(
        price_list_id=vip_pl.id,
        product_id=product.id,
        selling_unit="karung",
        unit_price=Decimal("75000.00"),
        effective_from=now - timedelta(days=5),
        status=PriceStatus.INACTIVE,
    )

    # Falls back to active general price when VIP has no valid active entry
    res_general = pricing.lookup_price(
        product_id=product.id,
        selling_unit="karung",
        customer_id=customer.id,
        as_of=now,
    )
    assert res_general.found is True
    assert res_general.price_list_code == "GEN"
    assert res_general.unit_price == Decimal("100000.00")

    # Add valid active customer price -> prioritized over general
    pricing.set_product_price(
        price_list_id=vip_pl.id,
        product_id=product.id,
        selling_unit="karung",
        unit_price=Decimal("90000.00"),
        discount_percent=Decimal("10.00"),
        effective_from=now - timedelta(days=1),
    )
    res_vip = pricing.lookup_price(
        product_id=product.id,
        selling_unit="karung",
        customer_id=customer.id,
        as_of=now,
    )
    assert res_vip.found is True
    assert res_vip.price_list_code == "VIP-CUS001"
    assert res_vip.unit_price == Decimal("90000.00")

    gross, discount, net = calculate_line_amounts(
        quantity=Decimal("5"),
        unit_price=res_vip.unit_price or Decimal("0"),
        discount_percent=res_vip.discount_percent,
    )
    assert gross == Decimal("450000.00")
    assert discount == Decimal("45000.00")
    assert net == Decimal("405000.00")


def test_missing_price_returns_not_found(db_session: Session) -> None:
    product = ProductModel(
        sku="GL001",
        name="Gula Pasir",
        base_unit="kg",
        selling_unit="sak",
        status="active",
    )
    db_session.add(product)
    db_session.commit()

    res = PricingService(db_session).lookup_price(product_id=product.id, selling_unit="sak")
    assert res.found is False
    assert res.unit_price is None
