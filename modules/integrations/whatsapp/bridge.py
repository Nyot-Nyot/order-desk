"""WhatsApp Web bridge adapter (zero-cost demo transport).

The bridge is a small Node service that links a real phone number through
WhatsApp Web and exposes it over HTTP. OrderDesk talks to it through the same
``WhatsAppGateway`` port used by the official Meta Cloud API adapter, so the
order pipeline never has to know which transport delivered a message.

Inbound payloads keep the Meta WhatsApp Cloud API shape, which means the
existing webhook parser and message pipeline work unchanged.
"""

import httpx

from modules.integrations.stt.ports import MediaPayload
from modules.integrations.whatsapp.adapter import (
    parse_whatsapp_webhook,
    verify_meta_signature,
)
from modules.integrations.whatsapp.contracts import (
    DeliveryStatusEvent,
    InternalMessageContract,
    OutboundSendResult,
)
from modules.integrations.whatsapp.errors import normalize_meta_error
from shared.config import Settings
from shared.exceptions.errors import ExternalServiceError


class WhatsAppWebBridgeGateway:
    """Adapter that proxies WhatsApp traffic to the local WhatsApp Web bridge."""

    def __init__(self, settings: Settings, timeout_seconds: float | None = None) -> None:
        self._base_url = settings.whatsapp_bridge_url.rstrip("/")
        self._app_secret = settings.whatsapp_app_secret or settings.whatsapp_bridge_secret
        self._timeout = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.whatsapp_bridge_timeout_seconds
        )

    def verify_signature(self, raw_body: bytes, signature_header: str | None) -> None:
        """Validate the HMAC signature produced by the bridge."""
        verify_meta_signature(raw_body, signature_header, self._app_secret)

    def parse_webhook(
        self,
        payload: dict[str, object],
    ) -> tuple[list[InternalMessageContract], list[DeliveryStatusEvent]]:
        """Parse the Meta-shaped payload forwarded by the bridge."""
        return parse_whatsapp_webhook(payload)

    def send_text(self, recipient: str, text: str) -> OutboundSendResult:
        """Send a text message through the bridge."""
        return self._post_send(recipient, text)

    def send_template(
        self,
        recipient: str,
        template_name: str,
        language: str,
        parameters: list[str],
    ) -> OutboundSendResult:
        """Send a template message through the bridge.

        WhatsApp Web has no template concept, so the rendered body is sent as a
        normal message while the template metadata is preserved for auditing.
        """
        body = " ".join([*parameters]).strip() or template_name
        return self._post_send(recipient, body, template_name=template_name, language=language)

    def _headers(self) -> dict[str, str]:
        """Return shared-secret headers for authenticating bridge HTTP calls."""
        if not self._app_secret:
            return {}
        return {"X-Bridge-Secret": self._app_secret}

    def get_health(self) -> dict[str, object]:
        """Fetch live connection status and linked phone number from the bridge."""
        try:
            resp = httpx.get(
                f"{self._base_url}/health",
                headers=self._headers(),
                timeout=min(self._timeout, 5.0),
            )
        except httpx.HTTPError as exc:
            return {
                "reachable": False,
                "status": "offline",
                "connected": False,
                "phone": None,
                "has_qr": False,
                "last_error": str(exc),
            }
        if resp.status_code >= 400:
            return {
                "reachable": False,
                "status": "offline",
                "connected": False,
                "phone": None,
                "has_qr": False,
                "last_error": f"Bridge returned HTTP {resp.status_code}",
            }
        try:
            data = resp.json()
        except ValueError:
            data = {}
        payload = data if isinstance(data, dict) else {}
        return {
            "reachable": True,
            "status": str(payload.get("status") or "unknown"),
            "connected": bool(payload.get("connected")),
            "phone": str(payload["phone"]) if payload.get("phone") else None,
            "has_qr": bool(payload.get("has_qr")),
            "last_error": str(payload["last_error"]) if payload.get("last_error") else None,
        }

    def get_qr(self) -> dict[str, object]:
        """Fetch active pairing QR data URL from the bridge if awaiting scan."""
        try:
            resp = httpx.get(
                f"{self._base_url}/qr",
                headers=self._headers(),
                timeout=min(self._timeout, 5.0),
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                code="WHATSAPP_BRIDGE_UNREACHABLE",
                message=f"Unable to reach WhatsApp bridge QR API: {exc}",
                status_code=502,
            ) from exc
        if resp.status_code == 404:
            return {"qr": None, "data_url": None}
        if resp.status_code >= 400:
            raise ExternalServiceError(
                code="WHATSAPP_BRIDGE_REJECTED",
                message=f"WhatsApp bridge QR API returned HTTP {resp.status_code}",
                status_code=502,
            )
        data = resp.json()
        return {
            "qr": data.get("qr") if isinstance(data, dict) else None,
            "data_url": data.get("data_url") if isinstance(data, dict) else None,
        }

    def relink(self) -> dict[str, object]:
        """Clear linked session on the bridge so a new phone can pair via QR."""
        try:
            resp = httpx.post(
                f"{self._base_url}/relink",
                headers=self._headers(),
                timeout=min(self._timeout, 10.0),
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                code="WHATSAPP_BRIDGE_UNREACHABLE",
                message=f"Unable to reach WhatsApp bridge relink API: {exc}",
                status_code=502,
            ) from exc
        if resp.status_code >= 400:
            raise ExternalServiceError(
                code="WHATSAPP_BRIDGE_REJECTED",
                message=f"WhatsApp bridge relink returned HTTP {resp.status_code}",
                status_code=502,
            )
        data = resp.json()
        return data if isinstance(data, dict) else {"ok": True}

    def _post_send(
        self,
        recipient: str,
        text: str,
        *,
        template_name: str | None = None,
        language: str | None = None,
    ) -> OutboundSendResult:
        payload: dict[str, object] = {
            "to": recipient.lstrip("+"),
            "text": text,
        }
        if template_name:
            payload["template"] = template_name
            payload["language"] = language
        try:
            resp = httpx.post(
                f"{self._base_url}/send",
                json=payload,
                headers=self._headers(),
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            return OutboundSendResult(
                external_message_id=None,
                status="failed",
                error_message=f"WhatsApp bridge unreachable: {exc}",
                error_code="WHATSAPP_BRIDGE_UNREACHABLE",
            )

        if resp.status_code >= 400:
            try:
                body: object = resp.json()
            except ValueError:
                body = None
            info = normalize_meta_error(resp.status_code, body)
            code = info.code
            if code == "WHATSAPP_DELIVERY_FAILED":
                code = "WHATSAPP_BRIDGE_REJECTED"
            return OutboundSendResult(
                external_message_id=None,
                status="failed",
                error_message=info.message,
                error_code=code,
            )

        try:
            data = resp.json()
        except ValueError:
            return OutboundSendResult(
                external_message_id=None,
                status="failed",
                error_message="WhatsApp bridge returned a malformed response",
                error_code="WHATSAPP_BRIDGE_MALFORMED_RESPONSE",
            )
        external_id = data.get("id") if isinstance(data, dict) else None
        return OutboundSendResult(
            external_message_id=str(external_id) if external_id else None,
            status="sent",
        )

    def download_media(
        self,
        media_id: str,
        *,
        mime_type: str = "application/octet-stream",
        filename: str | None = None,
    ) -> MediaPayload:
        """Download an inbound media attachment stored by the bridge."""
        try:
            resp = httpx.get(
                f"{self._base_url}/media/{media_id}",
                headers=self._headers(),
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                code="WHATSAPP_MEDIA_UNAVAILABLE",
                message=f"Unable to reach the WhatsApp bridge media API: {exc}",
                status_code=502,
            ) from exc

        if resp.status_code >= 400:
            raise ExternalServiceError(
                code="WHATSAPP_MEDIA_UNAVAILABLE",
                message=f"WhatsApp bridge media API returned HTTP {resp.status_code}",
                status_code=502,
            )

        resolved_mime = str(resp.headers.get("Content-Type") or mime_type)
        extension = resolved_mime.split("/")[-1].split(";")[0] or "bin"
        return MediaPayload(
            data=resp.content,
            mime_type=resolved_mime,
            filename=filename or f"{media_id}.{extension}",
        )
