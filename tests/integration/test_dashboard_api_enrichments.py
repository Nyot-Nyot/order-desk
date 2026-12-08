"""Integration tests for Phase 7 CORS, local demo auth, and dashboard API enrichments."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from apps.api.main import create_app
from modules.auth.infrastructure.local_demo_auth import LocalDemoAuthGateway
from modules.customers.infrastructure.models import CustomerModel
from modules.inventory.application.services import InventoryService
from modules.pricing.application.services import PricingService
from modules.products.application.services import ProductService
from modules.products.infrastructure.models import ProductModel
from modules.users.infrastructure.models import UserModel
from shared.config import Settings
from shared.exceptions.errors import ExternalServiceError
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def test_cors_headers_enabled_for_dashboard_origin() -> None:
    app = create_app(Settings(cors_origins="http://localhost:3000"))
    client = TestClient(app)
    resp = client.options(
        "/api/v1/orders",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_local_demo_auth_gateway_works_in_dev_and_blocks_production(
    db_session: Session,
) -> None:
    user = UserModel(
        id=uuid4(),
        email="owner@demo.test",
        full_name="Demo Owner",
        role_id=Role.OWNER.value,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()

    gw = LocalDemoAuthGateway(
        Settings(app_env="development", auth_mode="local_demo", local_demo_password="pass"),
        db_session,
    )
    session = gw.sign_in_with_password("owner@demo.test", "pass")
    verified = gw.verify_access_token(session.access_token)
    assert verified.user_id == user.id
    gw.sign_out(session.access_token)

    with pytest.raises(ExternalServiceError):
        LocalDemoAuthGateway(Settings(app_env="production", auth_mode="local_demo"), db_session)


def test_order_quotations_list_and_enriched_order_fields(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="owner@orderdesk.test",
        role=Role.OWNER,
    )
    headers = {"Authorization": f"Bearer {owner_token}"}

    customer = CustomerModel(
        customer_code="CUS900",
        name="Toko Sejahtera",
        whatsapp_number="+6281999000111",
        status="active",
        default_delivery_address="Jl. Sudirman 10",
    )
    product = ProductModel(
        sku="BR900",
        name="Beras Sejahtera 5 kg",
        base_unit="karung",
        selling_unit="karung",
        status="active",
    )
    db_session.add_all([customer, product])
    db_session.flush()
    pl = PricingService(db_session).create_price_list(code="GEN9", name="General 9")
    now = datetime.now(UTC)
    PricingService(db_session).set_product_price(
        price_list_id=pl.id,
        product_id=product.id,
        selling_unit="karung",
        unit_price=Decimal("120000.00"),
        effective_from=now - timedelta(days=1),
    )
    InventoryService(db_session, product_service=ProductService(db_session)).upsert_stock(
        product_id=product.id,
        available_quantity=Decimal("20"),
        unit="karung",
        recorded_at=now,
    )

    draft_resp = client.post(
        "/api/v1/orders/drafts",
        headers=headers,
        json={
            "customer_identifier": "CUS900",
            "items": [{"product_query": "BR900", "quantity": 2, "unit": "karung"}],
        },
    )
    assert draft_resp.status_code == 200
    task_id = draft_resp.json()["data"]["id"]

    order_detail = client.get(f"/api/v1/orders/{task_id}", headers=headers).json()["data"]
    assert order_detail["customer_name"] == "Toko Sejahtera"
    assert order_detail["customer_code"] == "CUS900"
    assert order_detail["draft"]["items"][0]["product_sku"] == "BR900"
    assert order_detail["draft"]["items"][0]["product_name"] == "Beras Sejahtera 5 kg"

    qt_gen = client.post(f"/api/v1/orders/{task_id}/quotation", headers=headers)
    assert qt_gen.status_code == 200

    qt_list = client.get(f"/api/v1/orders/{task_id}/quotations", headers=headers)
    assert qt_list.status_code == 200
    assert len(qt_list.json()["data"]) == 1
    assert qt_list.json()["data"][0]["version"] == 1
