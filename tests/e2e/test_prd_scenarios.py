"""End-to-end verification of PRD Section 12 MVP Acceptance Scenarios A through G."""

import hashlib
import hmac
import json
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from apps.api.dependencies import get_sales_order_gateway
from modules.integrations.whatsapp.adapter import MockWhatsAppGateway
from modules.orders.application.ports import (
    GatewayOrderPayload,
    GatewayOrderResult,
    SalesOrderGateway,
)
from modules.orders.infrastructure.models import SalesOrderModel
from scripts.seed_demo import seed_demo_data
from shared.config import get_settings
from shared.exceptions.errors import ExternalServiceError
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def _send_wa(
    client: TestClient,
    *,
    sender_digits: str,
    msg_id: str,
    text: str,
    secret: str,
) -> dict[str, object]:
    payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "waba-e2e",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messages": [
                                {
                                    "id": msg_id,
                                    "from": sender_digits,
                                    "timestamp": "1733640000",
                                    "type": "text",
                                    "text": {"body": text},
                                }
                            ]
                        },
                    }
                ],
            }
        ],
    }
    raw = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if secret:
        sig = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
        headers["X-Hub-Signature-256"] = f"sha256={sig}"
    resp = client.post("/api/v1/webhooks/whatsapp", content=raw, headers=headers)
    assert resp.status_code == 200
    data: dict[str, object] = resp.json()["data"]
    return data


def test_scenario_a_normal_order_end_to_end(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
    mock_whatsapp: MockWhatsAppGateway,
) -> None:
    """Scenario A: Multi-item WhatsApp order -> quotation -> confirmation -> sales order."""
    seed_demo_data(db_session)
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="e2e-a@orderdesk.test",
        role=Role.OWNER,
    )
    headers = {"Authorization": f"Bearer {owner_token}"}
    secret = get_settings().whatsapp_app_secret

    r1 = _send_wa(
        client,
        sender_digits="6281234567890",
        msg_id=f"wamid-a1-{uuid4().hex[:8]}",
        text="Bang, kirim beras premium 5 karung dan minyak 1 liter 2 dus.",
        secret=secret,
    )
    assert r1["processed_messages"] == 1
    task_id = str(r1["order_task_ids"][0])  # type: ignore[index]

    order_mid = client.get(f"/api/v1/orders/{task_id}", headers=headers).json()["data"]
    assert order_mid["workflow_state"] == "waiting_for_customer"
    assert order_mid["validation_status"] == "valid"
    assert len(order_mid["draft"]["items"]) == 2

    qts = client.get(f"/api/v1/orders/{task_id}/quotations", headers=headers).json()["data"]
    assert len(qts) == 1
    assert qts[0]["status"] == "sent"

    _send_wa(
        client,
        sender_digits="6281234567890",
        msg_id=f"wamid-a2-{uuid4().hex[:8]}",
        text="Setuju, silakan proses",
        secret=secret,
    )

    order_done = client.get(f"/api/v1/orders/{task_id}", headers=headers).json()["data"]
    assert order_done["workflow_state"] == "completed"

    so = client.get(f"/api/v1/orders/{task_id}/sales-order", headers=headers).json()["data"]
    assert so["order_number"].startswith("ORD-")
    assert len(so["items"]) == 2
    assert any(so["order_number"] in str(m["text"]) for m in mock_whatsapp.store.sent_messages)


def test_scenario_b_ambiguous_product_clarification_and_resumption(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
    mock_whatsapp: MockWhatsAppGateway,
) -> None:
    """Scenario B: Ambiguous product triggers clarification, resumes on reply, issues quotation."""
    seed_demo_data(db_session)
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="e2e-b@orderdesk.test",
        role=Role.STAFF,
    )
    headers = {"Authorization": f"Bearer {staff_token}"}
    secret = get_settings().whatsapp_app_secret

    r1 = _send_wa(
        client,
        sender_digits="6281234567892",
        msg_id=f"wamid-b1-{uuid4().hex[:8]}",
        text="Bang, pesan minyak kuning 2 dus.",
        secret=secret,
    )
    task_id = str(r1["order_task_ids"][0])  # type: ignore[index]
    order1 = client.get(f"/api/v1/orders/{task_id}", headers=headers).json()["data"]
    assert order1["workflow_state"] == "waiting_for_customer"
    assert order1["validation_status"] == "requires_clarification"
    assert len(mock_whatsapp.store.sent_messages) >= 1

    _send_wa(
        client,
        sender_digits="6281234567892",
        msg_id=f"wamid-b2-{uuid4().hex[:8]}",
        text="Minyak Goreng 1 L 2 dus",
        secret=secret,
    )
    order2 = client.get(f"/api/v1/orders/{task_id}", headers=headers).json()["data"]
    assert order2["validation_status"] == "valid"
    qts = client.get(f"/api/v1/orders/{task_id}/quotations", headers=headers).json()["data"]
    assert len(qts) == 1
    assert qts[0]["status"] == "sent"


