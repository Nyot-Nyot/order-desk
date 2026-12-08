"""SalesOrderGateway port for decoupling ERP/external sales order submission (TDD 10.6)."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True, slots=True)
class GatewayOrderPayload:
    """Normalized sales order payload sent to internal or external ERP gateway."""

    order_number: str
    idempotency_key: str
    customer_id: str
    currency: str
    total_amount: Decimal
    items: list[dict[str, object]]


@dataclass(frozen=True, slots=True)
class GatewayOrderResult:
    """Outcome returned by a SalesOrderGateway implementation."""

    status: str  # "created", "submitted", "uncertain", "not_found"
    external_reference: str | None = None


class SalesOrderGateway(Protocol):
    """Port abstracting sales order persistence/dispatch to ERP or internal database."""

    def create_sales_order(self, payload: GatewayOrderPayload) -> GatewayOrderResult:
        """Submit or register a sales order; may raise ExternalServiceError on timeout."""
        ...

    def get_sales_order_status(self, external_id: str) -> GatewayOrderResult:
        """Query whether an uncertain sales order already exists in the target system."""
        ...
