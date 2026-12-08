"""Internal database SalesOrderGateway implementation for MVP."""

from modules.orders.application.ports import GatewayOrderPayload, GatewayOrderResult


class InternalDatabaseSalesOrderGateway:
    """Default MVP gateway storing sales orders inside OrderDesk's Supabase database."""

    def create_sales_order(self, payload: GatewayOrderPayload) -> GatewayOrderResult:
        """Confirm internal sales order creation."""
        return GatewayOrderResult(
            status="created",
            external_reference=f"INT-{payload.order_number}",
        )

    def get_sales_order_status(self, external_id: str) -> GatewayOrderResult:
        """Return created status for recorded internal orders."""
        return GatewayOrderResult(status="created", external_reference=external_id)
