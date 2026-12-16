"""Tests for Phase 11 Task 2: WhatsApp Web bridge transport."""

import hashlib
import hmac

import httpx
import pytest

from modules.integrations.whatsapp.bridge import WhatsAppWebBridgeGateway
from modules.integrations.whatsapp.factory import build_whatsapp_gateway
from shared.config import get_settings
from shared.exceptions.errors import AuthenticationError


def _bridge_settings(**overrides: object):
    """Return settings pointing at a local bridge instance."""
    base = {
        "whatsapp_mode": "web_bridge",
        "whatsapp_bridge_url": "http://bridge.test:8787",
        "whatsapp_bridge_secret": "bridge-secret",
    }
    base.update(overrides)
    return get_settings().model_copy(update=base)


def test_factory_selects_the_bridge_gateway() -> None:
    """`WHATSAPP_MODE=web_bridge` must resolve to the bridge adapter."""
    gateway = build_whatsapp_gateway(_bridge_settings())
    assert isinstance(gateway, WhatsAppWebBridgeGateway)


def test_factory_keeps_cloud_and_mock_selections() -> None:
    """Existing transports must stay reachable through the shared factory."""
    from modules.integrations.whatsapp.adapter import MockWhatsAppGateway, WhatsAppCloudAdapter

    cloud = build_whatsapp_gateway(
        get_settings().model_copy(
            update={"whatsapp_mode": "cloud", "whatsapp_access_token": "t"}
        )
    )
    assert isinstance(cloud, WhatsAppCloudAdapter)

    mock = build_whatsapp_gateway(get_settings().model_copy(update={"whatsapp_mode": "mock"}))
    assert isinstance(mock, MockWhatsAppGateway)


