"""Pricing domain rules and deterministic decimal calculation helpers."""

from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

MONEY_QUANT = Decimal("0.01")


class PriceStatus(StrEnum):
    """Allowed status values for product price entries."""

    ACTIVE = "active"
    INACTIVE = "inactive"


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive or aware datetime to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def round_money(amount: Decimal) -> Decimal:
    """Round monetary amount deterministically to 2 decimal places."""
    return amount.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def calculate_line_amounts(
    *,
    quantity: Decimal,
    unit_price: Decimal,
    discount_percent: Decimal = Decimal("0"),
) -> tuple[Decimal, Decimal, Decimal]:
    """Return (gross_subtotal, discount_amount, net_subtotal) using Decimal arithmetic."""
    gross = round_money(quantity * unit_price)
    discount = round_money(gross * (discount_percent / Decimal("100")))
    net = round_money(gross - discount)
    return gross, discount, net