def test_scenario_c_insufficient_stock_offers_available_and_updates(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
    mock_whatsapp: MockWhatsAppGateway,
) -> None:
    """Scenario C: Insufficient stock flags partially_available (6 sak) and revalidates."""
    seed_demo_data(db_session)
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="e2e-c@orderdesk.test",
        role=Role.STAFF,
    )
    headers = {"Authorization": f"Bearer {staff_token}"}
    secret = get_settings().whatsapp_app_secret

    r1 = _send_wa(
        client,
        sender_digits="6281234567893",
        msg_id=f"wamid-c1-{uuid4().hex[:8]}",
        text="Pesan gula pasir 10 sak.",
        secret=secret,
    )
    task_id = str(r1["order_task_ids"][0])  # type: ignore[index]
    order1 = client.get(f"/api/v1/orders/{task_id}", headers=headers).json()["data"]
    assert order1["workflow_state"] == "waiting_for_customer"
    assert order1["validation_status"] == "partially_available"
    assert any("6" in str(m["text"]) for m in mock_whatsapp.store.sent_messages)

    _send_wa(
        client,
        sender_digits="6281234567893",
        msg_id=f"wamid-c2-{uuid4().hex[:8]}",
        text="Oke pesan gula pasir 6 sak",
        secret=secret,
    )
    order2 = client.get(f"/api/v1/orders/{task_id}", headers=headers).json()["data"]
    assert order2["validation_status"] == "valid"
    qts = client.get(f"/api/v1/orders/{task_id}/quotations", headers=headers).json()["data"]
    assert len(qts) == 1
    assert Decimal(qts[0]["items_snapshot"][0]["quantity"]) == Decimal("6")


def test_scenario_d_customer_changes_order_supersedes_old_quotation(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Scenario D: Changing order after quotation creates V2 and blocks confirming superseded V1."""
    seed_demo_data(db_session)
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="e2e-d@orderdesk.test",
        role=Role.OWNER,
    )
    headers = {"Authorization": f"Bearer {owner_token}"}
    secret = get_settings().whatsapp_app_secret

    r1 = _send_wa(
        client,
        sender_digits="6281234567890",
        msg_id=f"wamid-d1-{uuid4().hex[:8]}",
        text="Pesan beras premium 5 karung.",
        secret=secret,
    )
    task_id = str(r1["order_task_ids"][0])  # type: ignore[index]

    _send_wa(
        client,
        sender_digits="6281234567890",
        msg_id=f"wamid-d2-{uuid4().hex[:8]}",
        text="Ubah jadi 8 karung.",
        secret=secret,
    )
    qts = client.get(f"/api/v1/orders/{task_id}/quotations", headers=headers).json()["data"]
    assert len(qts) == 2
    qt_v2, qt_v1 = qts[0], qts[1]
    assert qt_v2["version"] == 2
    assert qt_v2["status"] == "sent"
    assert qt_v1["version"] == 1
    assert qt_v1["status"] == "superseded"
    assert Decimal(qt_v2["items_snapshot"][0]["quantity"]) == Decimal("8")

    old_confirm = client.post(
        f"/api/v1/quotations/{qt_v1['id']}/confirm",
        headers=headers,
        json={"decision": "confirmed", "idempotency_key": f"stale-v1-{uuid4().hex}"},
    )
    assert old_confirm.status_code == 409

    _send_wa(
        client,
        sender_digits="6281234567890",
        msg_id=f"wamid-d3-{uuid4().hex[:8]}",
        text="Setuju lanjut",
        secret=secret,
    )
    so = client.get(f"/api/v1/orders/{task_id}/sales-order", headers=headers).json()["data"]
    assert Decimal(so["items"][0]["quantity"]) == Decimal("8")


def test_scenario_e_duplicate_message_does_not_duplicate_order(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Scenario E: Duplicate webhook external_message_id is ignored with zero duplicate orders."""
    seed_demo_data(db_session)
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="e2e-e@orderdesk.test",
        role=Role.STAFF,
    )
    headers = {"Authorization": f"Bearer {staff_token}"}
    secret = get_settings().whatsapp_app_secret
    ext_id = f"wamid-dup-{uuid4().hex[:8]}"

    first = _send_wa(
        client,
        sender_digits="6281234567894",
        msg_id=ext_id,
        text="Pesan beras premium 2 karung",
        secret=secret,
    )
    second = _send_wa(
        client,
        sender_digits="6281234567894",
        msg_id=ext_id,
        text="Pesan beras premium 2 karung",
        secret=secret,
    )
    assert first["processed_messages"] == 1
    assert second["processed_messages"] == 0
    assert second["deduplicated_messages"] == 1

    orders = client.get("/api/v1/orders?search=Harmoni", headers=headers).json()["data"]["items"]
    assert len(orders) == 1


