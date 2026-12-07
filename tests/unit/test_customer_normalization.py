"""Unit tests for customer WhatsApp phone normalization."""

import pytest

from modules.customers.domain.rules import normalize_whatsapp_number
from shared.exceptions.errors import ValidationAppError


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0812-3456-7890", "+6281234567890"),
        ("+62 812 3456 7890", "+6281234567890"),
        ("6281234567890", "+6281234567890"),
        ("006281234567890", "+6281234567890"),
    ],
)
def test_normalize_whatsapp_number(raw: str, expected: str) -> None:
    assert normalize_whatsapp_number(raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", "123", "abc"])
def test_normalize_invalid_whatsapp_number_raises(raw: str) -> None:
    with pytest.raises(ValidationAppError):
        normalize_whatsapp_number(raw)
