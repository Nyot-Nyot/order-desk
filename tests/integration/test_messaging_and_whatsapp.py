"""Integration tests for WhatsApp webhooks, conversations, and dashboard endpoints."""

import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from apps.api.dependencies import get_whatsapp_gateway
from modules.customers.infrastructure.models import CustomerModel
from modules.integrations.whatsapp.adapter import MockWhatsAppGateway
from modules.inventory.infrastructure.models import InventoryRecordModel
from modules.pricing.infrastructure.models import PriceListModel, ProductPriceModel
from modules.products.infrastructure.models import ProductModel
from shared.config import get_settings
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def _wa_payload(
    *,
    sender: str,
    message_id: str,
    text: str,
    msg_type: str = "text",
) -> dict[str, object]:
    msg: dict[str, object] = {
        "from": sender,
        "id": message_id,
        "timestamp": "1733640000",
        "type": msg_type,
    }
    if msg_type == "text":
        msg["text"] = {"body": text}
    else:
        msg["image"] = {"id": "media-1", "mime_type": "image/jpeg"}
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "waba-1",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "contacts": [{"wa_id": sender, "profile": {"name": "Budi"}}],
                            "messages": [msg],
                        },
                    }
                ],
            }
        ],
    }


def _wa_status_payload(*, message_id: str, status: str) -> dict[str, object]:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "waba-1",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "statuses": [
                                {
                                    "id": message_id,
                                    "status": status,
                                    "timestamp": "1733640100",
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


def _seed_catalog_and_customer(db_session: Session) -> tuple[CustomerModel, ProductModel]:
    now = datetime.now(UTC)
    customer = CustomerModel(
        customer_code="CUST-WA-001",
        name="Toko Berkah",
        whatsapp_number="+6281234567890",
        status="active",
        default_delivery_address="Jl. Sudirman No. 10, Jakarta",
    )
    db_session.add(customer)
    db_session.flush()

    product = ProductModel(
        sku="SKU-RICE-01",
        name="Beras Premium 25kg",
        base_unit="karung",
        selling_unit="karung",
        status="active",
    )
    db_session.add(product)
    db_session.flush()

    plist = PriceListModel(code="PL-STD", name="Standard", is_active=True)
    db_session.add(plist)
    db_session.flush()

    db_session.add(
        ProductPriceModel(
            price_list_id=plist.id,
            product_id=product.id,
            selling_unit="karung",
            unit_price=Decimal("320000.00"),
            effective_from=now - timedelta(days=1),
        )
    )
    db_session.add(
        InventoryRecordModel(
            product_id=product.id,
            warehouse_id="MAIN",
            available_quantity=Decimal("50"),
            reserved_quantity=Decimal("0"),
            unit="karung",
            recorded_at=now,
        )
    )
    db_session.commit()
    return customer, product


def test_whatsapp_webhook_verification_and_signature(
    client: TestClient,
) -> None:
    """GET verifies Meta hub challenge; POST enforces HMAC-SHA256 when app_secret is set."""
    expected_token = get_settings().whatsapp_verify_token

    bad = client.get(
        "/api/v1/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong-token",
            "hub.challenge": "12345",
        },
    )
    assert bad.status_code == 401

    good = client.get(
        "/api/v1/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": expected_token,
            "hub.challenge": "challenge-987",
        },
    )
    assert good.status_code == 200
    assert good.text == "challenge-987"

    secret = "meta-app-secret-test"
    signed_gateway = MockWhatsAppGateway(app_secret=secret)
    client.app.dependency_overrides[get_whatsapp_gateway] = lambda: signed_gateway  # type: ignore[attr-defined]

    body_bytes = json.dumps(
        _wa_payload(sender="628111111111", message_id="wamid.sig.1", text="Halo")
    ).encode("utf-8")
    tampered = client.post(
        "/api/v1/webhooks/whatsapp",
        content=body_bytes,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": "sha256=deadbeef",
        },
    )
    assert tampered.status_code == 401

    valid_sig = "sha256=" + hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
    accepted = client.post(
        "/api/v1/webhooks/whatsapp",
        content=body_bytes,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": valid_sig,
        },
    )
    assert accepted.status_code == 200
    assert accepted.json()["data"]["processed_messages"] == 1


