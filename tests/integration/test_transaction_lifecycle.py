"""Integration tests for Phase 5: Quotations, Approvals, Sales Orders, Idempotency, Reconcile."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from apps.api.dependencies import get_sales_order_gateway
from modules.customers.infrastructure.models import CustomerModel
from modules.inventory.application.services import InventoryService
from modules.orders.application.ports import GatewayOrderPayload, GatewayOrderResult
from modules.pricing.application.services import PricingService
from modules.products.application.services import ProductService
from modules.products.infrastructure.models import ProductModel
from shared.exceptions.errors import ExternalServiceError
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def _seed_tx_data(db_session: Session) -> None:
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
    now = datetime.now(UTC)
    pricing.set_product_price(
        price_list_id=pl.id,
        product_id=rice.id,
        selling_unit="karung",
        unit_price=Decimal("2000000.00"),
        effective_from=now - timedelta(days=1),
    )

    inv = InventoryService(db_session, product_service=products)
    inv.upsert_stock(
        product_id=rice.id,
        available_quantity=Decimal("50"),
        unit="karung",
        recorded_at=now,
    )


def test_quotation_versioning_confirmation_approval_and_idempotent_sales_order(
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
    _, manager_token = seed_user(
        db_session,
        fake_auth,
        email="manager@orderdesk.test",
        role=Role.MANAGER,
    )
    _seed_tx_data(db_session)

    # 1. Create valid order draft for 2 karung (4,000,000 -> under 5,000,000 limit)
    draft_resp = client.post(
        "/api/v1/orders/drafts",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "customer_identifier": "CUS001",
            "items": [
                {"product_query": "BR001", "sku": "BR001", "quantity": "2", "unit": "karung"}
            ],
        },
    )
    assert draft_resp.status_code == 200
    order_id = draft_resp.json()["data"]["id"]

    # Generate v1 quotation
    q1 = client.post(
        f"/api/v1/orders/{order_id}/quotation",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert q1.status_code == 200
    q1_id = q1.json()["data"]["id"]
    assert q1.json()["data"]["version"] == 1

    # Customer requests revision -> update draft to 3 karung (6,000,000 -> exceeds limit) -> v2
    patch = client.patch(
        f"/api/v1/orders/{order_id}/draft",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "items": [
                {"product_query": "BR001", "sku": "BR001", "quantity": "3", "unit": "karung"}
            ],
        },
    )
    assert patch.status_code == 200

    q2 = client.post(
        f"/api/v1/orders/{order_id}/quotation",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert q2.status_code == 200
    q2_id = q2.json()["data"]["id"]
    assert q2.json()["data"]["version"] == 2

    # v1 is now superseded and cannot be confirmed
    old_confirm = client.post(
        f"/api/v1/quotations/{q1_id}/confirm",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={"decision": "confirmed", "idempotency_key": "conf-v1"},
    )
    assert old_confirm.status_code == 409
    assert old_confirm.json()["error"]["code"] == "QUOTATION_INACTIVE"

    # Send v2
    sent = client.post(
        f"/api/v1/quotations/{q2_id}/send",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert sent.status_code == 200
    assert sent.json()["data"]["status"] == "sent"

    # Ambiguous answer does NOT confirm quotation
    amb_conf = client.post(
        f"/api/v1/quotations/{q2_id}/confirm",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={"decision": "ambiguous", "idempotency_key": "conf-amb-1", "raw_response": "nanti"},
    )
    assert amb_conf.status_code == 200
    assert amb_conf.json()["data"]["quotation"]["status"] == "sent"

    blocked_so = client.post(
        f"/api/v1/orders/{order_id}/sales-order",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert blocked_so.status_code == 409
    assert blocked_so.json()["error"]["code"] == "CUSTOMER_CONFIRMATION_REQUIRED"

    # Customer explicitly confirms v2
    conf = client.post(
        f"/api/v1/quotations/{q2_id}/confirm",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={"decision": "confirmed", "idempotency_key": "conf-v2-1", "raw_response": "Setuju"},
    )
    assert conf.status_code == 200
    assert conf.json()["data"]["quotation"]["status"] == "confirmed"

    # Total is 6,000,000 > 5,000,000 -> requires human approval
    apr_needed = client.post(
        f"/api/v1/orders/{order_id}/sales-order",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert apr_needed.status_code == 409
    assert apr_needed.json()["error"]["code"] == "APPROVAL_REQUIRED"

    # Approval queue has pending request; Staff cannot approve (403)
    queue = client.get(
        "/api/v1/approvals",
        params={"order_task_id": order_id, "status": "pending"},
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert queue.status_code == 200
    approval_id = queue.json()["data"]["items"][0]["id"]

    staff_apr = client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={"note": "trying to self-approve"},
    )
    assert staff_apr.status_code == 403

    # Manager approves
    mgr_apr = client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"note": "Approved VIP limit"},
    )
    assert mgr_apr.status_code == 200
    assert mgr_apr.json()["data"]["status"] == "approved"

    # Create sales order & verify idempotency
    so1 = client.post(
        f"/api/v1/orders/{order_id}/sales-order",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert so1.status_code == 200
    assert so1.json()["data"]["deduplicated"] is False
    so_number = so1.json()["data"]["sales_order"]["order_number"]
    assert Decimal(so1.json()["data"]["sales_order"]["total_amount"]) == Decimal("6000000.00")

    so2 = client.post(
        f"/api/v1/orders/{order_id}/sales-order",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert so2.status_code == 200
    assert so2.json()["data"]["deduplicated"] is True
    assert so2.json()["data"]["sales_order"]["order_number"] == so_number


def test_sales_order_timeout_creates_uncertain_and_reconciles(
    app: FastAPI,
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    class TimeoutThenSuccessGateway:
        def __init__(self) -> None:
            self.created_refs: set[str] = set()

        def create_sales_order(self, payload: GatewayOrderPayload) -> GatewayOrderResult:
            self.created_refs.add(payload.order_number)
            raise ExternalServiceError(message="ERP API timeout", status_code=504)

        def get_sales_order_status(self, external_id: str) -> GatewayOrderResult:
            if external_id in self.created_refs:
                return GatewayOrderResult(status="created", external_reference=f"ERP-{external_id}")
            return GatewayOrderResult(status="not_found")

    gw = TimeoutThenSuccessGateway()
    app.dependency_overrides[get_sales_order_gateway] = lambda: gw

    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="staff@orderdesk.test",
        role=Role.STAFF,
    )
    _seed_tx_data(db_session)

    draft_resp = client.post(
        "/api/v1/orders/drafts",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "customer_identifier": "CUS001",
            "items": [
                {"product_query": "BR001", "sku": "BR001", "quantity": "1", "unit": "karung"}
            ],
        },
    )
    order_id = draft_resp.json()["data"]["id"]
    qt_id = client.post(
        f"/api/v1/orders/{order_id}/quotation",
        headers={"Authorization": f"Bearer {staff_token}"},
    ).json()["data"]["id"]
    client.post(
        f"/api/v1/quotations/{qt_id}/confirm",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={"decision": "confirmed", "idempotency_key": "conf-timeout-1"},
    )

    # First attempt times out -> persisted as uncertain
    timeout_resp = client.post(
        f"/api/v1/orders/{order_id}/sales-order",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert timeout_resp.status_code == 504
    assert timeout_resp.json()["error"]["code"] == "SALES_ORDER_UNCERTAIN"

    # Reconcile checks gateway and completes without creating duplicate
    rec_resp = client.post(
        f"/api/v1/orders/{order_id}/sales-order/reconcile",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert rec_resp.status_code == 200
    assert rec_resp.json()["data"]["status"] == "created"
    assert rec_resp.json()["data"]["external_reference"].startswith("ERP-ORD-")
