"""Tests for Phase 11 Task 1: WhatsApp templates, service window policy, and error codes."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from modules.integrations.whatsapp.adapter import MockWhatsAppGateway, WhatsAppCloudAdapter
from modules.integrations.whatsapp.errors import normalize_meta_error, normalize_meta_error_text
from modules.integrations.whatsapp.policy import MessagingPolicy
from shared.config import get_settings
from tests.integration.test_messaging_and_whatsapp import _seed_catalog_and_customer, _wa_payload

# --------------------------------------------------------------------------- errors


def test_meta_service_window_error_is_normalized() -> None:
    """Meta code 131047 becomes a stable, actionable application error code."""
    info = normalize_meta_error(
        400,
        {
            "error": {
                "code": 131047,
                "title": "Re-engagement message",
                "message": "Message failed to send because more than 24 hours have passed",
            }
        },
    )
    assert info.code == "WHATSAPP_OUTSIDE_SERVICE_WINDOW"
    assert info.meta_code == 131047
    assert "24-hour customer service window" in info.message


def test_unknown_meta_error_keeps_the_meta_code() -> None:
    """Unknown Meta codes still produce a deterministic code plus the original code."""
    info = normalize_meta_error(400, {"error": {"code": 987654, "title": "Weird"}})
    assert info.code == "WHATSAPP_DELIVERY_FAILED"
    assert info.meta_code == 987654
    assert "987654" in info.message


def test_non_json_meta_error_body_is_handled() -> None:
    """A non-JSON error body must not raise and still yields a usable message."""
    info = normalize_meta_error_text(502, "<html>bad gateway</html>")
    assert info.code == "WHATSAPP_DELIVERY_FAILED"
    assert "502" in info.message


# --------------------------------------------------------------------------- adapter


def test_cloud_adapter_sends_template_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    """Template messages use the Meta template payload with body parameters."""
    captured: dict[str, object] = {}

    def _fake_post(url: str, *, headers: dict[str, str], json: dict, timeout: float):  # noqa: A002
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        return httpx.Response(
            200,
            json={"messages": [{"id": "wamid.tpl.1"}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", _fake_post)

    settings = get_settings().model_copy(
        update={
            "whatsapp_access_token": "token-123",
            "whatsapp_phone_number_id": "phone-456",
            "whatsapp_graph_api_base_url": "https://graph.example.test",
        }
    )
    adapter = WhatsAppCloudAdapter(settings)
    result = adapter.send_template("6281234567890", "orderdesk_quotation", "id", ["Halo Pak Budi"])

    assert result.status == "sent"
    assert result.external_message_id == "wamid.tpl.1"
    payload = captured["json"]
    assert isinstance(payload, dict)
    assert payload["type"] == "template"
    template = payload["template"]
    assert isinstance(template, dict)
    assert template["name"] == "orderdesk_quotation"
    assert template["language"] == {"code": "id"}
    components = template["components"]
    assert isinstance(components, list)
    assert components[0]["parameters"][0]["text"] == "Halo Pak Budi"
    assert str(captured["url"]).startswith("https://graph.example.test/")


def test_cloud_adapter_normalizes_delivery_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A Meta rejection is reported with a stable error code, not raw text."""
    def _fake_post(url: str, *, headers: dict[str, str], json: dict, timeout: float):  # noqa: A002
        return httpx.Response(
            400,
            json={"error": {"code": 131047, "title": "Re-engagement message"}},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", _fake_post)

    settings = get_settings().model_copy(
        update={
            "whatsapp_access_token": "token-123",
            "whatsapp_phone_number_id": "phone-456",
        }
    )
    result = WhatsAppCloudAdapter(settings).send_text("6281234567890", "halo")
    assert result.status == "failed"
    assert result.error_code == "WHATSAPP_OUTSIDE_SERVICE_WINDOW"
    assert result.error_message


# --------------------------------------------------------------------------- policy


def test_service_window_expires_after_configured_hours() -> None:
    """The window closes once the configured number of hours elapsed."""
    policy = MessagingPolicy(customer_service_window_hours=24)
    now = datetime.now(UTC)
    assert policy.window_expired(now - timedelta(hours=23), now=now) is False
    assert policy.window_expired(now - timedelta(hours=25), now=now) is True
    assert policy.window_expired(None, now=now) is True


def test_allowlist_blocks_unknown_senders() -> None:
    """An empty allowlist allows everyone; a populated one restricts senders."""
    unrestricted = MessagingPolicy()
    assert unrestricted.is_allowed("628123456789") is True

    restricted = MessagingPolicy(allowed_numbers=frozenset({"628999999999"}))
    assert restricted.is_allowed("628999999999") is True
    assert restricted.is_allowed("628123456789") is False


# --------------------------------------------------------------------------- integration


def test_expired_window_uses_approved_template(
    client: TestClient,
    db_session: Session,
) -> None:
    """Replies sent after the service window expired go out as a template message."""
    _seed_catalog_and_customer(db_session)

    settings = get_settings().model_copy(
        update={
            "whatsapp_template_quotation": "orderdesk_quotation",
            "whatsapp_template_default_language": "id",
        }
    )
    client.app.dependency_overrides[get_settings] = lambda: settings  # type: ignore[attr-defined]

    gateway = MockWhatsAppGateway()
    client.app.dependency_overrides[
        __import__("apps.api.dependencies", fromlist=["get_whatsapp_gateway"]).get_whatsapp_gateway
    ] = lambda: gateway  # type: ignore[attr-defined]

    # Pretend the last inbound message is older than the 24-hour window by
    # back-dating it after the conversation has been created.
    res = client.post(
        "/api/v1/webhooks/whatsapp",
        json=_wa_payload(
            sender="6281234567890",
            message_id="wamid.tpl.1",
            text="Pesan 2 karung Beras Premium 25kg",
        ),
    )
    assert res.status_code == 200, res.text
    assert res.json()["data"]["processed_messages"] == 1

    # Back-date the inbound message so the next reply falls outside the window.
    from modules.conversations.infrastructure.models import MessageModel

    db_session.query(MessageModel).filter(
        MessageModel.external_message_id == "wamid.tpl.1"
    ).update({"received_at": datetime.now(UTC) - timedelta(hours=30)})
    db_session.commit()

    # The quotation reply was already sent for the first inbound message; trigger
    # a fresh reply by asking for a change on the active task.
    res2 = client.post(
        "/api/v1/webhooks/whatsapp",
        json=_wa_payload(
            sender="6281234567890",
            message_id="wamid.tpl.2",
            text="Setuju",
        ),
    )
    assert res2.status_code == 200, res2.text

    template_sends = [m for m in gateway.store.sent_messages if m.get("kind") == "template"]
    assert template_sends, gateway.store.sent_messages
    assert template_sends[0]["template"] == "orderdesk_quotation"
    assert template_sends[0]["language"] == "id"


def test_allowlist_ignores_unknown_senders(
    client: TestClient,
    db_session: Session,
) -> None:
    """Numbers outside the demo allowlist are ignored without creating a workflow."""
    _seed_catalog_and_customer(db_session)

    settings = get_settings().model_copy(
        update={"whatsapp_demo_allowed_numbers": "628999999999"}
    )
    client.app.dependency_overrides[get_settings] = lambda: settings  # type: ignore[attr-defined]

    res = client.post(
        "/api/v1/webhooks/whatsapp",
        json=_wa_payload(
            sender="6281234567890",
            message_id="wamid.blocked.1",
            text="Pesan 2 karung Beras Premium 25kg",
        ),
    )
    assert res.status_code == 200, res.text
    data = res.json()["data"]
    assert data["ignored_messages"] == 1
    assert data["processed_messages"] == 0
    assert data["order_task_ids"] == []
