"""Inbound WhatsApp message intake, deduplication, and workflow orchestration."""

import re
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.agent.application.ports import AIProvider
from modules.agent.application.services import OrderInterpretationService
from modules.agent.domain.schemas import AgentContext, MessageIntent
from modules.audit.application.services import AuditService
from modules.audit.domain.enums import ActorType
from modules.conversations.infrastructure.models import ConversationModel, MessageModel
from modules.conversations.infrastructure.repositories import ConversationRepository
from modules.customers.application.services import CustomerService
from modules.customers.domain.rules import CustomerLookupStatus, normalize_whatsapp_number
from modules.customers.infrastructure.models import CustomerModel
from modules.integrations.stt.ports import STTProvider
from modules.integrations.whatsapp.contracts import (
    InternalMessageContract,
    OutboundSendResult,
    WhatsAppGateway,
)
from modules.integrations.whatsapp.policy import MessagingPolicy
from modules.messaging.application.store_questions import StoreQuestionService
from modules.messaging.domain.customer_formatter import (
    format_ambiguous_order_nudge_message,
    format_approval_pending_message,
    format_clarification_retry_message,
    format_delivery_confirmed_message,
    format_delivery_status_message,
    format_inquiry_guidance_message,
    format_no_active_quotation_message,
    format_onboarding_followup_message,
    format_quotation_whatsapp_message,
    format_sales_order_confirmed_message,
    format_unknown_customer_message,
)
from modules.orders.application.ports import SalesOrderGateway
from modules.orders.application.sales_orders import SalesOrderService
from modules.orders.application.services import OrderDraftService
from modules.orders.domain.rules import ValidationStatus, WorkflowState
from modules.orders.infrastructure.models import OrderTaskModel, SalesOrderModel
from modules.products.application.services import ProductService
from modules.quotations.application.services import QuotationService
from modules.quotations.domain.enums import ConfirmationDecision, QuotationStatus
from modules.quotations.infrastructure.repositories import QuotationRepository
from modules.tenants.infrastructure.models import TenantModel
from modules.workflows.application.services import WorkflowService
from shared.database.base import utc_now
from shared.exceptions.errors import ConflictError, ExternalServiceError, ValidationAppError

_ORDER_HINT_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:karung|dus|sak|kg|pcs|buah|botol|karton|box|pack|liter|l)\b",
    re.IGNORECASE,
)
_NON_STORE_REPLIES = frozenset(
    {"halo", "hai", "hi", "ok", "oke", "ya", "tidak", "setuju", "batal", "tes", "test"}
)


_ORDER_TAIL_RE = re.compile(
    r"\b(?:pesan|order|mau beli|beli)\b"
    r"|\b\d+(?:[.,]\d+)?\s*(?:karung|dus|sak|kg|pcs|buah|botol|karton|box|pack|liter|l)\b",
    re.IGNORECASE,
)


def _extract_order_tail(text: str) -> str | None:
    """Return the order details from lines after a store-name line, if any."""
    lines = [ln.strip(" -–*,") for ln in text.strip().splitlines() if ln.strip(" -–*,")]
    if len(lines) < 2:
        return None
    rest = "\n".join(lines[1:])
    return rest if _ORDER_TAIL_RE.search(rest) else None


def _parse_demo_onboarding_reply(text: str) -> tuple[str, str | None, str | None] | None:
    """Extract (store_name, delivery_address, order_text) from an onboarding reply.

    Accepts "nama toko: X" / "alamat: Y" patterns, a bare store-name line, and
    the common combined reply ``store name\\norder details`` — order lines are
    returned as ``order_text`` so intake can register the store and immediately
    reprocess the order in one step (real visitors answer with both at once).
    """
    cleaned = text.strip()
    if not cleaned or len(cleaned) > 220:
        return None
    if cleaned.lower().strip("!.?, ") in _NON_STORE_REPLIES:
        return None

    store_match = re.search(
        r"(?:nama\s*(?:toko|perusahaan|outlet|pemesan)?|toko)\s*[:=-]\s*([^\n;]+)",
        cleaned,
        re.IGNORECASE,
    )
    addr_match = re.search(
        r"alamat(?:\s*pengiriman)?\s*[:=-]\s*([^\n]+)",
        cleaned,
        re.IGNORECASE,
    )
    address = addr_match.group(1).strip(" -–,;") if addr_match else None

    if store_match:
        raw_store = store_match.group(1)
        if not addr_match and "alamat" in raw_store.lower():
            raw_store = re.split(r",?\s*alamat\b", raw_store, flags=re.IGNORECASE)[0]
        store_name = raw_store.strip(" -–*,;")
        if len(store_name) < 2 or len(store_name) > 120:
            return None
        return store_name, (address[:200] if address else None), None

    lines = [ln.strip(" -–*,") for ln in cleaned.splitlines() if ln.strip(" -–*,")]
    if not lines:
        return None
    first = lines[0]
    if len(first) < 2 or len(first) > 120:
        return None
    if _ORDER_HINT_RE.search(first) or re.search(
        r"\b(?:pesan|order|mau beli|beli)\b", first, re.IGNORECASE
    ):
        # The reply leads with an order, not a store name.
        return None

    rest = lines[1:]
    if rest:
        rest_text = "\n".join(rest)
        if _ORDER_HINT_RE.search(rest_text) or re.search(
            r"\b(?:pesan|order|mau beli|beli)\b", rest_text, re.IGNORECASE
        ):
            return first, None, rest_text
        if address is None:
            address = ", ".join(rest)

    return first, (address[:200] if address else None), None


