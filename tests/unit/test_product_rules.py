"""Unit tests for product normalization helpers."""

from modules.products.domain.rules import normalize_product_text


def test_normalize_product_text() -> None:
    assert normalize_product_text("  Beras   Premium   5 KG ") == "beras premium 5 kg"
