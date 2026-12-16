"""Quotations and customer confirmation domain enums."""

from enum import StrEnum


class QuotationStatus(StrEnum):
    """Lifecycle states of a versioned quotation."""

    DRAFT = "draft"
    SENT = "sent"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"
    EXPIRED = "expired"


class ConfirmationDecision(StrEnum):
    """Customer decision categories for a quotation (PRD FR-QUO-03)."""

    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    CHANGE_REQUESTED = "change_requested"
    AMBIGUOUS = "ambiguous"