_ORDER_VERB_RE = re.compile(
    r"\b(pesan|order|beli|kirim|tambah|minta|stok|harga)\b",
    re.IGNORECASE,
)
# WhatsApp group/broadcast/channel thread suffixes. The bridge already filters
# these out; this is the backend-side defensive guard so group chatter can
# never create conversations or trigger agent replies.
_GROUP_THREAD_SUFFIXES = ("@g.us", "@broadcast", "@newsletter")
# Minimum AI confidence required before a brand-new conversation engages the
# order pipeline. Below this the message is treated as personal chatter.
_MIN_ORDER_CONFIDENCE = 0.5


def _is_group_thread(sender: str | None) -> bool:
    """Whether an inbound sender identifies a group/broadcast/channel thread."""
    lowered = (sender or "").strip().lower()
    return any(lowered.endswith(suffix) for suffix in _GROUP_THREAD_SUFFIXES)


_REGISTRATION_HINT_RE = re.compile(
    r"\b(nama\s*(toko|perusahaan|outlet|pemesan)|toko|perusahaan|alamat)\s*[:=-]",
    re.IGNORECASE,
)
_ORDER_ACTION_RE = re.compile(r"\b(?:pesan|order|beli|kirim|tambah)\b", re.IGNORECASE)


def _looks_like_order_intent(text: str) -> bool:
    """Decide whether a brand-new conversation should engage the order pipeline.

    Random/personal chatter landing on a paired demo number (e.g. a presenter's
    personal WhatsApp used for booth testing) must be silently ignored instead
    of being turned into order drafts and auto-replies — the mock interpreter
    otherwise treats any short phrase as a product-like item. Continuation
    messages on active tasks never reach this gate. A message engages the
    pipeline when it carries a quantity+unit, an order verb (incl. stock/price
    inquiries), or an explicit store-registration pattern.
    """
    cleaned = text.strip()
    if not cleaned:
        return False
    if _ORDER_HINT_RE.search(cleaned) or _ORDER_VERB_RE.search(cleaned):
        return True
    return _REGISTRATION_HINT_RE.search(cleaned) is not None


@dataclass(frozen=True, slots=True)
class WebhookProcessResult:
    """Summary of webhook message and status callback processing."""

    processed_messages: int
    deduplicated_messages: int
    status_updates: int
    order_task_ids: list[str]
    ignored_messages: int = 0


