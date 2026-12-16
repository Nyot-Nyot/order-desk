"""Tests for Phase 10 Task 2: deterministic stock reservation and configurable ERP gateway."""

import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from apps.api.dependencies import get_sales_order_gateway
from modules.customers.infrastructure.models import CustomerModel
from modules.inventory.application.services import InventoryService
from modules.inventory.infrastructure.repositories import InventoryRepository
from modules.orders.application.ports import GatewayOrderPayload, GatewayOrderResult
from modules.orders.infrastructure.gateway import (
    InternalDatabaseSalesOrderGateway,
    WebhookSalesOrderGateway,
)
from modules.pricing.application.services import PricingService
from modules.products.application.services import ProductService
from modules.products.infrastructure.models import ProductModel
from shared.config import Settings
from shared.exceptions.errors import ExternalServiceError
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def _seed_stock_data(db_session: Session, *, available: Decimal = Decimal("50")) -> ProductModel:
    customer = CustomerModel(
        customer_code="CUS001",
        name="Toko Makmur",
        whatsapp_number="+6281234567890",
        status="active",
        default_delivery_address="Jl. Merdeka No. 1",
    )
    rice = ProductModel(
        sku="BR001",
        name="Beras Premium 5 kg",
        base_unit="kg",
        selling_unit="karung",
        status="active",
    )
    db_session.add_all([customer, rice])
    db_session.commit()

    products = ProductService(db_session)
    pricing = PricingService(db_session)
    pl = pricing.create_price_list(code="GEN", name="General")
    pricing.set_product_price(
        price_list_id=pl.id,
        product_id=rice.id,
        selling_unit="karung",
        unit_price=Decimal("1000000.00"),
        effective_from=datetime.now(UTC) - timedelta(days=1),
    )
    InventoryService(db_session, product_service=products).upsert_stock(
        product_id=rice.id,
        available_quantity=available,
        unit="karung",
        recorded_at=datetime.now(UTC),
    )
    return rice