class _TimeoutThenFoundGateway(SalesOrderGateway):
    """Simulates a gateway timeout on create followed by confirmed lookup on reconciliation."""

    def __init__(self) -> None:
        self.calls = 0

    def create_sales_order(self, payload: GatewayOrderPayload) -> GatewayOrderResult:
        self.calls += 1
        raise ExternalServiceError(
            code="GATEWAY_TIMEOUT",
            message="Simulated ERP/gateway timeout",
            status_code=504,
        )

    def get_sales_order_status(self, external_id: str) -> GatewayOrderResult:
        return GatewayOrderResult(
            status="created",
            external_reference=f"EXT-{external_id}",
        )


def test_scenario_f_sales_order_timeout_reconciles_without_duplicates(
    app: FastAPI,
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Scenario F: Gateway timeout marks sales order uncertain and reconciles idempotently."""
    seed_demo_data(db_session)
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="e2e-f@orderdesk.test",
        role=Role.OWNER,
    )
    headers = {"Authorization": f"Bearer {owner_token}"}
    gateway = _TimeoutThenFoundGateway()
    app.dependency_overrides[get_sales_order_gateway] = lambda: gateway

    draft = client.post(
        "/api/v1/orders/drafts",
        headers=headers,
        json={
            "customer_identifier": "CUS001",
            "items": [{"product_query": "BR001", "sku": "BR001", "quantity": 2, "unit": "karung"}],
        },
    ).json()["data"]
    task_id = draft["id"]
    qt = client.post(f"/api/v1/orders/{task_id}/quotation", headers=headers).json()["data"]
    client.post(
        f"/api/v1/quotations/{qt['id']}/confirm",
        headers=headers,
        json={"decision": "confirmed", "idempotency_key": f"f-conf-{uuid4().hex}"},
    )

    so_create = client.post(f"/api/v1/orders/{task_id}/sales-order", headers=headers)
    assert so_create.status_code == 504
    assert so_create.json()["error"]["code"] == "SALES_ORDER_UNCERTAIN"

    reconcile = client.post(f"/api/v1/orders/{task_id}/sales-order/reconcile", headers=headers)
    assert reconcile.status_code == 200
    assert reconcile.json()["data"]["status"] == "created"
    assert gateway.calls == 1
    assert db_session.query(SalesOrderModel).filter_by(order_task_id=UUID(task_id)).count() == 1


def test_scenario_g_unrecognized_customer_requires_human_review(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Scenario G: Unregistered phone number enters human_required and blocks sales order."""
    seed_demo_data(db_session)
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="e2e-g@orderdesk.test",
        role=Role.OWNER,
    )
    headers = {"Authorization": f"Bearer {owner_token}"}
    secret = get_settings().whatsapp_app_secret

    r1 = _send_wa(
        client,
        sender_digits="6287776665554",
        msg_id=f"wamid-g1-{uuid4().hex[:8]}",
        text="Halo mau pesan beras premium 2 karung",
        secret=secret,
    )
    task_id = str(r1["order_task_ids"][0])  # type: ignore[index]
    order = client.get(f"/api/v1/orders/{task_id}", headers=headers).json()["data"]
    assert order["customer_id"] is None
    assert order["workflow_state"] == "human_required"
    assert order["requires_attention"] is True

    qt_resp = client.post(f"/api/v1/orders/{task_id}/quotation", headers=headers)
    assert qt_resp.status_code == 422
    so_resp = client.post(f"/api/v1/orders/{task_id}/sales-order", headers=headers)
    assert so_resp.status_code == 422