class MessageIntakeService:
    """Persists incoming WhatsApp events and routes them into durable workflows."""

    def __init__(
        self,
        db: Session,
        *,
        whatsapp: WhatsAppGateway,
        ai_provider: AIProvider,
        sales_order_gateway: SalesOrderGateway | None = None,
        stt_provider: STTProvider | None = None,
        inventory_max_age_minutes: int = 1440,
        quotation_validity_hours: int = 48,
        auto_approve_max_total: Decimal = Decimal("5000000.00"),
        policy: MessagingPolicy | None = None,
        allow_demo_self_onboarding: bool = False,
        tenant: TenantModel | None = None,
        nudge_exclude_numbers: list[str] | None = None,
    ) -> None:
        self._db = db
        self._tenant = tenant
        self._whatsapp = whatsapp
        self._ai = ai_provider
        self._stt = stt_provider
        self._conv_repo = ConversationRepository(db, tenant=tenant)
        self._customers = CustomerService(db, tenant=tenant)
        self._products_service = ProductService(db, tenant=tenant)
        self._store_questions = StoreQuestionService(db, self._products_service, tenant=tenant)
        self._orders = OrderDraftService(
            db,
            customers=self._customers,
            inventory_max_age_minutes=inventory_max_age_minutes,
            tenant=tenant,
        )
        self._qt_repo = QuotationRepository(db, tenant=tenant)
        self._quotations = QuotationService(
            db,
            repo=self._qt_repo,
            orders=self._orders,
        )
        self._workflows = WorkflowService(
            db,
            ai_provider=ai_provider,
            orders=self._orders,
            customers=self._customers,
            inventory_max_age_minutes=inventory_max_age_minutes,
        )
        self._interpreter = OrderInterpretationService(
            db,
            ai_provider=ai_provider,
            customers=self._customers,
            orders=self._orders,
            inventory_max_age_minutes=inventory_max_age_minutes,
        )
        self._sales_orders = SalesOrderService(
            db,
            gateway=sales_order_gateway,
            orders=self._orders,
            quotations=self._qt_repo,
            customers=self._customers,
            workflows=self._workflows,
        )
        self._qt_validity_hours = quotation_validity_hours
        self._auto_approve_max_total = auto_approve_max_total
        self._policy = policy or MessagingPolicy()
        self._allow_demo_self_onboarding = allow_demo_self_onboarding
        self._nudge_exclude_digits = self._normalized_number_set(nudge_exclude_numbers)

    @staticmethod
    def _normalized_number_set(numbers: list[str] | None) -> set[str]:
        """Digit-only canonical form of a list of phone numbers (ID-aware)."""
        result: set[str] = set()
        for number in numbers or []:
            cleaned = number.strip()
            if not cleaned:
                continue
            try:
                result.add(normalize_whatsapp_number(cleaned).lstrip("+"))
            except ValidationAppError:
                result.add("".join(ch for ch in cleaned if ch.isdigit()))
        return result

    def process_webhook(self, payload: dict[str, object]) -> WebhookProcessResult:
        """Process incoming Meta WhatsApp webhook messages and delivery statuses."""
        inbound_msgs, status_events = self._whatsapp.parse_webhook(payload)
        status_updates = 0
        for st in status_events:
            msg_row = self._conv_repo.get_message_by_external_id(st.external_message_id)
            if msg_row is not None:
                msg_row.delivery_status = st.status
                if st.error_message:
                    msg_row.error_message = st.error_message
                status_updates += 1
        if status_updates:
            self._db.commit()

        processed = 0
        deduplicated = 0
        ignored = 0
        task_ids: list[str] = []

        for msg in inbound_msgs:
            if self._conv_repo.get_message_by_external_id(msg.external_id) is not None:
                deduplicated += 1
                continue
            if _is_group_thread(msg.sender):
                # Group/broadcast chatter is never the agent's responsibility.
                ignored += 1
                continue
            if not self._policy.is_allowed(msg.sender):
                # Demo safety net: persist but never act on unknown senders.
                ignored += 1
                continue
            task_id = self._handle_single_inbound(msg)
            processed += 1
            if task_id is not None:
                task_ids.append(task_id)

        return WebhookProcessResult(
            processed_messages=processed,
            deduplicated_messages=deduplicated,
            status_updates=status_updates,
            order_task_ids=task_ids,
            ignored_messages=ignored,
        )

    def _handle_single_inbound(self, msg: InternalMessageContract) -> str | None:
        try:
            normalized_sender = normalize_whatsapp_number(msg.sender)
        except ValidationAppError:
            normalized_sender = msg.sender

        customer_id = None
        lookup = self._customers.identify_by_whatsapp(normalized_sender)
        if lookup.status == CustomerLookupStatus.FOUND and lookup.customer is not None:
            customer_id = lookup.customer.id

        conv = self._conv_repo.get_by_thread(
            channel=msg.channel,
            external_thread_id=normalized_sender,
            tenant_id=self._tenant.id if self._tenant is not None else None,
        )
        if conv is None:
            conv = self._conv_repo.create_conversation(
                ConversationModel(
                    tenant_id=self._tenant.id if self._tenant is not None else None,
                    customer_id=customer_id,
                    channel=msg.channel,
                    external_thread_id=normalized_sender,
                    status="open",
                    unread_count=1,
                    last_message_at=msg.received_at,
                )
            )
        else:
            if conv.customer_id is None and customer_id is not None:
                conv.customer_id = customer_id
            conv.unread_count += 1
            conv.last_message_at = msg.received_at

        # Persist inbound message BEFORE workflow interpretation (FR-MSG-01)
        is_processable = msg.message_type in ("text", "interactive", "audio")
        inbound_row = self._conv_repo.add_message(
            MessageModel(
                tenant_id=conv.tenant_id,
                conversation_id=conv.id,
                external_message_id=msg.external_id,
                direction="inbound",
                sender_type="customer",
                sender_id=normalized_sender,
                message_type=msg.message_type,
                content=msg.content,
                delivery_status="received" if is_processable else "unsupported",
                received_at=msg.received_at,
            )
        )
        self._db.commit()

        if conv.status == "human_takeover":
            return None

        active_task = self._conv_repo.find_active_order_task(conv.id)

        if msg.message_type == "audio":
            transcript = self._transcribe_audio(
                msg=msg,
                inbound_row=inbound_row,
                recipient=normalized_sender,
                reply_on_failure=active_task is not None,
            )
            if not transcript:
                return None
            text = transcript
        elif not is_processable:
            if active_task is None:
                # Stickers/photos/etc. from casual chats on a paired number
                # get no bot reply unless an order conversation is active.
                return None
            self._send_agent_reply(
                conv=conv,
                recipient=normalized_sender,
                text=(
                    "Maaf, saat ini kami hanya memproses pesan teks. "
                    "Silakan kirim detail pesanan Anda melalui teks."
                ),
                order_task_id=None,
            )
            return None
        else:
            text = str(msg.content.get("text") or "").strip()

        if not text:
            return None

        store_question = self._store_questions.is_store_inquiry(text)
        order_action = bool(_ORDER_ACTION_RE.search(text))
        order_like = _looks_like_order_intent(text)
        is_store_question = store_question and (
            not order_action or not _ORDER_HINT_RE.search(text)
        )

        if active_task is not None:
            if is_store_question:
                # A store question (catalog/price/stock/help) must be answered
                # with real data even while an order clarification is pending;
                # keep the waiting draft untouched so the customer can resume.
                self._send_agent_reply(
                    conv=conv,
                    recipient=normalized_sender,
                    text=self._store_questions.answer(text) or format_inquiry_guidance_message(),
                    order_task_id=None,
                )
                return str(active_task.id)
            return self._route_to_active_task(
                conv=conv,
                inbound_row=inbound_row,
                task=active_task,
                sender=normalized_sender,
                text=text,
                external_id=msg.external_id,
            )

        if (
            self._allow_demo_self_onboarding
            and conv.customer_id is None
            and conv.status == "waiting_customer"
        ):
            parsed = self._parse_onboarding_reply(text)
            if parsed is not None:
                store_name, delivery_address, order_text = parsed
                return self._onboard_and_reprocess(
                    conv=conv,
                    sender=normalized_sender,
                    store_name=store_name,
                    delivery_address=delivery_address,
                    trigger_message_id=inbound_row.id,
                    trigger_message=inbound_row,
                    order_text=order_text,
                    reprocess_last_order=True,
                )

        # Lifecycle after a sales order exists: delivery questions and receipt
        # confirmations are answered here, before the order-intent gate.
        if self._handle_post_order_message(
            conv=conv,
            sender=normalized_sender,
            text=text,
        ):
            return None

        if is_store_question:
            # Store-related question (catalog list, price, stock, discount):
            # answer directly from real records without an AI classification call.
            self._send_agent_reply(
                conv=conv,
                recipient=normalized_sender,
                text=self._store_questions.answer(text) or format_inquiry_guidance_message(),
                order_task_id=None,
            )
            return None

        if not order_like and not store_question:
            # Random/personal chatter with no active order: stay silent.
            # No reply, no draft, no onboarding prompt.
            return None

        # AI arbitration: only messages with a clear ordering/commercial intent
        # engage the pipeline. Personal chat, small talk, and low-confidence
        # messages are silently ignored (product decision, 18 Dec 2026).
        classification = self._ai.classify_intent(text, AgentContext())
        if (
            classification.intent == MessageIntent.NON_ORDER
            or classification.intent
            in (
                MessageIntent.DELIVERY_INQUIRY,
                MessageIntent.DELIVERY_CONFIRMED,
            )
            or classification.confidence < _MIN_ORDER_CONFIDENCE
        ):
            if (
                classification.intent == MessageIntent.NON_ORDER
                and conv.customer_id is None
                and not self._is_nudge_excluded(normalized_sender)
                and not self._conversation_has_nudge(conv.id)
            ):
                # Product decision (18 Dec 2026, option 3): a brand-new visitor
                # whose message merely looks like an order gets ONE clarification
                # nudge; the owner's/test numbers stay silent (whitelisted).
                self._send_agent_reply(
                    conv=conv,
                    recipient=normalized_sender,
                    text=format_ambiguous_order_nudge_message(),
                    order_task_id=None,
                )
            return None

        if classification.intent == MessageIntent.INQUIRY:
            # Store-related question: answer with grounded catalog/price/stock
            # data; fall back to the fixed guidance when nothing matches.
            store_answer = self._store_questions.answer(text)
            self._send_agent_reply(
                conv=conv,
                recipient=normalized_sender,
                text=store_answer or format_inquiry_guidance_message(),
                order_task_id=None,
            )
            return None

        if classification.intent in (MessageIntent.CONFIRM_ORDER, MessageIntent.CANCEL_ORDER):
            # No active quotation to act on: politely say so instead of guessing.
            self._send_agent_reply(
                conv=conv,
                recipient=normalized_sender,
                text=format_no_active_quotation_message(),
                order_task_id=None,
            )
            return None

        return self._process_new_order_text(
            conv=conv,
            inbound_row=inbound_row,
            sender=normalized_sender,
            text=text,
        )

    def _parse_onboarding_reply(self, text: str) -> tuple[str, str | None, str | None] | None:
        """Parse a store-registration reply with the AI first, regex fallback.

        The LLM rejects nonsense/slang/order-only replies that the deterministic
        parser would happily accept as a store name (e.g. 'apalah'). When the AI
        is unavailable or unsure, the legacy regex parser decides.
        """
        try:
            ai_result = self._ai.parse_registration_reply(text)
        except Exception:  # noqa: BLE001 - AI failure must not block onboarding
            ai_result = None
        if ai_result is not None and ai_result.is_registration and ai_result.store_name:
            return (
                ai_result.store_name.strip(),
                ai_result.delivery_address.strip() if ai_result.delivery_address else None,
                _extract_order_tail(text),
            )
        if ai_result is not None and not ai_result.is_registration and ai_result.confidence >= 0.6:
            return None
        return _parse_demo_onboarding_reply(text)

    def _handle_post_order_message(
        self,
        *,
        conv: ConversationModel,
        sender: str,
        text: str,
    ) -> bool:
        """Answer delivery questions / record receipt for conversations with a sales order.

        Returns True when the message was handled (a reply was sent or state
        changed) and no further order interpretation should happen.
        """
        sales_order = self._latest_sales_order_for_conversation(conv.id)
        if sales_order is None:
            return False

        classification = self._ai.classify_intent(
            text,
            AgentContext(current_workflow_state=WorkflowState.COMPLETED.value),
        )

        if (
            classification.intent == MessageIntent.DELIVERY_CONFIRMED
            and sales_order.status != "delivered"
        ):
            sales_order.status = "delivered"
            customer_name = (
                self._customers.get_customer(str(sales_order.customer_id)).name
                if sales_order.customer_id
                else None
            )
            AuditService(self._db).record(
                actor_type=ActorType.CUSTOMER,
                actor_id=sender,
                action="order.delivery_confirmed",
                entity_type="sales_order",
                entity_id=str(sales_order.id),
                tenant_id=conv.tenant_id,
                details={"order_number": sales_order.order_number},
            )
            conv.status = "closed"
            self._send_agent_reply(
                conv=conv,
                recipient=sender,
                text=format_delivery_confirmed_message(
                    customer_name=customer_name,
                    order_number=sales_order.order_number,
                ),
                order_task_id=sales_order.order_task_id,
            )
            return True

        if classification.intent == MessageIntent.DELIVERY_INQUIRY:
            self._send_agent_reply(
                conv=conv,
                recipient=sender,
                text=format_delivery_status_message(
                    order_number=sales_order.order_number,
                    item_count=len(sales_order.items),
                    total_amount=sales_order.total_amount,
                    status=sales_order.status,
                    delivery_address=sales_order.delivery_address,
                    currency=sales_order.currency,
                ),
                order_task_id=sales_order.order_task_id,
            )
            return True

        return False

    def _latest_sales_order_for_conversation(self, conversation_id: UUID) -> SalesOrderModel | None:
        """Return the most recent sales order created from this conversation."""
        stmt = (
            select(SalesOrderModel)
            .join(OrderTaskModel, SalesOrderModel.order_task_id == OrderTaskModel.id)
            .where(OrderTaskModel.conversation_id == conversation_id)
            .order_by(SalesOrderModel.created_at.desc())
            .limit(1)
        )
        return self._db.scalar(stmt)

    def _conversation_has_onboarding_prompt(self, conversation_id: UUID) -> bool:
        """Whether the agent already asked this conversation for its store name."""
        stmt = (
            select(MessageModel.id)
            .where(
                MessageModel.conversation_id == conversation_id,
                MessageModel.direction == "outbound",
                MessageModel.content["text"].as_string().like("%belum terdaftar%"),
            )
            .limit(1)
        )
        return self._db.scalar(stmt) is not None

    def _is_nudge_excluded(self, sender: str) -> bool:
        """Whether the sender is on the owner/test whitelist (never nudged)."""
        if not self._nudge_exclude_digits:
            return False
        try:
            sender_digits = normalize_whatsapp_number(sender).lstrip("+")
        except ValidationAppError:
            sender_digits = "".join(ch for ch in sender if ch.isdigit())
        return sender_digits in self._nudge_exclude_digits

    def _conversation_has_nudge(self, conversation_id: UUID) -> bool:
        """Whether the one-time ambiguous-order nudge was already sent here."""
        stmt = (
            select(MessageModel.id)
            .where(
                MessageModel.conversation_id == conversation_id,
                MessageModel.direction == "outbound",
                MessageModel.content["text"].as_string().like("%Kami siap membantu pesanan Anda%"),
            )
            .limit(1)
        )
        return self._db.scalar(stmt) is not None

    def quick_register_customer(
        self,
        *,
        conversation_id: UUID,
        name: str,
        delivery_address: str | None = None,
        reprocess_last_order: bool = True,
        actor_id: UUID | None = None,
    ) -> ConversationModel:
        """Register or link a customer for a conversation and optionally reprocess their order."""
        conv = self._conv_repo.get_by_id(conversation_id)
        if conv is None:
            from shared.exceptions.errors import NotFoundError

            raise NotFoundError(
                code="CONVERSATION_NOT_FOUND",
                message=f"Conversation '{conversation_id}' was not found",
            )
        sender = conv.external_thread_id
        self._onboard_and_reprocess(
            conv=conv,
            sender=sender,
            store_name=name.strip(),
            delivery_address=delivery_address.strip() if delivery_address else None,
            trigger_message_id=None,
            reprocess_last_order=reprocess_last_order,
            actor_id=actor_id,
        )
        self._db.expire(conv, ["messages"])
        refreshed = self._conv_repo.get_by_id(conversation_id)
        return refreshed or conv

    def _onboard_and_reprocess(
        self,
        *,
        conv: ConversationModel,
        sender: str,
        store_name: str,
        delivery_address: str | None,
        trigger_message_id: UUID | None,
        reprocess_last_order: bool,
        actor_id: UUID | None = None,
        trigger_message: MessageModel | None = None,
        order_text: str | None = None,
    ) -> str | None:
        customer = self._get_or_create_demo_customer(
            whatsapp_number=sender,
            store_name=store_name,
            delivery_address=delivery_address,
        )
        conv.customer_id = customer.id
        if conv.status == "human_takeover":
            conv.status = "open"

        AuditService(self._db).record(
            actor_type=ActorType.USER if actor_id is not None else ActorType.SYSTEM,
            actor_id=str(actor_id) if actor_id is not None else sender,
            action="conversation.customer_quick_registered",
            entity_type="customer",
            entity_id=str(customer.id),
            details={"conversation_id": str(conv.id), "name": customer.name},
        )
        self._db.commit()

        pending_task = self._db.scalar(
            select(OrderTaskModel)
            .where(
                OrderTaskModel.conversation_id == conv.id,
                OrderTaskModel.workflow_state == WorkflowState.HUMAN_REQUIRED.value,
            )
            .order_by(OrderTaskModel.updated_at.desc())
            .limit(1)
        )
        source_inbound: MessageModel | None = None
        source_text: str | None = order_text
        if source_text is None and reprocess_last_order:
            source_inbound = self._find_pending_order_message(
                conv_id=conv.id,
                pending_task_id=pending_task.id if pending_task else None,
                exclude_message_id=trigger_message_id,
            )
            if source_inbound is not None:
                source_text = str(source_inbound.content.get("text") or "").strip() or None
                if source_text is None:
                    source_inbound = None
        if source_text is not None and source_inbound is None:
            source_inbound = trigger_message
        if source_text is not None and source_inbound is not None:
            if pending_task is not None:
                pending_task.workflow_state = WorkflowState.CANCELLED.value
                self._db.commit()
            return self._process_new_order_text(
                conv=conv,
                inbound_row=source_inbound,
                sender=sender,
                text=source_text,
            )

        conv.status = "open"
        self._send_agent_reply(
            conv=conv,
            recipient=sender,
            text=(
                f"Terima kasih {customer.name}! Akun toko Anda sudah aktif. "
                "Silakan kirim detail pesanan Anda (contoh: Beras Premium 5 kg 2 karung)."
            ),
            order_task_id=None,
        )
        return None

    def _get_or_create_demo_customer(
        self,
        *,
        whatsapp_number: str,
        store_name: str,
        delivery_address: str | None,
    ) -> CustomerModel:
        lookup = self._customers.identify_by_whatsapp(whatsapp_number)
        if lookup.status == CustomerLookupStatus.FOUND and lookup.customer is not None:
            return lookup.customer
        code = f"DEMO-{uuid4().hex[:6].upper()}"
        return self._customers.create_customer(
            customer_code=code,
            name=store_name,
            whatsapp_number=whatsapp_number,
            status="active",
            default_delivery_address=delivery_address or "Alamat Demo Booth",
        )

    def _find_pending_order_message(
        self,
        *,
        conv_id: UUID,
        pending_task_id: UUID | None,
        exclude_message_id: UUID | None,
    ) -> MessageModel | None:
        if pending_task_id is not None:
            linked = self._db.scalar(
                select(MessageModel)
                .where(
                    MessageModel.conversation_id == conv_id,
                    MessageModel.direction == "inbound",
                    MessageModel.order_task_id == pending_task_id,
                )
                .order_by(MessageModel.received_at.desc())
                .limit(1)
            )
            if linked is not None and linked.id != exclude_message_id:
                return linked
        stmt = (
            select(MessageModel)
            .where(
                MessageModel.conversation_id == conv_id,
                MessageModel.direction == "inbound",
            )
            .order_by(MessageModel.received_at.desc())
            .limit(5)
        )
        for msg in self._db.scalars(stmt):
            if exclude_message_id is not None and msg.id == exclude_message_id:
                continue
            txt = str(msg.content.get("text") or "").strip()
            if txt and _ORDER_HINT_RE.search(txt):
                return msg
        return None

    def _process_new_order_text(
        self,
        *,
        conv: ConversationModel,
        inbound_row: MessageModel,
        sender: str,
        text: str,
    ) -> str | None:
        interp = self._interpreter.interpret_message(
            message=text,
            whatsapp_number=sender,
        )
        if interp.order_task is None:
            if interp.reply_text:
                self._send_agent_reply(
                    conv=conv,
                    recipient=sender,
                    text=interp.reply_text,
                    order_task_id=None,
                )
            return None

        task = interp.order_task
        task.conversation_id = conv.id
        inbound_row.order_task_id = task.id
        self._db.commit()

        if task.validation_status == ValidationStatus.VALID.value:
            self._issue_and_send_quotation(conv=conv, task=task, sender=sender)
        elif task.validation_status == ValidationStatus.REQUIRES_HUMAN_REVIEW.value:
            conv.status = "waiting_customer"
            if self._conversation_has_onboarding_prompt(conv.id):
                # The visitor already got the store-name prompt once (e.g. they
                # replied with another order instead) — nudge, don't repeat.
                prompt_text = format_onboarding_followup_message()
            else:
                prompt_text = format_unknown_customer_message(reason=task.attention_reason)
            self._send_agent_reply(
                conv=conv,
                recipient=sender,
                text=prompt_text,
                order_task_id=task.id,
            )
        elif interp.reply_text:
            conv.status = "waiting_customer"
            self._send_agent_reply(
                conv=conv,
                recipient=sender,
                text=interp.reply_text,
                order_task_id=task.id,
                template_kind="clarification",
            )

        return str(task.id)

    def _transcribe_audio(
        self,
        *,
        msg: InternalMessageContract,
        inbound_row: MessageModel,
        recipient: str,
        reply_on_failure: bool = True,
    ) -> str | None:
        """Transcribe an inbound voice note and persist its media metadata.

        The transcript (when available) is stored on the message content so the operator
        console can show what the customer actually said. Transcription failures never
        abort intake: the customer is asked to repeat the order as text instead.
        """
        media_id = str(msg.content.get("id") or msg.content.get("media_id") or "").strip()
        mime_type = str(msg.content.get("mime_type") or "audio/ogg").strip()
        filename = str(msg.content.get("filename") or "").strip() or None

        media_metadata: dict[str, object] = {
            "media_id": media_id,
            "mime_type": mime_type,
            "filename": filename,
            "voice": bool(msg.content.get("voice")),
        }
        if sha := msg.content.get("sha256"):
            media_metadata["sha256"] = str(sha)

        if not media_id or self._stt is None:
            media_metadata["transcription_status"] = "unavailable"
            inbound_row.content = {**inbound_row.content, "media": media_metadata}
            self._db.commit()
            if reply_on_failure:
                self._send_agent_reply(
                    conv=inbound_row.conversation,
                    recipient=recipient,
                    text=(
                        "Maaf, pesan suara belum dapat diproses. "
                        "Silakan kirim detail pesanan Anda melalui teks."
                    ),
                    order_task_id=None,
                )
            return None

        try:
            media = self._whatsapp.download_media(
                media_id,
                mime_type=mime_type,
                filename=filename,
            )
            media_metadata["size_bytes"] = len(media.data)
            media_metadata["filename"] = media.filename
            result = self._stt.transcribe(media)
        except ExternalServiceError as exc:
            media_metadata["transcription_status"] = "failed"
            media_metadata["transcription_error"] = exc.message
            inbound_row.content = {**inbound_row.content, "media": media_metadata}
            self._db.commit()
            if reply_on_failure:
                self._send_agent_reply(
                    conv=inbound_row.conversation,
                    recipient=recipient,
                    text=(
                        "Maaf, pesan suara Anda belum berhasil ditranskripsi. "
                        "Silakan kirim detail pesanan Anda melalui teks."
                    ),
                    order_task_id=None,
                )
            return None

        transcription = {
            "status": "completed",
            "text": result.text,
            "provider": result.provider,
            "model": result.model,
            "language": result.language,
            "duration_seconds": result.duration_seconds,
        }
        media_metadata["transcription_status"] = "completed"
        inbound_row.content = {
            **inbound_row.content,
            "media": media_metadata,
            "transcription": transcription,
        }
        self._db.commit()
        return result.text.strip()

    def _route_to_active_task(
        self,
        *,
        conv: ConversationModel,
        inbound_row: MessageModel,
        task: OrderTaskModel,
        sender: str,
        text: str,
        external_id: str,
    ) -> str:
        inbound_row.order_task_id = task.id
        self._db.commit()

        latest_qt = self._qt_repo.get_latest_for_order(task.id)
        if latest_qt is not None and latest_qt.status == QuotationStatus.SENT.value:
            intent_res = self._ai.classify_intent(
                text,
                AgentContext(current_workflow_state=task.workflow_state),
            )
            if intent_res.intent == MessageIntent.CONFIRM_ORDER:
                self._quotations.record_confirmation(
                    str(latest_qt.id),
                    decision=ConfirmationDecision.CONFIRMED,
                    idempotency_key=f"wa-conf:{external_id}",
                    raw_response=text,
                    source_message_id=external_id,
                )
                try:
                    so, _ = self._sales_orders.create_sales_order(
                        str(task.id),
                        max_auto_total=self._auto_approve_max_total,
                    )
                    conv.status = "open"
                    customer_name = (
                        self._customers.get_customer(str(task.customer_id)).name
                        if task.customer_id
                        else None
                    )
                    self._send_agent_reply(
                        conv=conv,
                        recipient=sender,
                        text=format_sales_order_confirmed_message(
                            customer_name=customer_name,
                            order_number=so.order_number,
                        ),
                        order_task_id=task.id,
                    )
                except ConflictError as exc:
                    if exc.code == "APPROVAL_REQUIRED":
                        customer_name = (
                            self._customers.get_customer(str(task.customer_id)).name
                            if task.customer_id
                            else None
                        )
                        self._send_agent_reply(
                            conv=conv,
                            recipient=sender,
                            text=format_approval_pending_message(customer_name=customer_name),
                            order_task_id=task.id,
                        )
                    else:
                        raise
                return str(task.id)

            if intent_res.intent == MessageIntent.CANCEL_ORDER:
                self._quotations.record_confirmation(
                    str(latest_qt.id),
                    decision=ConfirmationDecision.REJECTED,
                    idempotency_key=f"wa-rej:{external_id}",
                    raw_response=text,
                    source_message_id=external_id,
                )
                conv.status = "closed"
                self._send_agent_reply(
                    conv=conv,
                    recipient=sender,
                    text=(
                        "Baik, pesanan Anda telah dibatalkan. "
                        "Hubungi kami kapan saja jika ingin memesan lagi."
                    ),
                    order_task_id=task.id,
                )
                return str(task.id)

            if intent_res.intent == MessageIntent.REQUEST_CHANGE:
                self._quotations.record_confirmation(
                    str(latest_qt.id),
                    decision=ConfirmationDecision.CHANGE_REQUESTED,
                    idempotency_key=f"wa-chg:{external_id}",
                    raw_response=text,
                    source_message_id=external_id,
                )

        if task.workflow_state == WorkflowState.WAITING_FOR_CUSTOMER.value:
            try:
                resumed = self._workflows.handle_customer_reply(
                    str(task.id),
                    message=text,
                    idempotency_key=f"wa-msg:{external_id}",
                )
            except ConflictError as exc:
                if exc.code != "CLARIFICATION_UNRESOLVED":
                    raise
                # An incomplete clarification answer (e.g. missing unit) must
                # not surface as a webhook 409 / silent drop: ask again politely.
                self._send_agent_reply(
                    conv=conv,
                    recipient=sender,
                    text=format_clarification_retry_message(),
                    order_task_id=task.id,
                )
                return str(task.id)
            if resumed.task.workflow_state == WorkflowState.QUOTATION_READY.value:
                self._issue_and_send_quotation(
                    conv=conv,
                    task=resumed.task,
                    sender=sender,
                )
            elif resumed.reply_text:
                self._send_agent_reply(
                    conv=conv,
                    recipient=sender,
                    text=resumed.reply_text,
                    order_task_id=resumed.task.id,
                )
        return str(task.id)

    def _issue_and_send_quotation(
        self,
        *,
        conv: ConversationModel,
        task: OrderTaskModel,
        sender: str,
    ) -> None:
        qt = self._quotations.generate_quotation(
            str(task.id),
            valid_hours=self._qt_validity_hours,
        )
        sent_qt = self._quotations.send_quotation(str(qt.id))
        conv.status = "waiting_customer"

        customer_name = (
            self._customers.get_customer(str(task.customer_id)).name if task.customer_id else None
        )
        summary_msg = format_quotation_whatsapp_message(sent_qt, customer_name=customer_name)
        self._send_agent_reply(
            conv=conv,
            recipient=sender,
            text=summary_msg,
            order_task_id=task.id,
            template_kind="quotation",
        )

    def _send_agent_reply(
        self,
        *,
        conv: ConversationModel,
        recipient: str,
        text: str,
        order_task_id: object,
        template_kind: str | None = None,
    ) -> None:
        from uuid import UUID

        task_uuid = order_task_id if isinstance(order_task_id, UUID) else None
        res = self._deliver_reply(
            conv=conv,
            recipient=recipient,
            text=text,
            template_kind=template_kind,
        )
        now = utc_now()
        error_message = res.error_message
        if res.error_code and error_message:
            error_message = f"{res.error_code}: {error_message}"
        self._conv_repo.add_message(
            MessageModel(
                tenant_id=conv.tenant_id,
                conversation_id=conv.id,
                order_task_id=task_uuid,
                external_message_id=res.external_message_id,
                direction="outbound",
                sender_type="agent",
                sender_id="orderdesk-agent",
                message_type="text",
                content={"text": text},
                delivery_status=res.status,
                error_message=error_message,
                received_at=now,
            )
        )
        conv.last_message_at = now
        self._db.commit()

    def _deliver_reply(
        self,
        *,
        conv: ConversationModel,
        recipient: str,
        text: str,
        template_kind: str | None,
    ) -> OutboundSendResult:
        """Deliver a reply, using an approved template once the service window closed."""
        if template_kind is not None and self._policy.window_expired(
            self._conv_repo.get_last_inbound_at(conv.id)
        ):
            template_name = self._policy.template_for(template_kind)
            if template_name:
                template_result = self._whatsapp.send_template(
                    recipient,
                    template_name,
                    self._policy.template_language(),
                    [text],
                )
                if template_result.status == "sent":
                    return template_result
                fallback = self._whatsapp.send_text(recipient, text)
                if fallback.status == "sent":
                    return fallback
                return OutboundSendResult(
                    external_message_id=None,
                    status="failed",
                    error_message=(
                        f"template '{template_name}' failed: {template_result.error_message}; "
                        f"free-form fallback failed: {fallback.error_message}"
                    ),
                    error_code=template_result.error_code,
                )
        return self._whatsapp.send_text(recipient, text)