def test_whatsapp_end_to_end_order_deduplication_and_delivery_status(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
    mock_whatsapp: MockWhatsAppGateway,
) -> None:
    """Inbound WA order -> quotation -> Setuju -> sales order + deduplication + delivery status."""
    _seed_catalog_and_customer(db_session)
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="staff@orderdesk.test",
        role=Role.STAFF,
    )
    headers = {"Authorization": f"Bearer {staff_token}"}

    inbound_order = _wa_payload(
        sender="6281234567890",
        message_id="wamid.ord.1",
        text="Pesan 2 karung Beras Premium 25kg",
    )
    res1 = client.post("/api/v1/webhooks/whatsapp", json=inbound_order)
    assert res1.status_code == 200
    d1 = res1.json()["data"]
    assert d1["processed_messages"] == 1
    assert len(d1["order_task_ids"]) == 1
    task_id = d1["order_task_ids"][0]

    # Duplicate webhook delivery with identical wamid must be deduplicated cleanly
    dup = client.post("/api/v1/webhooks/whatsapp", json=inbound_order)
    assert dup.status_code == 200
    assert dup.json()["data"]["processed_messages"] == 0
    assert dup.json()["data"]["deduplicated_messages"] == 1

    # Quotation summary was sent to WhatsApp
    assert len(mock_whatsapp.store.sent_messages) == 1
    qt_msg_id = str(mock_whatsapp.store.sent_messages[0]["id"])
    assert "QT-" in str(mock_whatsapp.store.sent_messages[0]["text"])

    # Meta status callback updates outbound message delivery status
    st_res = client.post(
        "/api/v1/webhooks/whatsapp",
        json=_wa_status_payload(message_id=qt_msg_id, status="delivered"),
    )
    assert st_res.status_code == 200
    assert st_res.json()["data"]["status_updates"] == 1

    # Customer replies "Setuju" -> final sales order created automatically
    confirm_res = client.post(
        "/api/v1/webhooks/whatsapp",
        json=_wa_payload(
            sender="6281234567890",
            message_id="wamid.ord.2",
            text="Setuju",
        ),
    )
    assert confirm_res.status_code == 200, confirm_res.text
    assert confirm_res.json()["data"]["order_task_ids"] == [task_id]
    assert len(mock_whatsapp.store.sent_messages) == 2
    assert "ORD-" in str(mock_whatsapp.store.sent_messages[1]["text"])

    # Verify order status via API
    order_detail = client.get(f"/api/v1/orders/{task_id}", headers=headers)
    assert order_detail.status_code == 200
    assert order_detail.json()["data"]["workflow_state"] == "completed"

    # Verify conversations list and detail include delivery status update
    convs = client.get("/api/v1/conversations", headers=headers)
    assert convs.status_code == 200
    assert convs.json()["data"]["meta"]["total"] == 1
    conv_id = convs.json()["data"]["items"][0]["id"]

    conv_detail = client.get(f"/api/v1/conversations/{conv_id}", headers=headers)
    assert conv_detail.status_code == 200
    messages = conv_detail.json()["data"]["messages"]
    qt_msg = next(m for m in messages if m["external_message_id"] == qt_msg_id)
    assert qt_msg["delivery_status"] == "delivered"


def test_operator_takeover_pauses_ai_and_dashboard_summary(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
    mock_whatsapp: MockWhatsAppGateway,
) -> None:
    """Operator takeover prevents AI auto-replies while operator can send manual messages."""
    _seed_catalog_and_customer(db_session)
    _, manager_token = seed_user(
        db_session,
        fake_auth,
        email="manager@orderdesk.test",
        full_name="Sari Manager",
        role=Role.MANAGER,
    )
    headers = {"Authorization": f"Bearer {manager_token}"}

    # Customer sends an unknown item causing needs_attention / waiting_for_customer exception
    client.post(
        "/api/v1/webhooks/whatsapp",
        json=_wa_payload(
            sender="628999000111",
            message_id="wamid.unk.1",
            text="Mau pesan 5 karung Produk Misterius",
        ),
    )

    convs = client.get("/api/v1/conversations", headers=headers).json()["data"]["items"]
    assert len(convs) == 1
    conv_id = convs[0]["id"]
    sent_before_takeover = len(mock_whatsapp.store.sent_messages)

    # Operator triggers human takeover
    takeover = client.post(f"/api/v1/conversations/{conv_id}/takeover", headers=headers)
    assert takeover.status_code == 200
    assert takeover.json()["data"]["status"] == "human_takeover"

    # Subsequent inbound message must be stored without AI auto-reply
    follow_up = client.post(
        "/api/v1/webhooks/whatsapp",
        json=_wa_payload(
            sender="628999000111",
            message_id="wamid.unk.2",
            text="Halo ada orang?",
        ),
    )
    assert follow_up.status_code == 200
    assert follow_up.json()["data"]["processed_messages"] == 1
    assert len(mock_whatsapp.store.sent_messages) == sent_before_takeover

    # Operator manually replies via dashboard API
    manual = client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers=headers,
        json={"text": "Halo Pak, saya Sari dari OrderDesk siap membantu."},
    )
    assert manual.status_code == 200
    assert manual.json()["data"]["sender_type"] == "operator"
    assert len(mock_whatsapp.store.sent_messages) == sent_before_takeover + 1

    # Verify Dashboard endpoints return expected KPIs, exceptions, and audit activity
    summary = client.get("/api/v1/dashboard/summary", headers=headers)
    assert summary.status_code == 200
    s_data = summary.json()["data"]
    assert s_data["orders_received_today"] >= 1
    assert s_data["open_conversations"] == 1
    assert s_data["orders_needing_attention"] >= 1

    exceptions = client.get("/api/v1/dashboard/exceptions", headers=headers)
    assert exceptions.status_code == 200
    assert exceptions.json()["data"]["meta"]["total"] >= 1

    activity = client.get("/api/v1/dashboard/activity", headers=headers)
    assert activity.status_code == 200
    actions = [row["action"] for row in activity.json()["data"]["items"]]
    assert "conversation.takeover" in actions
    assert "message.operator_sent" in actions

    # Release takeover back to AI and verify AI responds again
    released = client.post(f"/api/v1/conversations/{conv_id}/release", headers=headers)
    assert released.status_code == 200
    assert released.json()["data"]["status"] == "open"

    sent_before_release_msg = len(mock_whatsapp.store.sent_messages)
    # A clear ordering message (not casual chatter — casual messages are
    # intentionally left unanswered since the 18 Dec 2026 gating decision).
    resumed_msg = client.post(
        "/api/v1/webhooks/whatsapp",
        json=_wa_payload(
            sender="628999000111",
            message_id="wamid.unk.3",
            text="Mau ambil lagi 2 karung beras premium 5 kg",
        ),
    )
    assert resumed_msg.status_code == 200
    assert len(mock_whatsapp.store.sent_messages) == sent_before_release_msg + 1

    activity_after = client.get("/api/v1/dashboard/activity", headers=headers)
    actions_after = [row["action"] for row in activity_after.json()["data"]["items"]]
    assert "conversation.released_to_ai" in actions_after
