"""Inventory domain enums and freshness helpers."""

from datetime import datetime, timedelta
from enum import StrEnum

from modules.pricing.domain.rules import ensure_utc


class InventoryCheckStatus(StrEnum):
    """Outcome of checking stock availability and freshness."""

    AVAILABLE = "available"
    INSUFFICIENT = "insufficient"
    SOURCE_UNAVAILABLE = "source_unavailable"


class InventoryStockStatus(StrEnum):
    """Admin-facing stock status for a catalog product snapshot."""

    AVAILABLE = "available"
    OUT_OF_STOCK = "out_of_stock"
    STALE = "stale"
    UNRECORDED = "unrecorded"


def is_inventory_fresh(
    *,
    recorded_at: datetime,
    as_of: datetime,
    max_age_minutes: int,
) -> bool:
    """Return True when stock timestamp is within configured freshness window."""
    if max_age_minutes <= 0:
        return False
    age = ensure_utc(as_of) - ensure_utc(recorded_at)
    return age <= timedelta(minutes=max_age_minutes)
