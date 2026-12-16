"""Integration tests for the Phase 2 Deterministic Order Engine."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from modules.customers.infrastructure.models import CustomerModel
from modules.inventory.application.services import InventoryService
from modules.pricing.application.services import PricingService
from modules.products.application.services import ProductService
from modules.products.infrastructure.models import ProductAliasModel, ProductModel
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def _seed_catalog_and_customer(db_session: Session) -> dict[str, str]:
    customer = CustomerModel(
        customer_code="CUS001",
        name="Toko Makmur",
        whatsapp_number="+6281234567890",
        status="active",
        default_delivery_address="Jl. Raya Bogor KM 25",
    )
    rice = ProductModel(
        sku="BR001",
        name="Beras Premium 5 kg",
        base_unit="kg",
        selling_unit="karung",
        status="active",
    )
    oil_1l = ProductModel(
        sku="MY001",
        name="Minyak Goreng 1 L",
        base_unit="botol",
        selling_unit="dus",
        status="active",
    )
    oil_2l = ProductModel(
        sku="MY002",
        name="Minyak Goreng 2 L",
        base_unit="botol",
        selling_unit="dus",
        status="active",
    )
    db_session.add_all([customer, rice, oil_1l, oil_2l])
    db_session.flush()

    db_session.add_all(
        [
            ProductAliasModel(
                product_id=rice.id,
                alias="beras 5 kilo",
                normalized_alias="beras 5 kilo",
            ),
            ProductAliasModel(
                product_id=oil_1l.id,
                alias="minyak kuning",
                normalized_alias="minyak kuning",
            ),
            ProductAliasModel(
                product_id=oil_2l.id,
                alias="minyak kuning",
                normalized_alias="minyak kuning",
            ),
        ]
    )
    db_session.commit()

    products = ProductService(db_session)
    # 1 sak = 1 karung for BR001; 1 dus = 12 botol for MY001
    products.register_unit_conversion(
        from_unit="sak",
        to_unit="karung",
        factor=Decimal("1"),
        product_identifier="BR001",
    )
    products.register_unit_conversion(
        from_unit="dus",
        to_unit="botol",
        factor=Decimal("12"),
        product_identifier="MY001",
    )

    pricing = PricingService(db_session)
    gen_pl = pricing.create_price_list(code="GEN", name="General", priority=100)
    vip_pl = pricing.create_price_list(
        code="VIP-CUS001",
        name="VIP Toko Makmur",
        customer_id=customer.id,
        priority=10,
    )
    now = datetime.now(UTC)
    pricing.set_product_price(
        price_list_id=gen_pl.id,
        product_id=rice.id,
        selling_unit="karung",
        unit_price=Decimal("100000.00"),
        effective_from=now - timedelta(days=5),
    )
    pricing.set_product_price(
        price_list_id=vip_pl.id,
        product_id=rice.id,
        selling_unit="karung",
        unit_price=Decimal("90000.00"),
        discount_percent=Decimal("10.00"),
        effective_from=now - timedelta(days=1),
    )
    pricing.set_product_price(
        price_list_id=gen_pl.id,
        product_id=oil_1l.id,
        selling_unit="dus",
        unit_price=Decimal("180000.00"),
        effective_from=now - timedelta(days=5),
    )

    inv = InventoryService(db_session, product_service=products)
    inv.upsert_stock(
        product_id=rice.id,
        available_quantity=Decimal("10"),
        unit="karung",
        recorded_at=now - timedelta(minutes=10),
    )
    inv.upsert_stock(
        product_id=oil_1l.id,
        available_quantity=Decimal("24"),
        unit="botol",
        recorded_at=now - timedelta(minutes=10),
    )
    return {"customer_code": customer.customer_code}


def test_deterministic_order_draft_valid_calculation_and_update_flow(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="staff@orderdesk.test",
        role=Role.STAFF,
    )
    _seed_catalog_and_customer(db_session)

    # 1. Valid order via WhatsApp lookup + alias + unit conversion + VIP discount
    resp = client.post(
        "/api/v1/orders/drafts",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "whatsapp_number": "0812-3456-7890",
            "items": [
                {"product_query": "beras 5 kilo", "quantity": "5", "unit": "sak"},
                {"product_query": "MY001", "quantity": "2", "unit": "dus"},
            ],
        },
    )
    assert resp.status_code == 200
    order = resp.json()["data"]
    assert order["validation_status"] == "valid"
    assert order["workflow_state"] == "quotation_ready"
    assert order["requires_attention"] is False

    draft = order["draft"]
    assert draft["delivery_address"] == "Jl. Raya Bogor KM 25"
    # Line 1: 5 * 90_000 = 450_000 gross, 10% discount = 45_000, net = 405_000
    # Line 2: 2 * 180_000 = 360_000 gross, 0 discount, net = 360_000
    assert Decimal(draft["subtotal_amount"]) == Decimal("810000.00")
    assert Decimal(draft["discount_amount"]) == Decimal("45000.00")
    assert Decimal(draft["total_amount"]) == Decimal("765000.00")

    # 2. Ambiguous item + insufficient stock -> requires_clarification -> patch resolves it
    amb_resp = client.post(
        "/api/v1/orders/drafts",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "customer_identifier": "CUS001",
            "items": [
                {"product_query": "minyak kuning", "quantity": "5", "unit": "dus"},
            ],
        },
    )
    assert amb_resp.status_code == 200
    amb_order = amb_resp.json()["data"]
    assert amb_order["validation_status"] == "requires_clarification"
    assert amb_order["workflow_state"] == "waiting_for_customer"
    assert amb_order["requires_attention"] is True

    # Customer clarifies MY001 and requests 5 dus (60 botol), but only 24 botol available
    patch_insufficient = client.patch(
        f"/api/v1/orders/{amb_order['task_number']}/draft",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "items": [{"product_query": "MY001", "sku": "MY001", "quantity": "5", "unit": "dus"}],
        },
    )
    assert patch_insufficient.status_code == 200
    short_order = patch_insufficient.json()["data"]
    assert short_order["validation_status"] == "partially_available"
    assert short_order["workflow_state"] == "waiting_for_customer"

    # Customer adjusts quantity to 2 dus -> valid and quotation_ready
    patch_valid = client.patch(
        f"/api/v1/orders/{amb_order['id']}/draft",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "items": [{"product_query": "MY001", "sku": "MY001", "quantity": "2", "unit": "dus"}],
        },
    )
    assert patch_valid.status_code == 200
    fixed = patch_valid.json()["data"]
    assert fixed["validation_status"] == "valid"
    assert fixed["workflow_state"] == "quotation_ready"
    assert Decimal(fixed["draft"]["total_amount"]) == Decimal("360000.00")

    # Cancel order -> immutable afterwards
    cancel_resp = client.post(
        f"/api/v1/orders/{fixed['id']}/cancel",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["data"]["workflow_state"] == "cancelled"

    blocked_patch = client.patch(
        f"/api/v1/orders/{fixed['id']}/draft",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={"delivery_address": "New Addr"},
    )
    assert blocked_patch.status_code == 409
    assert blocked_patch.json()["error"]["code"] == "ORDER_IMMUTABLE"
