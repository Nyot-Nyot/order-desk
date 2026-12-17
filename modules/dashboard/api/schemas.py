"""Pydantic schemas for Dashboard and Demo Booth endpoints."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DashboardSummaryOut(BaseModel):
    """Operational KPI summary metrics."""

    orders_received_today: int
    orders_needing_attention: int
    pending_approvals: int
    auto_processed_orders: int
    sales_orders_created_today: int
    open_conversations: int
    state_counts: dict[str, int]


class ExceptionItemOut(BaseModel):
    """Order task requiring human attention."""

    order_task_id: UUID
    task_number: str
    customer_id: UUID | None
    customer_name: str | None
    workflow_state: str
    validation_status: str
    attention_reason: str | None
    total_amount: Decimal
    updated_at: datetime


class ActivityItemOut(BaseModel):
    """Recent operational audit event."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_task_id: UUID | None
    actor_type: str
    actor_id: str | None
    action: str
    entity_type: str
    entity_id: str
    details: dict[str, object]
    created_at: datetime


class SystemStatusOut(BaseModel):
    """Sanitized operational readiness indicators for dashboard and demo booth."""

    app_env: str
    database: str
    ai_provider: str
    whatsapp_mode: str
    whatsapp_bridge: str
    demo_booth_enabled: bool


class SimulateDemoMessageRequest(BaseModel):
    """Payload for triggering a simulated inbound WhatsApp message from Demo Booth."""

    sender_number: str = Field(default="6281234567890", min_length=6, max_length=32)
    text: str = Field(min_length=1, max_length=2000)


class SimulateDemoMessageOut(BaseModel):
    """Result of processing a simulated inbound WhatsApp demo message."""

    processed_messages: int
    order_task_ids: list[str]
    conversation_id: UUID | None
    reply_texts: list[str]


class DemoResetOut(BaseModel):
    """Summary returned after resetting and re-seeding demo workflow transactions."""

    users: int
    products: int
    customers: int
    order_tasks: int


class WhatsAppLiveOut(BaseModel):
    """Live WhatsApp connection state, QR pairing status, and visitor link."""

    app_env: str
    whatsapp_mode: str
    runtime_override_allowed: bool
    bridge_url: str | None
    has_bridge_secret: bool
    bridge_reachable: bool
    bridge_status: str
    connected: bool
    connected_phone: str | None
    wa_me_url: str | None
    qr_data_url: str | None
    last_error: str | None
    webhook_path: str
    cloud_configured: bool = False
    has_access_token: bool = False
    has_app_secret: bool = False
    phone_number_id: str | None = None


class WhatsAppLiveUpdateRequest(BaseModel):
    """Payload to update runtime WhatsApp mode and bridge URL for live demo."""

    whatsapp_mode: str = Field(pattern="^(mock|web_bridge|cloud)$")
    bridge_url: str | None = Field(default=None, max_length=300)
    bridge_secret: str | None = Field(default=None, max_length=200)
    whatsapp_access_token: str | None = Field(default=None, max_length=2000)
    whatsapp_phone_number_id: str | None = Field(default=None, max_length=100)
    whatsapp_app_secret: str | None = Field(default=None, max_length=500)
    whatsapp_verify_token: str | None = Field(default=None, max_length=200)
