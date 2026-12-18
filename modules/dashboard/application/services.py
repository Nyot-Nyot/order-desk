"""Dashboard metrics, exception queue, activity feed, and demo booth service."""

from datetime import UTC, datetime
from decimal import Decimal
from urllib.parse import urlparse
from uuid import UUID, uuid4

from sqlalchemy import delete, func, or_, select, text, true, update
from sqlalchemy.orm import Session

from modules.agent.application.ports import AIProvider
from modules.approvals.infrastructure.models import ApprovalModel
from modules.audit.application.services import AuditService
from modules.audit.domain.enums import ActorType
from modules.audit.infrastructure.models import AuditLogModel
from modules.conversations.infrastructure.models import ConversationModel, MessageModel
from modules.conversations.infrastructure.repositories import ConversationRepository
from modules.customers.domain.rules import normalize_whatsapp_number
from modules.customers.infrastructure.models import CustomerModel
from modules.integrations.whatsapp.adapter import MockWhatsAppGateway
from modules.integrations.whatsapp.bridge import WhatsAppWebBridgeGateway
from modules.integrations.whatsapp.runtime import (
    resolve_whatsapp_settings,
    update_whatsapp_runtime_config,
)
from modules.messaging.application.services import MessageIntakeService
from modules.orders.application.ports import SalesOrderGateway
from modules.orders.domain.rules import WorkflowState
from modules.orders.infrastructure.models import (
    OrderDraftModel,
    OrderItemModel,
    OrderTaskModel,
    SalesOrderItemModel,
    SalesOrderModel,
)
from modules.quotations.infrastructure.models import CustomerConfirmationModel, QuotationModel
from modules.tenants.application.services import tenant_id_filter
from modules.tenants.infrastructure.models import TenantModel
from modules.workflows.infrastructure.models import (
    OutboxEventModel,
    ToolExecutionModel,
    WorkflowEventModel,
)
from scripts.seed_demo import DemoSeedSummary, seed_demo_data
from shared.config import Settings
from shared.exceptions.errors import AuthorizationError, ExternalServiceError, ValidationAppError

_LOCAL_BRIDGE_HOSTS = {"localhost", "127.0.0.1", "::1"}
_DNS_FAILURE_MARKERS = (
    "errno -2",
    "errno -3",
    "name or service not known",
    "temporary failure in name resolution",
    "nodename nor servname",
    "could not resolve",
    "errno 16",
)


def friendly_bridge_error(bridge_url: str, raw_error: str | None) -> str | None:
    """Translate raw bridge connection errors into presenter-friendly Indonesian.

    The booth failure that motivated this mapping: the public (Vercel) backend
    was configured with ``bridge_url=http://localhost:8787`` and surfaced a raw
    ``[Errno 111] Connection refused``. From the presenter's seat that reads as
    a crash; the actionable truth is "that URL points at the cloud host itself,
    not at your laptop — use the public tunnel URL". Tunnel hostnames that no
    longer resolve (NXDOMAIN after a tunnel restart) get an equally explicit
    message instead of a socket errno.
    """
    if not raw_error:
        return None
    host = (urlparse(bridge_url).hostname or "").lower()
    lowered = raw_error.lower()
    if host in _LOCAL_BRIDGE_HOSTS:
        return (
            "URL bridge masih menunjuk ke localhost — alamat itu hanya bisa "
            "dijangkau backend yang berjalan di komputer yang sama. Untuk "
            "dashboard cloud, isi URL Tunnel HTTPS publik (hasil "
            "whatsapp_live.ps1) pada kolom URL Publik Bridge, bukan localhost."
        )
    if any(marker in lowered for marker in _DNS_FAILURE_MARKERS):
        return (
            "Hostname tunnel bridge tidak ter-resolve (tunnel kemungkinan mati "
            "atau URL-nya sudah berganti). Jalankan ulang "
            "scripts/whatsapp_live.ps1, biarkan jendelanya tetap terbuka, lalu "
            "samakan URL Publik Bridge di Settings dengan URL tunnel terbaru."
        )
    return raw_error


ATTENTION_STATES = (
    WorkflowState.HUMAN_REQUIRED.value,
    WorkflowState.WAITING_FOR_CUSTOMER.value,
    WorkflowState.BLOCKED.value,
    WorkflowState.FAILED.value,
)


