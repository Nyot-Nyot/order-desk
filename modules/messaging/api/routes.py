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
from modules.integrations.whatsapp.factory import build_whatsapp_gateway
from modules.integrations.whatsapp.policy import MessagingPolicy
from modules.integrations.whatsapp.runtime import resolve_whatsapp_settings
from modules.messaging.application.services import MessageIntakeService
from modules.orders.application.ports import SalesOrderGateway
from modules.tenants.application.services import (
    find_tenant_by_phone_number_id,
    get_default_tenant,
    get_whatsapp_config,
)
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
    db: Annotated[Session, Depends(get_db)],
    hub_mode: Annotated[str | None, Query(alias="hub.mode")] = None,
    hub_verify_token: Annotated[str | None, Query(alias="hub.verify_token")] = None,
    hub_challenge: Annotated[str | None, Query(alias="hub.challenge")] = None,
) -> PlainTextResponse:
    """Respond to Meta WhatsApp webhook subscription challenge."""
    if hub_mode == "subscribe" and hub_verify_token:
        expected = settings.whatsapp_verify_token
        if expected and hmac.compare_digest(hub_verify_token, expected):
            return PlainTextResponse(content=hub_challenge or "")
        # Per-tenant verify tokens (Phase 17 self-setup).
        from sqlalchemy import select as _select

        from modules.tenants.infrastructure.models import TenantWhatsAppConfigModel

        tokens = db.scalars(
            _select(TenantWhatsAppConfigModel.whatsapp_verify_token).where(
                TenantWhatsAppConfigModel.whatsapp_verify_token != ""
            )
        ).all()
        if any(hmac.compare_digest(hub_verify_token, str(t)) for t in tokens):
            return PlainTextResponse(content=hub_challenge or "")
    raise AuthenticationError(
        code="INVALID_WEBHOOK_VERIFY_TOKEN",
        message="WhatsApp webhook verify token mismatch",
    )


def _extract_phone_number_id(payload: dict) -> str | None:  # noqa: ANN001
    """Extract Meta ``phone_number_id`` from a webhook payload, if present."""
    try:
        entries = payload.get("entry") or []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            for change in entry.get("changes") or []:
                if not isinstance(change, dict):
                    continue
                value = change.get("value") or {}
                if not isinstance(value, dict):
                    continue
                metadata = value.get("metadata") or {}
                if isinstance(metadata, dict):
                    phone_id = metadata.get("phone_number_id")
                    if phone_id:
                        return str(phone_id)
    except Exception:  # noqa: BLE001 - routing hint only, never fail intake
        return None
    return None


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

    # Route to the tenant that owns this WhatsApp number (default tenant fallback).
    phone_number_id = _extract_phone_number_id(payload)
    tenant = (
        find_tenant_by_phone_number_id(db, phone_number_id) if phone_number_id else None
    ) or get_default_tenant(db)

    gateway = whatsapp
    if get_whatsapp_config(db, tenant.id) is not None:
        gateway = build_whatsapp_gateway(
            resolve_whatsapp_settings(settings, db, tenant_id=tenant.id)
        )
    gateway.verify_signature(raw_body, x_hub_signature_256)

    service = MessageIntakeService(
        db,
        whatsapp=gateway,
        ai_provider=ai_provider,
        sales_order_gateway=sales_order_gateway,
        stt_provider=stt_provider,
        inventory_max_age_minutes=settings.inventory_max_age_minutes,
        quotation_validity_hours=settings.quotation_validity_hours,
        auto_approve_max_total=settings.auto_approve_max_total,
        policy=MessagingPolicy.from_settings(settings),
        allow_demo_self_onboarding=settings.app_env.strip().lower() != "production",
        tenant=tenant,
        nudge_exclude_numbers=settings.whatsapp_nudge_exclude_numbers_list,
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