def _confirmed_order(
    client: TestClient,
    db_session: Session,
    token: str,
    *,
    quantity: str = "2",
) -> str:
    """Create a draft, quotation, and confirmation; return the order task id."""
    draft_resp = client.post(
        "/api/v1/orders/drafts",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "customer_identifier": "CUS001",
            "items": [
                {
                    "product_query": "BR001",
                    "sku": "BR001",
                    "quantity": quantity,
                    "unit": "karung",
                }
            ],
        },
    )
    assert draft_resp.status_code == 200
    order_id = draft_resp.json()["data"]["id"]

    quotation = client.post(
        f"/api/v1/orders/{order_id}/quotation",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert quotation.status_code == 200
    quotation_id = quotation.json()["data"]["id"]

    confirmed = client.post(
        f"/api/v1/quotations/{quotation_id}/confirm",
        headers={"Authorization": f"Bearer {token}"},
        json={"decision": "confirmed", "idempotency_key": f"conf-{order_id}"},
    )
    assert confirmed.status_code == 200
    return order_id


def _reserved_quantity(db_session: Session, product: ProductModel) -> Decimal:
    record = InventoryRepository(db_session).get_record(product_id=product.id)
    assert record is not None
    return Decimal(record.reserved_quantity)


def test_sales_order_reserves_stock_and_dedup_does_not_double_reserve(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Creating a sales order reserves stock; a duplicate request must not reserve twice."""
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="staff@orderdesk.test",
        role=Role.STAFF,
    )
    rice = _seed_stock_data(db_session)
    order_id = _confirmed_order(client, db_session, staff_token)

    first = client.post(
        f"/api/v1/orders/{order_id}/sales-order",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert first.status_code == 200
    assert first.json()["data"]["deduplicated"] is False
    assert _reserved_quantity(db_session, rice) == Decimal("2")

    second = client.post(
        f"/api/v1/orders/{order_id}/sales-order",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert second.status_code == 200
    assert second.json()["data"]["deduplicated"] is True
    assert (
        second.json()["data"]["sales_order"]["order_number"]
        == (first.json()["data"]["sales_order"]["order_number"])
    )
    assert _reserved_quantity(db_session, rice) == Decimal("2")


def test_sales_order_rejected_when_stock_became_insufficient(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Stock that no longer covers the confirmed quotation blocks sales order creation."""
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="staff@orderdesk.test",
        role=Role.STAFF,
    )
    rice = _seed_stock_data(db_session)
    order_id = _confirmed_order(client, db_session, staff_token, quantity="2")

    # Stock shrinks after the quotation was confirmed.
    InventoryService(db_session).upsert_stock(
        product_id=rice.id,
        available_quantity=Decimal("1"),
        unit="karung",
        recorded_at=datetime.now(UTC),
    )

    resp = client.post(
        f"/api/v1/orders/{order_id}/sales-order",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "INSUFFICIENT_STOCK"
    assert _reserved_quantity(db_session, rice) == Decimal("0")

    sales_order = client.get(
        f"/api/v1/orders/{order_id}/sales-order",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert sales_order.status_code == 404


def test_uncertain_sales_order_releases_reservation_when_gateway_has_no_record(
    app,
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """A timed-out order holds stock until reconciliation proves the order does not exist."""

    class TimeoutThenMissingGateway:
        def create_sales_order(self, payload: GatewayOrderPayload) -> GatewayOrderResult:
            raise ExternalServiceError(message="ERP API timeout", status_code=504)

        def get_sales_order_status(self, external_id: str) -> GatewayOrderResult:
            return GatewayOrderResult(status="not_found", external_reference=external_id)

    app.dependency_overrides[get_sales_order_gateway] = lambda: TimeoutThenMissingGateway()

    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="staff@orderdesk.test",
        role=Role.STAFF,
    )
    rice = _seed_stock_data(db_session)
    order_id = _confirmed_order(client, db_session, staff_token)

    timeout_resp = client.post(
        f"/api/v1/orders/{order_id}/sales-order",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert timeout_resp.status_code == 504
    assert timeout_resp.json()["error"]["code"] == "SALES_ORDER_UNCERTAIN"
    assert _reserved_quantity(db_session, rice) == Decimal("2")

    reconcile = client.post(
        f"/api/v1/orders/{order_id}/sales-order/reconcile",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert reconcile.status_code == 200
    assert reconcile.json()["data"]["status"] == "uncertain"
    assert _reserved_quantity(db_session, rice) == Decimal("0")


def test_gateway_factory_defaults_to_internal_and_switches_to_webhook() -> None:
    """The webhook ERP adapter is only used when explicitly configured."""
    internal = get_sales_order_gateway(
        settings=Settings(sales_order_gateway_mode="internal", sales_order_webhook_url="")
    )
    assert isinstance(internal, InternalDatabaseSalesOrderGateway)

    webhook = get_sales_order_gateway(
        settings=Settings(
            sales_order_gateway_mode="webhook",
            sales_order_webhook_url="https://erp.example.test/orders",
            sales_order_webhook_secret="s3cr3t",
        )
    )
    assert isinstance(webhook, WebhookSalesOrderGateway)


def test_webhook_gateway_posts_signed_payload_and_normalizes_response() -> None:
    """The webhook adapter sends the order payload with an HMAC signature."""
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["body"] = request.content
        captured["headers"] = dict(request.headers)
        return httpx.Response(
            200,
            json={"status": "created", "external_reference": "ERP-9001"},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    gateway = WebhookSalesOrderGateway(
        url="https://erp.example.test/orders",
        secret="s3cr3t",
        client=client,
    )
    result = gateway.create_sales_order(
        GatewayOrderPayload(
            order_number="ORD-1234",
            idempotency_key="so-key-1",
            customer_id="cust-1",
            currency="IDR",
            total_amount=Decimal("2500000.00"),
            items=[{"sku": "BR001", "quantity": "2", "unit": "karung"}],
        )
    )

    assert result.status == "created"
    assert result.external_reference == "ERP-9001"
    assert captured["method"] == "POST"
    body = json.loads(bytes(captured["body"]).decode("utf-8"))
    assert body["order_number"] == "ORD-1234"
    assert body["idempotency_key"] == "so-key-1"
    assert body["total_amount"] == "2500000.00"

    headers = captured["headers"]
    assert isinstance(headers, dict)
    expected = hmac.new(b"s3cr3t", bytes(captured["body"]), hashlib.sha256).hexdigest()
    assert headers["x-orderdesk-signature"] == f"sha256={expected}"
    assert headers["x-orderdesk-idempotency-key"] == "so-key-1"


def test_webhook_gateway_maps_timeout_and_rejection() -> None:
    """Timeouts and HTTP errors surface as retryable/uncertain gateway failures."""

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    timeout_client = httpx.Client(transport=httpx.MockTransport(timeout_handler))
    timeout_gateway = WebhookSalesOrderGateway(
        url="https://erp.example.test/orders",
        client=timeout_client,
    )
    with pytest.raises(TimeoutError):
        timeout_gateway.create_sales_order(
            GatewayOrderPayload(
                order_number="ORD-1",
                idempotency_key="k",
                customer_id="c",
                currency="IDR",
                total_amount=Decimal("1"),
                items=[],
            )
        )

    def reject_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="erp down")

    reject_client = httpx.Client(transport=httpx.MockTransport(reject_handler))
    reject_gateway = WebhookSalesOrderGateway(
        url="https://erp.example.test/orders",
        client=reject_client,
    )
    with pytest.raises(ExternalServiceError) as excinfo:
        reject_gateway.create_sales_order(
            GatewayOrderPayload(
                order_number="ORD-2",
                idempotency_key="k2",
                customer_id="c",
                currency="IDR",
                total_amount=Decimal("1"),
                items=[],
            )
        )
    assert excinfo.value.code == "SALES_ORDER_GATEWAY_REJECTED"


def test_webhook_gateway_requires_configured_url() -> None:
    """An empty webhook URL fails fast with a configuration error."""
    with pytest.raises(ExternalServiceError) as excinfo:
        WebhookSalesOrderGateway(url="")
    assert excinfo.value.code == "SALES_ORDER_GATEWAY_NOT_CONFIGURED"
