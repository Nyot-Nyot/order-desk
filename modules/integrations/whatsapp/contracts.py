"""Internal message contracts and WhatsApp gateway port (TDD Section 10.2-10.3)."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from modules.integrations.stt.ports import MediaPayload


@dataclass(frozen=True, slots=True)
class InternalMessageContract:
    """Normalized internal message payload decoupled from Meta webhook JSON."""

    external_id: str
    channel: str
    sender: str
    message_type: str  # "text", "audio", "image", "document", "interactive", "unsupported"
    content: dict[str, object]
    received_at: datetime


@dataclass(frozen=True, slots=True)
class DeliveryStatusEvent:
    """Normalized delivery status callback event."""

    external_message_id: str
    status: str  # "sent", "delivered", "read", "failed"
    error_message: str | None = None


@dataclass(frozen=True, slots=True)
class OutboundSendResult:
    """Result returned by outgoing WhatsApp delivery."""

    external_message_id: str | None
    status: str  # "sent", "failed"
    error_message: str | None = None
    error_code: str | None = None


@dataclass
class MockWhatsAppStore:
    """In-memory message sink used by MockWhatsAppGateway in tests and local simulation."""

    sent_messages: list[dict[str, str]] = field(default_factory=list)


class WhatsAppGateway(Protocol):
    """Port abstracting WhatsApp Cloud API verification and message delivery."""

    def verify_signature(self, raw_body: bytes, signature_header: str | None) -> None:
        """Validate incoming webhook signature; raise AuthenticationError if invalid."""
        ...

    def parse_webhook(
        self,
        payload: dict[str, object],
    ) -> tuple[list[InternalMessageContract], list[DeliveryStatusEvent]]:
        """Translate provider webhook payload into internal message contracts."""
        ...

    def send_text(self, recipient: str, text: str) -> OutboundSendResult:
        """Send an outgoing text message to a WhatsApp recipient."""
        ...

    def send_template(
        self,
        recipient: str,
        template_name: str,
        language: str,
        parameters: list[str],
    ) -> OutboundSendResult:
        """Send an approved template message (required outside the service window)."""
        ...

    def download_media(
        self,
        media_id: str,
        *,
        mime_type: str = "application/octet-stream",
        filename: str | None = None,
    ) -> MediaPayload:
        """Download an inbound media attachment for downstream processing."""
        ...