class DashboardService:
    """Computes operational KPIs, exception queues, and recent audit activity."""

    def __init__(self, db: Session, tenant: TenantModel | None = None) -> None:
        self._db = db
        self._tenant = tenant

    def _tf(self, column):  # noqa: ANN001, ANN202
        """Tenant filter expression, or always-true when unscoped."""
        if self._tenant is None:
            return true()
        return tenant_id_filter(column, self._tenant)

    def get_summary(self) -> dict[str, object]:
        """Return overview metrics for TDD 11.8 GET /dashboard/summary."""
        today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        today_start_naive = today_start.replace(tzinfo=None)

        orders_received_today = int(
            self._db.scalar(
                select(func.count(OrderTaskModel.id)).where(
                    or_(
                        OrderTaskModel.created_at >= today_start,
                        OrderTaskModel.created_at >= today_start_naive,
                    ),
                    self._tf(OrderTaskModel.tenant_id),
                )
            )
            or 0
        )

        orders_needing_attention = int(
            self._db.scalar(
                select(func.count(OrderTaskModel.id)).where(
                    or_(
                        OrderTaskModel.requires_attention.is_(True),
                        OrderTaskModel.workflow_state.in_(ATTENTION_STATES),
                    ),
                    self._tf(OrderTaskModel.tenant_id),
                )
            )
            or 0
        )

        pending_approvals = int(
            self._db.scalar(
                select(func.count(ApprovalModel.id)).where(
                    ApprovalModel.status == "pending",
                    self._tf(ApprovalModel.tenant_id),
                )
            )
            or 0
        )

        auto_processed_orders = int(
            self._db.scalar(
                select(func.count(OrderTaskModel.id)).where(
                    OrderTaskModel.workflow_state == WorkflowState.COMPLETED.value,
                    OrderTaskModel.requires_attention.is_(False),
                    self._tf(OrderTaskModel.tenant_id),
                )
            )
            or 0
        )

        sales_orders_created_today = int(
            self._db.scalar(
                select(func.count(SalesOrderModel.id)).where(
                    or_(
                        SalesOrderModel.created_at >= today_start,
                        SalesOrderModel.created_at >= today_start_naive,
                    ),
                    self._tf(SalesOrderModel.tenant_id),
                )
            )
            or 0
        )

        open_conversations = int(
            self._db.scalar(
                select(func.count(ConversationModel.id)).where(
                    ConversationModel.status.in_(("open", "human_takeover", "waiting_customer")),
                    self._tf(ConversationModel.tenant_id),
                )
            )
            or 0
        )

        state_rows = self._db.execute(
            select(OrderTaskModel.workflow_state, func.count(OrderTaskModel.id))
            .where(self._tf(OrderTaskModel.tenant_id))
            .group_by(OrderTaskModel.workflow_state)
        ).all()
        state_counts = {str(state): int(cnt) for state, cnt in state_rows}

        return {
            "orders_received_today": orders_received_today,
            "orders_needing_attention": orders_needing_attention,
            "pending_approvals": pending_approvals,
            "auto_processed_orders": auto_processed_orders,
            "sales_orders_created_today": sales_orders_created_today,
            "open_conversations": open_conversations,
            "state_counts": state_counts,
        }

    def list_exceptions(
        self, *, limit: int = 50, offset: int = 0
    ) -> tuple[list[dict[str, object]], int]:
        """Return order tasks requiring human review or clarification."""
        condition = or_(
            OrderTaskModel.requires_attention.is_(True),
            OrderTaskModel.workflow_state.in_(ATTENTION_STATES),
        )
        tenant_condition = self._tf(OrderTaskModel.tenant_id)
        total = int(
            self._db.scalar(
                select(func.count(OrderTaskModel.id)).where(condition, tenant_condition)
            )
            or 0
        )
        rows = list(
            self._db.scalars(
                select(OrderTaskModel)
                .where(condition, tenant_condition)
                .order_by(OrderTaskModel.updated_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        items: list[dict[str, object]] = []
        for task in rows:
            customer_name: str | None = None
            if task.customer_id is not None:
                customer_name = self._db.scalar(
                    select(CustomerModel.name).where(CustomerModel.id == task.customer_id)
                )
            draft_total = self._db.scalar(
                select(OrderDraftModel.total_amount).where(OrderDraftModel.order_task_id == task.id)
            )
            items.append(
                {
                    "order_task_id": task.id,
                    "task_number": task.task_number,
                    "customer_id": task.customer_id,
                    "customer_name": customer_name,
                    "workflow_state": task.workflow_state,
                    "validation_status": task.validation_status,
                    "attention_reason": task.attention_reason,
                    "total_amount": draft_total if draft_total is not None else Decimal("0.00"),
                    "updated_at": task.updated_at,
                }
            )
        return items, total

    def list_activity(self, *, limit: int = 50, offset: int = 0) -> tuple[list[AuditLogModel], int]:
        """Return recent audit activity logs for the operations overview feed."""
        total = int(
            self._db.scalar(
                select(func.count(AuditLogModel.id)).where(self._tf(AuditLogModel.tenant_id))
            )
            or 0
        )
        rows = list(
            self._db.scalars(
                select(AuditLogModel)
                .where(self._tf(AuditLogModel.tenant_id))
                .order_by(AuditLogModel.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_system_status(self, settings: Settings) -> dict[str, object]:
        """Return sanitized system health and demo mode indicators."""
        db_status = "ok"
        try:
            self._db.execute(text("SELECT 1"))
        except Exception:  # pragma: no cover - defensive runtime check
            db_status = "error"

        effective = resolve_whatsapp_settings(
            settings, self._db, tenant_id=self._tenant.id if self._tenant else None
        )
        wa_mode = effective.whatsapp_mode.strip().lower()
        bridge_status = "simulated"
        if wa_mode == "cloud":
            bridge_status = "configured"
        elif wa_mode == "web_bridge":
            health = WhatsAppWebBridgeGateway(effective).get_health()
            if health["connected"]:
                bridge_status = "online"
            elif health["reachable"]:
                bridge_status = str(health["status"] or "starting")
            else:
                bridge_status = "offline"

        return {
            "app_env": effective.app_env,
            "database": db_status,
            "ai_provider": effective.ai_provider,
            "whatsapp_mode": effective.whatsapp_mode,
            "whatsapp_bridge": bridge_status,
            "demo_booth_enabled": effective.app_env.strip().lower() != "production",
        }

    def get_whatsapp_live_status(
        self,
        settings: Settings,
        *,
        include_qr: bool = False,
    ) -> dict[str, object]:
        """Return detailed WhatsApp transport status, QR pairing data, and visitor wa.me link."""
        effective = resolve_whatsapp_settings(
            settings, self._db, tenant_id=self._tenant.id if self._tenant else None
        )
        wa_mode = effective.whatsapp_mode.strip().lower()
        is_demo = settings.app_env.strip().lower() != "production"
        has_secret = bool(effective.whatsapp_bridge_secret or effective.whatsapp_app_secret)
        exposed_url = (
            effective.whatsapp_bridge_url.rstrip("/")
            if is_demo and effective.whatsapp_bridge_url.strip()
            else None
        )

        bridge_reachable = False
        bridge_status = "simulated"
        connected = False
        connected_phone: str | None = None
        wa_me_url: str | None = None
        qr_data_url: str | None = None
        last_error: str | None = None

        cloud_configured = bool(
            effective.whatsapp_access_token and effective.whatsapp_phone_number_id
        )
        if wa_mode == "cloud":
            bridge_status = "cloud_configured" if cloud_configured else "offline"
            connected = cloud_configured
        elif wa_mode == "web_bridge":
            if not effective.whatsapp_bridge_url.strip():
                bridge_status = "offline"
                last_error = "URL bridge belum diisi."
            else:
                gateway = WhatsAppWebBridgeGateway(effective)
                health = gateway.get_health()
                bridge_reachable = bool(health["reachable"])
                connected = bool(health["connected"])
                fallback_status = "online" if bridge_reachable else "offline"
                bridge_status = str(health["status"] or fallback_status)
                last_error = str(health["last_error"]) if health.get("last_error") else None
                if not bridge_reachable and last_error:
                    last_error = friendly_bridge_error(effective.whatsapp_bridge_url, last_error)
                raw_phone = str(health.get("phone") or "").strip()
                digits = "".join(ch for ch in raw_phone if ch.isdigit())
                if digits:
                    connected_phone = f"+{digits}"
                    wa_me_url = f"https://wa.me/{digits}"
                if include_qr and bridge_reachable and not connected and health.get("has_qr"):
                    try:
                        qr_data = gateway.get_qr()
                        raw_qr_url = qr_data.get("data_url")
                        qr_data_url = str(raw_qr_url) if raw_qr_url else None
                    except ExternalServiceError as exc:
                        last_error = exc.message

        return {
            "app_env": settings.app_env,
            "whatsapp_mode": effective.whatsapp_mode,
            "runtime_override_allowed": is_demo,
            "bridge_url": exposed_url,
            "has_bridge_secret": has_secret,
            "bridge_reachable": bridge_reachable,
            "bridge_status": bridge_status,
            "connected": connected,
            "connected_phone": connected_phone,
            "wa_me_url": wa_me_url,
            "qr_data_url": qr_data_url,
            "last_error": last_error,
            "webhook_path": f"{settings.api_v1_prefix}/webhooks/whatsapp",
            "cloud_configured": cloud_configured if wa_mode == "cloud" else False,
            "has_access_token": bool(effective.whatsapp_access_token),
            "has_app_secret": bool(effective.whatsapp_app_secret),
            "phone_number_id": effective.whatsapp_phone_number_id or None,
        }

    def update_whatsapp_live_config(
        self,
        *,
        settings: Settings,
        actor_id: UUID,
        whatsapp_mode: str,
        bridge_url: str | None,
        bridge_secret: str | None,
        whatsapp_access_token: str | None = None,
        whatsapp_phone_number_id: str | None = None,
        whatsapp_app_secret: str | None = None,
        whatsapp_verify_token: str | None = None,
    ) -> dict[str, object]:
        """Update non-production runtime WhatsApp transport settings and inspect live bridge."""
        update_whatsapp_runtime_config(
            self._db,
            settings=settings,
            actor_id=actor_id,
            whatsapp_mode=whatsapp_mode,
            bridge_url=bridge_url,
            bridge_secret=bridge_secret,
            whatsapp_access_token=whatsapp_access_token,
            whatsapp_phone_number_id=whatsapp_phone_number_id,
            whatsapp_app_secret=whatsapp_app_secret,
            whatsapp_verify_token=whatsapp_verify_token,
            tenant_id=self._tenant.id if self._tenant is not None else None,
        )
        return self.get_whatsapp_live_status(settings, include_qr=True)

    def relink_whatsapp_bridge(
        self,
        *,
        settings: Settings,
        actor_id: UUID,
    ) -> dict[str, object]:
        """Clear linked phone session on the configured demo bridge to show a fresh QR code."""
        if settings.app_env.strip().lower() == "production":
            raise AuthorizationError(
                code="DEMO_DISABLED_IN_PRODUCTION",
                message="Relink bridge WhatsApp dinonaktifkan pada environment production",
            )
        effective = resolve_whatsapp_settings(
            settings, self._db, tenant_id=self._tenant.id if self._tenant else None
        )
        if effective.whatsapp_mode.strip().lower() != "web_bridge":
            raise ValidationAppError(
                code="WHATSAPP_BRIDGE_NOT_ACTIVE",
                message="Aktifkan mode web_bridge terlebih dahulu sebelum relink QR.",
            )
        WhatsAppWebBridgeGateway(effective).relink()
        AuditService(self._db).record(
            actor_type=ActorType.USER,
            actor_id=str(actor_id),
            action="dashboard.whatsapp_bridge_relinked",
            entity_type="integration",
            entity_id="whatsapp_live",
            details={"bridge_url": effective.whatsapp_bridge_url},
        )
        self._db.commit()
        return self.get_whatsapp_live_status(settings, include_qr=True)

    def simulate_whatsapp_message(
        self,
        *,
        sender_number: str,
        text_body: str,
        settings: Settings,
        ai_provider: AIProvider,
        sales_order_gateway: SalesOrderGateway,
        actor_id: UUID,
    ) -> dict[str, object]:
        """Simulate an inbound WhatsApp message safely through MessageIntakeService."""
        if settings.app_env.strip().lower() == "production":
            raise AuthorizationError(
                code="DEMO_DISABLED_IN_PRODUCTION",
                message="Demo simulator is disabled in production environments",
            )

        try:
            normalized_sender = normalize_whatsapp_number(sender_number)
        except ValidationAppError:
            normalized_sender = sender_number.strip()

        digits = normalized_sender.lstrip("+")
        mock_wa = MockWhatsAppGateway()
        intake = MessageIntakeService(
            self._db,
            whatsapp=mock_wa,
            ai_provider=ai_provider,
            sales_order_gateway=sales_order_gateway,
            inventory_max_age_minutes=settings.inventory_max_age_minutes,
            quotation_validity_hours=settings.quotation_validity_hours,
            auto_approve_max_total=settings.auto_approve_max_total,
            allow_demo_self_onboarding=settings.app_env.strip().lower() != "production",
            tenant=self._tenant,
            nudge_exclude_numbers=settings.whatsapp_nudge_exclude_numbers_list,
        )
        payload: dict[str, object] = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "demo-booth",
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "messaging_product": "whatsapp",
                                "messages": [
                                    {
                                        "id": f"wamid.booth.{uuid4().hex[:12]}",
                                        "from": digits,
                                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                                        "type": "text",
                                        "text": {"body": text_body.strip()},
                                    }
                                ],
                            },
                        }
                    ],
                }
            ],
        }
        result = intake.process_webhook(payload)
        conv = ConversationRepository(self._db, tenant=self._tenant).get_by_thread(
            channel="whatsapp",
            external_thread_id=normalized_sender,
        )
        AuditService(self._db).record(
            actor_type=ActorType.USER,
            actor_id=str(actor_id),
            action="demo.message_simulated",
            entity_type="conversation",
            entity_id=str(conv.id) if conv is not None else normalized_sender,
            tenant_id=self._tenant.id if self._tenant is not None else None,
            details={"sender": normalized_sender, "text": text_body.strip()[:120]},
        )
        self._db.commit()
        return {
            "processed_messages": result.processed_messages,
            "order_task_ids": result.order_task_ids,
            "conversation_id": conv.id if conv is not None else None,
            "reply_texts": [str(item.get("text") or "") for item in mock_wa.store.sent_messages],
        }

    def reset_demo_transactions(
        self,
        *,
        settings: Settings,
        actor_id: UUID,
    ) -> dict[str, int]:
        """Clear transactional demo rows while preserving master data and re-seeding."""
        if settings.app_env.strip().lower() == "production":
            raise AuthorizationError(
                code="DEMO_DISABLED_IN_PRODUCTION",
                message="Demo reset is disabled in production environments",
            )

        # Tenant-scoped reset: a store owner may only clear their own
        # transactions; other tenants' data (and the demo dataset) stay intact.
        from modules.tenants.application.services import is_default_tenant

        order_task_scope = select(OrderTaskModel.id).where(self._tf(OrderTaskModel.tenant_id))
        quotation_scope = select(QuotationModel.id).where(self._tf(QuotationModel.tenant_id))
        sales_order_scope = select(SalesOrderModel.id).where(self._tf(SalesOrderModel.tenant_id))
        order_draft_scope = select(OrderDraftModel.id).where(
            OrderDraftModel.order_task_id.in_(order_task_scope)
        )

        # Detach optional FK before deleting order_tasks; preserve append-only audit history.
        self._db.execute(
            update(AuditLogModel)
            .where(self._tf(AuditLogModel.tenant_id))
            .values(order_task_id=None)
        )
        for model, condition in (
            (SalesOrderItemModel, SalesOrderItemModel.sales_order_id.in_(sales_order_scope)),
            (SalesOrderModel, self._tf(SalesOrderModel.tenant_id)),
            (ApprovalModel, self._tf(ApprovalModel.tenant_id)),
            (
                CustomerConfirmationModel,
                CustomerConfirmationModel.quotation_id.in_(quotation_scope),
            ),
            (QuotationModel, self._tf(QuotationModel.tenant_id)),
            (MessageModel, self._tf(MessageModel.tenant_id)),
            (ConversationModel, self._tf(ConversationModel.tenant_id)),
            (OutboxEventModel, OutboxEventModel.order_task_id.in_(order_task_scope)),
            (ToolExecutionModel, ToolExecutionModel.order_task_id.in_(order_task_scope)),
            (WorkflowEventModel, WorkflowEventModel.order_task_id.in_(order_task_scope)),
            (OrderItemModel, OrderItemModel.order_draft_id.in_(order_draft_scope)),
            (OrderDraftModel, OrderDraftModel.order_task_id.in_(order_task_scope)),
            (OrderTaskModel, self._tf(OrderTaskModel.tenant_id)),
        ):
            self._db.execute(delete(model).where(condition))
        self._db.commit()

        # The seeded demo dataset belongs to the default tenant only.
        if self._tenant is None or is_default_tenant(self._tenant):
            summary = seed_demo_data(self._db)
        else:
            summary = DemoSeedSummary(
                users=0,
                products=0,
                customers=0,
                price_lists=0,
                unit_conversions=0,
                inventory_records=0,
                order_tasks=0,
            )
        AuditService(self._db).record(
            actor_type=ActorType.USER,
            actor_id=str(actor_id),
            action="demo.reset_completed",
            entity_type="system",
            entity_id="demo_dataset",
            tenant_id=self._tenant.id if self._tenant is not None else None,
            details={"order_tasks": summary.order_tasks},
        )
        self._db.commit()
        return {
            "users": summary.users,
            "products": summary.products,
            "customers": summary.customers,
            "order_tasks": summary.order_tasks,
        }
