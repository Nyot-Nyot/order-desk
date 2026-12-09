"""WhatsApp Cloud API and Mock simulation adapters."""

import hashlib
import hmac
from datetime import UTC, datetime
from uuid import uuid4

import httpx

from modules.integrations.stt.ports import MediaPayload
from modules.integrations.whatsapp.contracts import (
    DeliveryStatusEvent,
    InternalMessageContract,
    MockWhatsAppStore,
    OutboundSendResult,
)
from modules.integrations.whatsapp.errors import (
    normalize_meta_error,
    normalize_meta_error_text,
)
from shared.config import Settings
from shared.exceptions.errors import AuthenticationError, ExternalServiceError


def verify_meta_signature(
    raw_body: bytes,
    signature_header: str | None,
    app_secret: str,
) -> None:
    """Validate X-Hub-Signature-256 HMAC-SHA256 signature when app_secret is configured."""
    if not app_secret:
        return
    if not signature_header or not signature_header.startswith("sha256="):
        raise AuthenticationError(
            code="INVALID_WEBHOOK_SIGNATURE",
            message="Missing or malformed X-Hub-Signature-256 header",
        )
    expected = (
        "sha256="
        + hmac.new(
            app_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
    )
    if not hmac.compare_digest(expected, signature_header.strip()):
        raise AuthenticationError(
            code="INVALID_WEBHOOK_SIGNATURE",
            message="Webhook signature verification failed",
        )


def parse_whatsapp_webhook(
    payload: dict[str, object],
) -> tuple[list[InternalMessageContract], list[DeliveryStatusEvent]]:
    """Parse Meta WhatsApp Cloud API webhook payload into internal contracts."""
    messages_out: list[InternalMessageContract] = []
    statuses_out: list[DeliveryStatusEvent] = []

    entries = payload.get("entry")
    if not isinstance(entries, list):
        return messages_out, statuses_out

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        changes = entry.get("changes")
        if not isinstance(changes, list):
            continue
        for change in changes:
            if not isinstance(change, dict):
                continue
            value = change.get("value")
            if not isinstance(value, dict):
                continue

            raw_msgs = value.get("messages")
            if isinstance(raw_msgs, list):
                for raw_msg in raw_msgs:
                    if isinstance(raw_msg, dict):
                        parsed = _parse_single_message(raw_msg)
                        if parsed is not None:
                            messages_out.append(parsed)

            raw_statuses = value.get("statuses")
            if isinstance(raw_statuses, list):
                for raw_st in raw_statuses:
                    if isinstance(raw_st, dict):
                        parsed_st = _parse_status_event(raw_st)
                        if parsed_st is not None:
                            statuses_out.append(parsed_st)

    return messages_out, statuses_out


def _parse_single_message(raw_msg: dict[str, object]) -> InternalMessageContract | None:
    ext_id = str(raw_msg.get("id") or "").strip()
    sender = str(raw_msg.get("from") or "").strip()
    if not ext_id or not sender:
        return None

    msg_type = str(raw_msg.get("type") or "unsupported").strip().lower()
    ts_raw = raw_msg.get("timestamp")
    try:
        received_at = (
            datetime.fromtimestamp(int(str(ts_raw)), tz=UTC) if ts_raw else datetime.now(UTC)
        )
    except ValueError:
        received_at = datetime.now(UTC)

    content: dict[str, object] = {}
    normalized_type = msg_type
    if msg_type == "text":
        text_obj = raw_msg.get("text")
        body = text_obj.get("body") if isinstance(text_obj, dict) else ""
        content = {"text": str(body or "")}
    elif msg_type == "interactive":
        inter = raw_msg.get("interactive")
        reply_title = ""
        if isinstance(inter, dict):
            btn = inter.get("button_reply")
            lst = inter.get("list_reply")
            if isinstance(btn, dict):
                reply_title = str(btn.get("title") or btn.get("id") or "")
            elif isinstance(lst, dict):
                reply_title = str(lst.get("title") or lst.get("id") or "")
        content = {"text": reply_title}
    elif msg_type in ("audio", "image", "document"):
        media_obj = raw_msg.get(msg_type)
        content = dict(media_obj) if isinstance(media_obj, dict) else {}
    else:
        normalized_type = "unsupported"
        content = {"raw_type": msg_type}

    return InternalMessageContract(
        external_id=ext_id,
        channel="whatsapp",
        sender=sender,
        message_type=normalized_type,
        content=content,
        received_at=received_at,
    )


def _parse_status_event(raw_st: dict[str, object]) -> DeliveryStatusEvent | None:
    ext_id = str(raw_st.get("id") or "").strip()
    status_val = str(raw_st.get("status") or "").strip().lower()
    if not ext_id or status_val not in ("sent", "delivered", "read", "failed"):
        return None
    err_msg: str | None = None
    errors = raw_st.get("errors")
    if isinstance(errors, list) and errors and isinstance(errors[0], dict):
        err_msg = str(errors[0].get("message") or errors[0].get("title") or "Delivery failed")
    return DeliveryStatusEvent(
        external_message_id=ext_id,
        status=status_val,
        error_message=err_msg,
    )


class WhatsAppCloudAdapter:
    """Official Meta WhatsApp Business Platform Cloud API adapter."""

    def __init__(self, settings: Settings, timeout_seconds: float | None = None) -> None:
        self._app_secret = settings.whatsapp_app_secret
        self._access_token = settings.whatsapp_access_token
        self._phone_number_id = settings.whatsapp_phone_number_id
        self._api_version = settings.whatsapp_api_version
        self._base_url = settings.whatsapp_graph_api_base_url.rstrip("/")
        self._timeout = (
            timeout_seconds if timeout_seconds is not None else settings.whatsapp_timeout_seconds
        )

    def verify_signature(self, raw_body: bytes, signature_header: str | None) -> None:
        verify_meta_signature(raw_body, signature_header, self._app_secret)

    def parse_webhook(
        self,
        payload: dict[str, object],
    ) -> tuple[list[InternalMessageContract], list[DeliveryStatusEvent]]:
        return parse_whatsapp_webhook(payload)

    def _messages_url(self) -> str:
        return f"{self._base_url}/{self._api_version}/{self._phone_number_id}/messages"

    def _post_message(self, payload: dict[str, object]) -> OutboundSendResult:
        """Send a Graph API message payload and normalize any failure."""
        if not self._access_token or not self._phone_number_id:
            raise ExternalServiceError(
                code="WHATSAPP_NOT_CONFIGURED",
                message="WhatsApp access token or phone number ID is not configured",
                status_code=503,
            )
        headers = {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json",
        }
        try:
            resp = httpx.post(
                self._messages_url(), headers=headers, json=payload, timeout=self._timeout
            )
        except httpx.HTTPError as exc:
            return OutboundSendResult(
                external_message_id=None,
                status="failed",
                error_message=f"WhatsApp API request failed: {exc}",
                error_code="WHATSAPP_API_UNREACHABLE",
            )

        if resp.status_code >= 400:
            try:
                body: object = resp.json()
            except ValueError:
                return OutboundSendResult(
                    external_message_id=None,
                    status="failed",
                    error_message=normalize_meta_error_text(resp.status_code, resp.text).message,
                    error_code=normalize_meta_error_text(resp.status_code, resp.text).code,
                )
            info = normalize_meta_error(resp.status_code, body)
            return OutboundSendResult(
                external_message_id=None,
                status="failed",
                error_message=info.message,
                error_code=info.code,
            )

        try:
            data = resp.json()
        except ValueError:
            return OutboundSendResult(
                external_message_id=None,
                status="failed",
                error_message="WhatsApp API returned a malformed response",
                error_code="WHATSAPP_MALFORMED_RESPONSE",
            )
        msgs = data.get("messages") or []
        ext_id = str(msgs[0].get("id")) if msgs and isinstance(msgs[0], dict) else None
        return OutboundSendResult(external_message_id=ext_id, status="sent")

    def send_text(self, recipient: str, text: str) -> OutboundSendResult:
        payload: dict[str, object] = {
            "messaging_product": "whatsapp",
            "to": recipient.lstrip("+"),
            "type": "text",
            "text": {"body": text},
        }
        return self._post_message(payload)

    def send_template(
        self,
        recipient: str,
        template_name: str,
        language: str,
        parameters: list[str],
    ) -> OutboundSendResult:
        """Send an approved Meta message template."""
        components: list[dict[str, object]] = []
        if parameters:
            components.append(
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": str(value)} for value in parameters],
                }
            )
        payload: dict[str, object] = {
            "messaging_product": "whatsapp",
            "to": recipient.lstrip("+"),
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language or "id"},
            },
        }
        if components:
            payload["template"] = {  # type: ignore[assignment]
                "name": template_name,
                "language": {"code": language or "id"},
                "components": components,
            }
        return self._post_message(payload)

    def download_media(
        self,
        media_id: str,
        *,
        mime_type: str = "application/octet-stream",
        filename: str | None = None,
    ) -> MediaPayload:
        """Download an inbound media attachment through the Meta Cloud API."""
        if not self._access_token:
            raise ExternalServiceError(
                code="WHATSAPP_NOT_CONFIGURED",
                message="WhatsApp access token is not configured",
                status_code=503,
            )
        version = self._api_version
        try:
            meta_resp = httpx.get(
                f"{self._base_url}/{version}/{media_id}",
                headers={"Authorization": f"Bearer {self._access_token}"},
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                code="WHATSAPP_MEDIA_UNAVAILABLE",
                message=f"Unable to reach WhatsApp media API: {exc}",
                status_code=502,
            ) from exc

        if meta_resp.status_code >= 400:
            raise ExternalServiceError(
                code="WHATSAPP_MEDIA_UNAVAILABLE",
                message=f"WhatsApp media API returned HTTP {meta_resp.status_code}",
                status_code=502,
            )

        try:
            media_url = str(meta_resp.json().get("url") or "")
        except ValueError as exc:
            raise ExternalServiceError(
                code="WHATSAPP_MEDIA_UNAVAILABLE",
                message="WhatsApp media API returned a malformed response",
                status_code=502,
            ) from exc
        if not media_url:
            raise ExternalServiceError(
                code="WHATSAPP_MEDIA_UNAVAILABLE",
                message="WhatsApp media API did not return a download URL",
                status_code=502,
            )

        try:
            media_resp = httpx.get(
                media_url,
                headers={"Authorization": f"Bearer {self._access_token}"},
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                code="WHATSAPP_MEDIA_UNAVAILABLE",
                message=f"Unable to download WhatsApp media: {exc}",
                status_code=502,
            ) from exc

        if media_resp.status_code >= 400:
            raise ExternalServiceError(
                code="WHATSAPP_MEDIA_UNAVAILABLE",
                message=f"WhatsApp media download returned HTTP {media_resp.status_code}",
                status_code=502,
            )

        resolved_mime = str(media_resp.headers.get("Content-Type") or mime_type)
        extension = resolved_mime.split("/")[-1].split(";")[0] or "bin"
        return MediaPayload(
            data=media_resp.content,
            mime_type=resolved_mime,
            filename=filename or f"{media_id}.{extension}",
        )


