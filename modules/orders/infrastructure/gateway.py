"""Sales order gateways: internal database (MVP) and configurable external ERP webhook."""

import hashlib
import hmac
import json
from urllib.parse import quote

import httpx

from modules.orders.application.ports import GatewayOrderPayload, GatewayOrderResult
from shared.exceptions.errors import ExternalServiceError

_VALID_STATUSES = ("created", "submitted", "uncertain", "not_found")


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


class WebhookSalesOrderGateway:
    """External ERP gateway dispatching signed JSON webhooks to a configured endpoint.

    Contract (documented for integrators):
    - ``create_sales_order`` POSTs the normalized order payload to ``url`` and expects a
      JSON body ``{"status": "created|submitted", "external_reference": "..."}``.
    - ``get_sales_order_status`` GETs ``url/{external_id}`` and expects the same shape;
      a missing order is reported as ``{"status": "not_found"}``.
    - Requests carry ``X-OrderDesk-Idempotency-Key`` and, when a secret is configured,
      an ``X-OrderDesk-Signature`` HMAC-SHA256 signature over the raw request body.
    """

    def __init__(
        self,
        *,
        url: str,
        secret: str = "",
        timeout_seconds: float = 10.0,
        client: httpx.Client | None = None,
    ) -> None:
        if not url.strip():
            raise ExternalServiceError(
                code="SALES_ORDER_GATEWAY_NOT_CONFIGURED",
                message="SALES_ORDER_WEBHOOK_URL must be configured for webhook gateway mode",
                status_code=503,
            )
        self._url = url.strip()
        self._secret = secret
        self._timeout = timeout_seconds
        self._client = client

    def create_sales_order(self, payload: GatewayOrderPayload) -> GatewayOrderResult:
        """Submit the sales order to the external ERP and normalize its response."""
        body = {
            "order_number": payload.order_number,
            "idempotency_key": payload.idempotency_key,
            "customer_id": payload.customer_id,
            "currency": payload.currency,
            "total_amount": str(payload.total_amount),
            "items": payload.items,
        }
        raw = json.dumps(body, sort_keys=True, default=str).encode("utf-8")
        headers = self._headers(raw=raw, idempotency_key=payload.idempotency_key)
        response = self._request("POST", self._url, content=raw, headers=headers)
        data = self._parse_json(response)
        status = self._normalize_status(data.get("status"))
        external_reference = data.get("external_reference") or data.get("order_number")
        return GatewayOrderResult(
            status=status,
            external_reference=str(external_reference) if external_reference else None,
        )

    def get_sales_order_status(self, external_id: str) -> GatewayOrderResult:
        """Query the external ERP for the current state of an uncertain sales order."""
        url = f"{self._url}/{quote(external_id, safe='')}"
        headers = self._headers(raw=b"", idempotency_key="")
        response = self._request("GET", url, content=None, headers=headers)
        data = self._parse_json(response)
        status = self._normalize_status(data.get("status"))
        external_reference = (
            data.get("external_reference") or data.get("order_number") or external_id
        )
        return GatewayOrderResult(
            status=status,
            external_reference=str(external_reference),
        )

    def _headers(self, *, raw: bytes, idempotency_key: str) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if idempotency_key:
            headers["X-OrderDesk-Idempotency-Key"] = idempotency_key
        if self._secret:
            digest = hmac.new(self._secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
            headers["X-OrderDesk-Signature"] = f"sha256={digest}"
        return headers

    def _request(
        self,
        method: str,
        url: str,
        *,
        content: bytes | None,
        headers: dict[str, str],
    ) -> httpx.Response:
        client = self._client or httpx.Client(timeout=self._timeout)
        try:
            response = client.request(
                method,
                url,
                content=content,
                headers=headers,
                timeout=self._timeout,
            )
        except httpx.TimeoutException as exc:
            raise TimeoutError(f"Sales order gateway timed out after {self._timeout}s") from exc
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                code="SALES_ORDER_GATEWAY_UNAVAILABLE",
                message=f"Sales order gateway request failed: {exc}",
                status_code=502,
            ) from exc
        finally:
            if self._client is None:
                client.close()

        if response.status_code >= 400:
            raise ExternalServiceError(
                code="SALES_ORDER_GATEWAY_REJECTED",
                message=(
                    f"Sales order gateway returned HTTP {response.status_code}: "
                    f"{response.text[:200]}"
                ),
                status_code=502,
            )
        return response

    @staticmethod
    def _parse_json(response: httpx.Response) -> dict[str, object]:
        try:
            data = response.json()
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _normalize_status(raw_status: object) -> str:
        status = str(raw_status or "").strip().lower()
        if status in _VALID_STATUSES:
            return status
        if status in ("accepted", "success", "ok", "pending"):
            return "submitted"
        return "submitted"
