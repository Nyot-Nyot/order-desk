"""Customers domain enums and normalization rules."""

import re
from enum import StrEnum

from shared.exceptions.errors import ValidationAppError


class CustomerStatus(StrEnum):
    """Allowed lifecycle statuses for a B2B customer account."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    PENDING_VERIFICATION = "pending_verification"
    BLOCKED = "blocked"


class CustomerLookupStatus(StrEnum):
    """Result of identifying a customer from a WhatsApp sender number."""

    FOUND = "found"
    UNKNOWN_CUSTOMER = "unknown_customer"
    CUSTOMER_CONFLICT = "customer_conflict"


_NON_DIGIT_RE = re.compile(r"[^\d+]")


def normalize_whatsapp_number(raw: str) -> str:
    """Normalize phone numbers into a consistent E.164-like format (+62...)."""
    cleaned = _NON_DIGIT_RE.sub("", raw.strip())
    if not cleaned:
        raise ValidationAppError(
            code="INVALID_WHATSAPP_NUMBER",
            message="WhatsApp number cannot be empty",
        )

    if cleaned.startswith("+"):
        digits = cleaned[1:]
    elif cleaned.startswith("00"):
        digits = cleaned[2:]
    elif cleaned.startswith("0"):
        digits = f"62{cleaned[1:]}"
    else:
        digits = cleaned

    if not digits.isdigit() or not (8 <= len(digits) <= 15):
        raise ValidationAppError(
            code="INVALID_WHATSAPP_NUMBER",
            message=f"Invalid WhatsApp number format: {raw!r}",
        )

    return f"+{digits}"