class MockWhatsAppGateway:
    """Simulation WhatsApp adapter for automated tests and offline development."""

    def __init__(self, app_secret: str = "", store: MockWhatsAppStore | None = None) -> None:
        self._app_secret = app_secret
        self.store = store or MockWhatsAppStore()

    def verify_signature(self, raw_body: bytes, signature_header: str | None) -> None:
        verify_meta_signature(raw_body, signature_header, self._app_secret)

    def parse_webhook(
        self,
        payload: dict[str, object],
    ) -> tuple[list[InternalMessageContract], list[DeliveryStatusEvent]]:
        return parse_whatsapp_webhook(payload)

    def send_text(self, recipient: str, text: str) -> OutboundSendResult:
        ext_id = f"wamid.out.{uuid4().hex[:12]}"
        self.store.sent_messages.append({"id": ext_id, "recipient": recipient, "text": text})
        return OutboundSendResult(external_message_id=ext_id, status="sent")

    def send_template(
        self,
        recipient: str,
        template_name: str,
        language: str,
        parameters: list[str],
    ) -> OutboundSendResult:
        """Record a template send in the in-memory sink used by simulations."""
        ext_id = f"wamid.tpl.{uuid4().hex[:12]}"
        rendered = " ".join([template_name, language, *parameters]).strip()
        self.store.sent_messages.append(
            {
                "id": ext_id,
                "recipient": recipient,
                "text": rendered,
                "kind": "template",
                "template": template_name,
                "language": language,
            }
        )
        return OutboundSendResult(external_message_id=ext_id, status="sent")

    def download_media(
        self,
        media_id: str,
        *,
        mime_type: str = "application/octet-stream",
        filename: str | None = None,
    ) -> MediaPayload:
        """Return a deterministic offline media payload for simulations."""
        return MediaPayload(
            data=b"",
            mime_type=mime_type,
            filename=filename or f"{media_id}.bin",
        )