def test_send_text_posts_to_the_bridge(monkeypatch: pytest.MonkeyPatch) -> None:
    """Outbound text is proxied to the bridge HTTP API."""
    captured: dict[str, object] = {}

    def _fake_post(url: str, *, json: dict, headers: dict | None = None, timeout: float):  # noqa: A002
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers or {}
        return httpx.Response(
            200,
            json={"ok": True, "id": "BRIDGE-OUT-1"},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", _fake_post)

    gateway = WhatsAppWebBridgeGateway(_bridge_settings())
    result = gateway.send_text("+6281234567890", "Halo Pak Budi")

    assert result.status == "sent"
    assert result.external_message_id == "BRIDGE-OUT-1"
    assert captured["url"] == "http://bridge.test:8787/send"
    assert captured["headers"] == {"X-Bridge-Secret": "bridge-secret"}
    payload = captured["json"]
    assert isinstance(payload, dict)
    assert payload["to"] == "6281234567890"
    assert payload["text"] == "Halo Pak Budi"


def test_send_template_renders_the_body_and_keeps_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WhatsApp Web has no templates, so the body is sent with template metadata."""
    captured: dict[str, object] = {}

    def _fake_post(url: str, *, json: dict, headers: dict | None = None, timeout: float):  # noqa: A002
        captured["json"] = json
        return httpx.Response(
            200,
            json={"ok": True, "id": "BRIDGE-TPL-1"},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", _fake_post)

    gateway = WhatsAppWebBridgeGateway(_bridge_settings())
    result = gateway.send_template(
        "6281234567890", "orderdesk_quotation", "id", ["Hai Pak Budi, pesanan Anda siap"]
    )

    assert result.status == "sent"
    payload = captured["json"]
    assert isinstance(payload, dict)
    assert payload["text"] == "Hai Pak Budi, pesanan Anda siap"
    assert payload["template"] == "orderdesk_quotation"
    assert payload["language"] == "id"


def test_send_failure_returns_a_stable_error_code(monkeypatch: pytest.MonkeyPatch) -> None:
    """A rejected send must not raise and must expose a stable error code."""
    def _fake_post(url: str, *, json: dict, headers: dict | None = None, timeout: float):  # noqa: A002
        return httpx.Response(
            503,
            json={"error": "whatsapp_not_connected"},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", _fake_post)

    gateway = WhatsAppWebBridgeGateway(_bridge_settings())
    result = gateway.send_text("6281234567890", "halo")
    assert result.status == "failed"
    assert result.error_code == "WHATSAPP_BRIDGE_REJECTED"
    assert result.error_message


def test_send_failure_preserves_bridge_error_detail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real Baileys error text must reach the operator, not a bare HTTP 502.

    Regression (16 Dec 2026 live dry-run): the bridge returned
    ``{"ok": false, "error": "No LID for user …"}`` but the dashboard only
    showed ``WhatsApp delivery failed with HTTP 502`` because the Meta error
    normalizer ignored string-shaped bridge errors.
    """
    def _fake_post(url: str, *, json: dict, headers: dict | None = None, timeout: float):  # noqa: A002
        return httpx.Response(
            502,
            json={"ok": False, "error": "No LID for user 6281234567890@s.whatsapp.net"},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", _fake_post)

    gateway = WhatsAppWebBridgeGateway(_bridge_settings())
    result = gateway.send_text("6281234567890", "halo")

    assert result.status == "failed"
    assert result.error_code == "WHATSAPP_BRIDGE_REJECTED"
    assert result.error_message is not None
    assert "No LID for user" in result.error_message


def test_unreachable_bridge_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    """A dead bridge produces a clear failure instead of an exception."""
    def _fake_post(url: str, *, json: dict, headers: dict | None = None, timeout: float):  # noqa: A002
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "post", _fake_post)

    gateway = WhatsAppWebBridgeGateway(_bridge_settings())
    result = gateway.send_text("6281234567890", "halo")
    assert result.status == "failed"
    assert result.error_code == "WHATSAPP_BRIDGE_UNREACHABLE"


def test_download_media_returns_a_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    """Inbound attachments are fetched from the bridge media endpoint."""
    def _fake_get(url: str, *, headers: dict | None = None, timeout: float):
        assert headers == {"X-Bridge-Secret": "bridge-secret"}
        return httpx.Response(
            200,
            content=b"audio-bytes",
            headers={"Content-Type": "audio/ogg"},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx, "get", _fake_get)

    gateway = WhatsAppWebBridgeGateway(_bridge_settings())
    media = gateway.download_media("wamid.AUDIO.1")
    assert media.data == b"audio-bytes"
    assert media.mime_type == "audio/ogg"
    assert media.filename == "wamid.AUDIO.1.ogg"


def test_bridge_signature_is_verified() -> None:
    """Forwarded payloads must carry a valid HMAC signature."""
    gateway = WhatsAppWebBridgeGateway(_bridge_settings())
    body = b'{"entry":[]}'
    signature = "sha256=" + hmac.new(b"bridge-secret", body, hashlib.sha256).hexdigest()
    gateway.verify_signature(body, signature)

    with pytest.raises(AuthenticationError):
        gateway.verify_signature(body, "sha256=deadbeef")


def test_bridge_health_and_qr_helpers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Health and QR helpers call bridge endpoints with X-Bridge-Secret."""
    def _fake_get(url: str, *, headers: dict | None = None, timeout: float):
        assert headers == {"X-Bridge-Secret": "bridge-secret"}
        if url.endswith("/health"):
            return httpx.Response(
                200,
                json={
                    "status": "awaiting_pairing",
                    "connected": False,
                    "phone": None,
                    "has_qr": True,
                },
                request=httpx.Request("GET", url),
            )
        return httpx.Response(
            200,
            json={"qr": "raw-qr", "data_url": "data:image/png;base64,abc"},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx, "get", _fake_get)
    gateway = WhatsAppWebBridgeGateway(_bridge_settings())
    health = gateway.get_health()
    assert health["reachable"] is True
    assert health["has_qr"] is True

    qr = gateway.get_qr()
    assert qr["data_url"] == "data:image/png;base64,abc"
