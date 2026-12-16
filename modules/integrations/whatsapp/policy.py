"""Messaging policy rules for WhatsApp delivery (service window, templates, allowlist).

Meta only accepts free-form replies inside the *customer service window* (24 hours by
default). Outside that window an approved message template is mandatory. This module
keeps that rule in one place so the API and the background worker behave identically.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from shared.config import Settings


@dataclass(frozen=True, slots=True)
class MessagingPolicy:
    """Rules deciding how a WhatsApp message may be delivered to a recipient."""

    customer_service_window_hours: int = 24
    template_clarification: str = ""
    template_quotation: str = ""
    template_default_language: str = "id"
    allowed_numbers: frozenset[str] = field(default_factory=frozenset)

    @classmethod
    def from_settings(cls, settings: Settings) -> "MessagingPolicy":
        """Build a policy from application settings."""
        return cls(
            customer_service_window_hours=settings.whatsapp_customer_service_window_hours,
            template_clarification=settings.whatsapp_template_clarification.strip(),
            template_quotation=settings.whatsapp_template_quotation.strip(),
            template_default_language=settings.whatsapp_template_default_language.strip() or "id",
            allowed_numbers=frozenset(settings.whatsapp_demo_allowed_numbers_list),
        )

    def is_allowed(self, sender: str) -> bool:
        """Whether the given sender may interact with the assistant.

        An empty allowlist means "no restriction" (the default outside demo mode).
        """
        if not self.allowed_numbers:
            return True
        normalized = sender.strip().lstrip("+")
        return any(
            number.strip().lstrip("+") == normalized for number in self.allowed_numbers
        )

    def window_expired(
        self,
        last_inbound_at: datetime | None,
        *,
        now: datetime | None = None,
    ) -> bool:
        """Whether the customer service window for this conversation has expired."""
        if last_inbound_at is None:
            return True
        reference = now or datetime.now(UTC)
        if last_inbound_at.tzinfo is None:
            last_inbound_at = last_inbound_at.replace(tzinfo=UTC)
        window = timedelta(hours=max(self.customer_service_window_hours, 0))
        return reference - last_inbound_at > window

    def template_for(self, kind: str) -> str | None:
        """Return the configured template name for a message kind, if any."""
        mapping = {
            "clarification": self.template_clarification,
            "quotation": self.template_quotation,
        }
        name = mapping.get(kind, "").strip()
        return name or None

    def template_language(self) -> str:
        """Return the configured template language code."""
        return self.template_default_language
