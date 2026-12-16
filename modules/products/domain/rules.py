"""Products domain enums and text normalization helpers."""

import re
from enum import StrEnum


class ProductStatus(StrEnum):
    """Allowed catalog statuses for a product."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    DISCONTINUED = "discontinued"


class MatchType(StrEnum):
    """How a product candidate matched a search query."""

    EXACT_SKU = "exact_sku"
    EXACT_NAME = "exact_name"
    EXACT_ALIAS = "exact_alias"
    PARTIAL = "partial"


_WHITESPACE_RE = re.compile(r"\s+")


def normalize_product_text(value: str) -> str:
    """Normalize product name or alias for deterministic matching."""
    return _WHITESPACE_RE.sub(" ", value.strip().lower())
