"""WhatsApp Cloud API webhook verification and inbound intake endpoints."""

import hmac
import json
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from apps.api.dependencies import (
    get_ai_provider,
    get_sales_order_gateway,
    get_stt_provider,
    get_whatsapp_gateway,
)
from modules.agent.application.ports import AIProvider
from modules.integrations.stt.ports import STTProvider
from modules.integrations.whatsapp.contracts import WhatsAppGateway
from modules.integrations.whatsapp.policy import MessagingPolicy
from modules.messaging.application.services import MessageIntakeService
from modules.orders.application.ports import SalesOrderGateway
from shared.config import Settings, get_settings
from shared.database.session import get_db
from shared.exceptions.errors import AuthenticationError, ValidationAppError
from shared.schemas.api import ApiResponse, ok

router = APIRouter(prefix="/webhooks/whatsapp", tags=["webhooks"])


class WebhookProcessResponse(BaseModel):
    """Response summary returned after processing a WhatsApp webhook callback."""

    processed_messages: int
    deduplicated_messages: int
    status_updates: int
    order_task_ids: list[str]
    ignored_messages: int = 0


@router.get("", response_class=PlainTextResponse)
def verify_whatsapp_webhook(
    settings: Annotated[Settings, Depends(get_settings)],
    hub_mode: Annotated[str | None, Query(alias="hub.mode")] = None,
    hub_verify_token: Annotated[str | None, Query(alias="hub.verify_token")] = None,
    hub_challenge: Annotated[str | None, Query(alias="hub.challenge")] = None,
) -> PlainTextResponse:
    """Respond to Meta WhatsApp webhook subscription challenge."""
    expected = settings.whatsapp_verify_token
    if (
        hub_mode == "subscribe"
        and hub_verify_token is not None
        and expected
        and hmac.compare_digest(hub_verify_token, expected)
    ):
        return PlainTextResponse(content=hub_challenge or "")
    raise AuthenticationError(
        code="INVALID_WEBHOOK_VERIFY_TOKEN",
        message="WhatsApp webhook verify token mismatch",
    )


@router.post("", response_model=ApiResponse[WebhookProcessResponse])
async def receive_whatsapp_webhook(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    whatsapp: Annotated[WhatsAppGateway, Depends(get_whatsapp_gateway)],
    ai_provider: Annotated[AIProvider, Depends(get_ai_provider)],
    sales_order_gateway: Annotated[SalesOrderGateway, Depends(get_sales_order_gateway)],
    stt_provider: Annotated[STTProvider, Depends(get_stt_provider)],
    x_hub_signature_256: Annotated[str | None, Header(alias="X-Hub-Signature-256")] = None,
) -> ApiResponse[WebhookProcessResponse]:
    """Verify Meta signature, persist messages idempotently, and trigger order workflows."""
    raw_body = await request.body()
    whatsapp.verify_signature(raw_body, x_hub_signature_256)

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationAppError(
            code="INVALID_WEBHOOK_PAYLOAD",
            message="Webhook body must be valid JSON",
        ) from exc

    if not isinstance(payload, dict):
        raise ValidationAppError(
            code="INVALID_WEBHOOK_PAYLOAD",
            message="Webhook JSON payload must be an object",
        )

    service = MessageIntakeService(
        db,
        whatsapp=whatsapp,
        ai_provider=ai_provider,
        sales_order_gateway=sales_order_gateway,
        stt_provider=stt_provider,
        inventory_max_age_minutes=settings.inventory_max_age_minutes,
        quotation_validity_hours=settings.quotation_validity_hours,
        auto_approve_max_total=settings.auto_approve_max_total,
        policy=MessagingPolicy.from_settings(settings),
        allow_demo_self_onboarding=settings.app_env.strip().lower() != "production",
    )
    result = service.process_webhook(payload)
    return ok(
        WebhookProcessResponse(
            processed_messages=result.processed_messages,
            deduplicated_messages=result.deduplicated_messages,
            status_updates=result.status_updates,
            order_task_ids=result.order_task_ids,
            ignored_messages=result.ignored_messages,
        )
    )
