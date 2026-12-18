"""Tests for Phase 10 Task 4: speech-to-text for WhatsApp voice notes and media metadata."""

import hashlib
import hmac
import json

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from modules.conversations.infrastructure.models import MessageModel
from modules.conversations.infrastructure.repositories import ConversationRepository
from modules.customers.infrastructure.models import CustomerModel
from modules.integrations.stt.adapters import MockSTTProvider, OpenAICompatibleSTTProvider
from modules.integrations.stt.ports import MediaPayload
from modules.products.infrastructure.models import ProductModel
from shared.config import Settings, get_settings
from shared.exceptions.errors import ExternalServiceError


def _audio_payload(*, sender: str, message_id: str) -> dict[str, object]:
    """Build a WhatsApp webhook payload containing an inbound voice note."""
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
                            "messages": [
                                {
                                    "from": sender,
                                    "id": message_id,
                                    "timestamp": "1733640000",
                                    "type": "audio",
                                    "audio": {
                                        "id": "media-audio-1",
                                        "mime_type": "audio/ogg; codecs=opus",
                                        "sha256": "abc123",
                                        "voice": True,
                                    },
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


def _seed_customer(db_session: Session) -> None:
    customer = CustomerModel(
        customer_code="CUST-STT-001",
        name="Toko Berkah",
        whatsapp_number="+6281234567890",
        status="active",
        default_delivery_address="Jl. Sudirman No. 10, Jakarta",
    )
    product = ProductModel(
        sku="SKU-RICE-01",
        name="Beras Premium 25kg",
        base_unit="karung",
        selling_unit="karung",
        status="active",
    )
    db_session.add_all([customer, product])
    db_session.commit()


def _post_webhook(client: TestClient, payload: dict[str, object]) -> dict[str, object]:
    raw = json.dumps(payload).encode("utf-8")
    secret = get_settings().whatsapp_app_secret
    headers = {"Content-Type": "application/json"}
    if secret:
        digest = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
        headers["X-Hub-Signature-256"] = f"sha256={digest}"
    resp = client.post("/api/v1/webhooks/whatsapp", content=raw, headers=headers)
    assert resp.status_code == 200
    return resp.json()["data"]  # type: ignore[return-value]


def test_voice_note_is_transcribed_and_media_metadata_persisted(
    client: TestClient,
    db_session: Session,
) -> None:
    """An inbound voice note is transcribed and its media metadata is stored on the message."""
    _seed_customer(db_session)
    result = _post_webhook(
        client,
        _audio_payload(sender="6281234567890", message_id="wamid-stt-1"),
    )
    assert result["processed_messages"] == 1

    repo = ConversationRepository(db_session)
    message = repo.get_message_by_external_id("wamid-stt-1")
    assert message is not None
    assert message.message_type == "audio"

    content = message.content
    media = content.get("media")
    assert isinstance(media, dict)
    assert media["media_id"] == "media-audio-1"
    assert media["mime_type"] == "audio/ogg; codecs=opus"
    assert media["transcription_status"] == "completed"
    assert media["size_bytes"] == 0

    transcription = content.get("transcription")
    assert isinstance(transcription, dict)
    assert transcription["status"] == "completed"
    assert transcription["provider"] == "mock"
    assert transcription["text"]


def test_failed_transcription_is_recorded_and_customer_is_asked_to_repeat(
    client: TestClient,
    db_session: Session,
    mock_whatsapp,
) -> None:
    """A transcription failure never aborts intake.

    Since the 18 Dec 2026 intent-gating decision the agent only replies when an
    order conversation is active, so a failed transcription from a chat without
    an active order is recorded silently instead of prompting for text.
    """
    _seed_customer(db_session)
    secret = get_settings().whatsapp_app_secret
    raw = json.dumps(_audio_payload(sender="6281234567890", message_id="wamid-stt-2")).encode()
    headers = {"Content-Type": "application/json"}
    if secret:
        digest = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
        headers["X-Hub-Signature-256"] = f"sha256={digest}"

    # The mock WhatsApp gateway raises when media download is not possible.
    from modules.integrations.whatsapp.adapter import MockWhatsAppGateway

    def _boom(*args: object, **kwargs: object) -> MediaPayload:
        raise ExternalServiceError(
            code="WHATSAPP_MEDIA_UNAVAILABLE",
            message="media download failed",
            status_code=502,
        )

    original = MockWhatsAppGateway.download_media
    MockWhatsAppGateway.download_media = _boom  # type: ignore[method-assign]
    try:
        resp = client.post("/api/v1/webhooks/whatsapp", content=raw, headers=headers)
    finally:
        MockWhatsAppGateway.download_media = original  # type: ignore[method-assign]

    assert resp.status_code == 200
    repo = ConversationRepository(db_session)
    message = repo.get_message_by_external_id("wamid-stt-2")
    assert message is not None
    media = message.content.get("media")
    assert isinstance(media, dict)
    assert media["transcription_status"] == "failed"
    assert media["transcription_error"] == "media download failed"
    # No active order conversation: the failure is recorded without an auto-reply.
    assert mock_whatsapp.store.sent_messages == []


def test_mock_stt_provider_returns_deterministic_transcript() -> None:
    """The offline provider always returns the configured transcript."""
    provider = MockSTTProvider(transcript="Minta dua karung beras", language="id")
    result = provider.transcribe(
        MediaPayload(data=b"audio", mime_type="audio/ogg", filename="voice.ogg")
    )
    assert result.text == "Minta dua karung beras"
    assert result.language == "id"
    assert result.provider == "mock"


def test_http_stt_provider_posts_multipart_and_maps_response() -> None:
    """The HTTP adapter uploads the audio and normalises the provider response."""
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["content_type"] = request.headers.get("content-type", "")
        captured["authorization"] = request.headers.get("authorization")
        captured["body"] = request.content
        return httpx.Response(200, json={"text": "Dua karung beras premium"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    settings = Settings(
        stt_api_key="stt-key",
        stt_base_url="https://stt.example.test/v1",
        stt_model="whisper-large",
        stt_language="id",
    )
    provider = OpenAICompatibleSTTProvider(settings, client=client)
    result = provider.transcribe(
        MediaPayload(data=b"audio-bytes", mime_type="audio/ogg", filename="voice.ogg")
    )

    assert result.text == "Dua karung beras premium"
    assert result.provider == "http"
    assert captured["url"] == "https://stt.example.test/v1/audio/transcriptions"
    assert captured["authorization"] == "Bearer stt-key"
    content_type = str(captured["content_type"])
    assert content_type.startswith("multipart/form-data")


def test_http_stt_provider_reports_provider_failures() -> None:
    """Provider errors surface as explicit external service failures."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="stt down")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = OpenAICompatibleSTTProvider(
        Settings(stt_api_key="stt-key", stt_base_url="https://stt.example.test/v1"),
        client=client,
    )
    try:
        provider.transcribe(
            MediaPayload(data=b"audio", mime_type="audio/ogg", filename="voice.ogg")
        )
    except ExternalServiceError as exc:
        assert exc.code == "STT_REJECTED"
    else:  # pragma: no cover - defensive
        raise AssertionError("Expected ExternalServiceError")


def test_message_rows_remain_queryable_for_media_metadata(
    client: TestClient,
    db_session: Session,
) -> None:
    """Persisted media metadata is readable from the message store."""
    _seed_customer(db_session)
    _post_webhook(client, _audio_payload(sender="6281234567890", message_id="wamid-stt-3"))
    rows = db_session.query(MessageModel).filter(MessageModel.message_type == "audio").all()
    assert len(rows) == 1
    assert rows[0].content["media"]["media_id"] == "media-audio-1"
