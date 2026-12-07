"""Products domain enums and text/unit normalization helpers."""

import re
from difflib import SequenceMatcher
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
    FUZZY = "fuzzy"


_WHITESPACE_RE = re.compile(r"\s+")


def normalize_product_text(value: str) -> str:
    """Normalize product name or alias for deterministic matching."""
    return _WHITESPACE_RE.sub(" ", value.strip().lower())


def normalize_unit(unit: str) -> str:
    """Normalize unit string consistently."""
    return _WHITESPACE_RE.sub(" ", unit.strip().lower())


def fuzzy_similarity(query: str, target: str) -> float:
    """Compute deterministic similarity score in [0.0, 1.0] for typo tolerance."""
    norm_q = normalize_product_text(query)
    norm_t = normalize_product_text(target)
    if not norm_q or not norm_t:
        return 0.0
    seq_ratio = SequenceMatcher(None, norm_q, norm_t).ratio()
    q_tokens = set(norm_q.split())
    t_tokens = set(norm_t.split())
    if not q_tokens or not t_tokens:
        return seq_ratio
    overlap = len(q_tokens & t_tokens) / max(len(q_tokens), len(t_tokens))
    return max(seq_ratio, 0.7 * seq_ratio + 0.3 * overlap)
