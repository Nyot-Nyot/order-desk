"""Phase 18: intent gating, group guard, and post-order delivery lifecycle."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from modules.agent.domain.schemas import (
    AgentContext,
    ExtractedOrderItem,
    IntentClassificationOutput,
    MessageIntent,
    OrderExtractionOutput,
)
from modules.agent.infrastructure.mock_provider import DeterministicMockAIProvider
from modules.conversations.infrastructure.models import ConversationModel
from modules.customers.infrastructure.models import CustomerModel
from modules.integrations.whatsapp.adapter import MockWhatsAppGateway
from modules.inventory.infrastructure.models import InventoryRecordModel
from modules.messaging.application.services import MessageIntakeService
from modules.orders.infrastructure.models import OrderTaskModel, SalesOrderModel
from modules.pricing.infrastructure.models import PriceListModel, ProductPriceModel
from modules.products.infrastructure.models import ProductModel


def _wa_payload(*, sender: str, message_id: str, text: str) -> dict[str, object]:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "waba-1",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "contacts": [{"wa_id": sender, "profile": {"name": "Budi"}}],
                            "messages": [
                                {
                                    "from": sender,
                                    "id": message_id,
                                    "timestamp": "1733640000",
                                    "type": "text",
                                    "text": {"body": text},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


def _seed_catalog_and_customer(db_session: Session) -> CustomerModel:
    now = datetime.now(UTC)
    customer = CustomerModel(
        customer_code="CUST-GATE-001",
        name="Toko Berkah",
        whatsapp_number="+6281234567890",
        status="active",
        default_delivery_address="Jl. Sudirman No. 10, Jakarta",
    )
    db_session.add(customer)
    db_session.flush()

    product = ProductModel(
        sku="SKU-RICE-01",
        name="Beras Premium 25kg",
        base_unit="karung",
        selling_unit="karung",
        status="active",
    )
    db_session.add(product)
    db_session.flush()

    plist = PriceListModel(code="PL-STD", name="Standard", is_active=True)
    db_session.add(plist)
    db_session.flush()

    db_session.add(
        ProductPriceModel(
            price_list_id=plist.id,
            product_id=product.id,
            selling_unit="karung",
            unit_price=Decimal("320000.00"),
            effective_from=now - timedelta(days=1),
        )
    )
    db_session.add(
        InventoryRecordModel(
            product_id=product.id,
            warehouse_id="MAIN",
            available_quantity=Decimal("50"),
            reserved_quantity=Decimal("0"),
            unit="karung",
            recorded_at=now,
        )
    )
    db_session.commit()
    return customer


class _StubProvider(DeterministicMockAIProvider):
    """Mock provider whose intent classification is fixed for gating tests."""

    def __init__(self, intent: MessageIntent, confidence: float = 0.9) -> None:
        super().__init__()
        self._intent = intent
        self._confidence = confidence

    def classify_intent(self, message: str, context: AgentContext) -> IntentClassificationOutput:
        return IntentClassificationOutput(
            intent=self._intent,
            confidence=self._confidence,
            reason="stubbed for gating test",
        )


def _intake(db_session: Session, wa: MockWhatsAppGateway, provider) -> MessageIntakeService:
    return MessageIntakeService(db_session, whatsapp=wa, ai_provider=provider)


def _order_task_count(db_session: Session) -> int:
    return db_session.scalar(select(func.count()).select_from(OrderTaskModel)) or 0


def test_personal_chat_with_order_word_is_silently_ignored(db_session: Session) -> None:
    """A message the AI classifies as non_order never gets a reply or a draft."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = _intake(db_session, wa, _StubProvider(MessageIntent.NON_ORDER, 0.95))

    result = intake.process_webhook(
        _wa_payload(
            sender="6281234567890",
            message_id=f"wamid-p-{uuid4().hex[:6]}",
            text="minta tolong dihubungin sama adminnya ya",
        )
    )

    assert result.processed_messages == 1
    assert wa.store.sent_messages == []
    assert _order_task_count(db_session) == 0


def test_low_confidence_order_intent_is_silently_ignored(db_session: Session) -> None:
    """Ambiguous intent below the confidence threshold stays unanswered."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = _intake(db_session, wa, _StubProvider(MessageIntent.CREATE_ORDER, 0.3))

    intake.process_webhook(
        _wa_payload(
            sender="6281234567890",
            message_id=f"wamid-l-{uuid4().hex[:6]}",
            text="minta something nanti",
        )
    )

    assert wa.store.sent_messages == []
    assert _order_task_count(db_session) == 0


def test_group_messages_never_create_conversations(db_session: Session) -> None:
    """Group/broadcast threads are ignored end-to-end (defensive backend guard)."""
    wa = MockWhatsAppGateway()
    intake = _intake(db_session, wa, DeterministicMockAIProvider())

    result = intake.process_webhook(
        _wa_payload(
            sender="120363410993005769@g.us",
            message_id=f"wamid-g-{uuid4().hex[:6]}",
            text="pesan beras 2 karung",
        )
    )

    assert result.ignored_messages == 1
    assert result.processed_messages == 0
    assert wa.store.sent_messages == []
    assert db_session.scalars(select(ConversationModel)).all() == []


def test_product_inquiry_gets_grounded_price_answer_without_draft(db_session: Session) -> None:
    """Price/stock inquiries get real catalog data (price + stock), no order draft."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = _intake(db_session, wa, _StubProvider(MessageIntent.INQUIRY, 0.9))

    intake.process_webhook(
        _wa_payload(
            sender="6281234567890",
            message_id=f"wamid-i-{uuid4().hex[:6]}",
            text="harga beras premium berapa?",
        )
    )

    assert len(wa.store.sent_messages) == 1
    reply = str(wa.store.sent_messages[0]["text"])
    assert "Rp 320.000" in reply
    assert _order_task_count(db_session) == 0


def test_catalog_question_gets_grounded_answer(db_session: Session) -> None:
    """'What do you sell?' is answered from the real catalog without an AI call."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    # Stub says NON_ORDER, yet the high-precision catalog path answers directly.
    intake = _intake(db_session, wa, _StubProvider(MessageIntent.NON_ORDER, 0.9))

    intake.process_webhook(
        _wa_payload(
            sender="6281114443333",
            message_id="wamid-cat-1",
            text="apa saja barang yang ada di toko?",
        )
    )

    assert len(wa.store.sent_messages) == 1
    reply = str(wa.store.sent_messages[0]["text"])
    assert "Beras Premium 25kg" in reply
    assert "Rp 320.000" in reply
    assert "stok" in reply
    assert _order_task_count(db_session) == 0


def test_discount_request_gets_official_price_and_owner_referral(db_session: Session) -> None:
    """Discount requests get official prices and an owner referral — never a fake discount."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = _intake(db_session, wa, _StubProvider(MessageIntent.INQUIRY, 0.9))

    intake.process_webhook(
        _wa_payload(
            sender="6281114443334",
            message_id="wamid-disc-1",
            text="minta harga diskon beras premium dong",
        )
    )

    assert len(wa.store.sent_messages) == 1
    reply = str(wa.store.sent_messages[0]["text"])
    assert "pemilik toko" in reply
    assert "Rp 320.000" in reply
    assert "%" not in reply


def test_stock_question_answers_with_inventory(db_session: Session) -> None:
    """Stock questions answer with the real inventory snapshot."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = _intake(db_session, wa, _StubProvider(MessageIntent.INQUIRY, 0.9))

    intake.process_webhook(
        _wa_payload(
            sender="6281114443335",
            message_id="wamid-stock-1",
            text="stok beras premium 25kg ada berapa?",
        )
    )

    assert len(wa.store.sent_messages) == 1
    reply = str(wa.store.sent_messages[0]["text"])
    assert "Beras Premium 25kg" in reply
    assert "50 karung" in reply


def test_unknown_store_question_says_not_in_catalog(db_session: Session) -> None:
    """A price/stock question for an unknown product gets a catalog fallback, not silence."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = _intake(db_session, wa, _StubProvider(MessageIntent.INQUIRY, 0.9))

    intake.process_webhook(
        _wa_payload(
            sender="6281114443336",
            message_id="wamid-unknown-1",
            text="stok gula pasir ada?",
        )
    )

    assert len(wa.store.sent_messages) == 1
    reply = str(wa.store.sent_messages[0]["text"])
    assert "belum tersedia di katalog" in reply
    assert _order_task_count(db_session) == 0


def test_incomplete_clarification_reply_gets_retry_prompt_not_409(db_session: Session) -> None:
    """An unfinished clarification answer (missing unit) gets a polite retry, not HTTP 409."""
    from modules.orders.application.services import OrderDraftService

    customer = _seed_catalog_and_customer(db_session)
    orders = OrderDraftService(db_session)
    task = orders.create_pending_clarification_draft(
        customer_identifier=customer.customer_code,
        unclear_items=[{"mentioned_name": "beras", "quantity": None, "unit": None}],
        issues=["Mohon informasikan jumlah dan satuan produk."],
    )
    conv = ConversationModel(
        customer_id=customer.id,
        channel="whatsapp",
        external_thread_id="+6281234567890",
        status="waiting_customer",
    )
    db_session.add(conv)
    db_session.flush()
    task.conversation_id = conv.id
    db_session.commit()

    class _IncompleteExtractionProvider(DeterministicMockAIProvider):
        def extract_order(self, message: str, context: AgentContext) -> OrderExtractionOutput:
            return OrderExtractionOutput(
                intent=MessageIntent.CLARIFICATION_REPLY,
                items=[
                    ExtractedOrderItem(mentioned_name="beras premium", quantity=None, unit=None)
                ],
            )

    wa = MockWhatsAppGateway()
    intake = MessageIntakeService(
        db_session, whatsapp=wa, ai_provider=_IncompleteExtractionProvider()
    )
    intake.process_webhook(
        _wa_payload(
            sender="6281234567890",
            message_id=f"wamid-inc-{uuid4().hex[:6]}",
            text="Beras premium 5 kg, 2",
        )
    )

    assert len(wa.store.sent_messages) == 1
    reply = str(wa.store.sent_messages[0]["text"])
    assert "lengkapi detail pesanan" in reply.lower()
    db_session.refresh(task)
    assert task.workflow_state == "waiting_for_customer"


def test_store_questions_are_answered_during_pending_order_clarification(
    db_session: Session,
) -> None:
    """Catalog/help questions while a draft awaits clarification use grounded store Q&A.

    Production case (+6281365572913): a pending ambiguous 'beras' clarification
    swallowed 'barang apa aja yang ada sekarang?' / 'berikan saya list produk
    yang tersedia' into the generic clarification retry prompt.
    """
    from modules.orders.application.services import OrderDraftService

    customer = _seed_catalog_and_customer(db_session)
    orders = OrderDraftService(db_session)
    task = orders.create_pending_clarification_draft(
        customer_identifier=customer.customer_code,
        unclear_items=[{"mentioned_name": "beras", "quantity": None, "unit": None}],
        issues=["Ambiguous product 'beras'"],
    )
    conv = ConversationModel(
        customer_id=customer.id,
        channel="whatsapp",
        external_thread_id="+6281234567890",
        status="waiting_customer",
    )
    db_session.add(conv)
    db_session.flush()
    task.conversation_id = conv.id
    db_session.commit()

    wa = MockWhatsAppGateway()
    # A stub that never extracts orders; store Q&A must bypass AI entirely.
    intake = _intake(db_session, wa, _StubProvider(MessageIntent.NON_ORDER, 0.95))

    intake.process_webhook(
        _wa_payload(
            sender="6281234567890",
            message_id=f"wamid-q-{uuid4().hex[:6]}",
            text="barang apa aja yang ada sekarang?",
        )
    )
    assert len(wa.store.sent_messages) == 1
    catalog_reply = str(wa.store.sent_messages[0]["text"])
    assert "Beras Premium 25kg" in catalog_reply
    assert "Rp 320.000" in catalog_reply
    assert "lengkapi detail pesanan" not in catalog_reply.lower()

    intake.process_webhook(
        _wa_payload(
            sender="6281234567890",
            message_id=f"wamid-q-{uuid4().hex[:6]}",
            text="berikan saya list produk yang tersedia",
        )
    )
    assert len(wa.store.sent_messages) == 2
    assert "Beras Premium 25kg" in str(wa.store.sent_messages[1]["text"])

    intake.process_webhook(
        _wa_payload(
            sender="6281234567890",
            message_id=f"wamid-q-{uuid4().hex[:6]}",
            text="apa saja yang bisa kamu lakukan?",
        )
    )
    assert len(wa.store.sent_messages) == 3
    help_reply = str(wa.store.sent_messages[2]["text"])
    assert "daftar barang" in help_reply
    assert "lengkapi detail pesanan" not in help_reply.lower()

    db_session.refresh(task)
    assert task.workflow_state == "waiting_for_customer"
    assert _order_task_count(db_session) == 1


def test_catalog_question_variants_get_grounded_catalog_answer(db_session: Session) -> None:
    """Common Indonesian catalog-list phrasings all answer with real products."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = _intake(db_session, wa, _StubProvider(MessageIntent.NON_ORDER, 0.9))

    for index, text in enumerate(
        (
            "berikan saya list barangnya",
            "produknya apa aja?",
            "katalognya",
            "jual apa aja",
            "mau lihat produk",
        )
    ):
        intake.process_webhook(
            _wa_payload(
                sender="6281234567890",
                message_id=f"wamid-catvar-{index}-{uuid4().hex[:6]}",
                text=text,
            )
        )

    assert len(wa.store.sent_messages) == 5
    for sent in wa.store.sent_messages:
        assert "Beras Premium 25kg" in str(sent["text"])
    assert _order_task_count(db_session) == 0


def test_onboarding_accepts_store_name_plus_order_in_one_reply(db_session: Session) -> None:
    """A visitor answering the onboarding prompt with 'store name\\norder details'
    gets registered AND their order reprocessed in one step (no onboarding loop)."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = MessageIntakeService(
        db_session,
        whatsapp=wa,
        ai_provider=DeterministicMockAIProvider(),
        allow_demo_self_onboarding=True,
    )
    sender = "6281119998888"

    # 1. Unknown number sends an order -> onboarding prompt asking for the store name.
    intake.process_webhook(
        _wa_payload(sender=sender, message_id="wamid-onb-1", text="Bro pesan beras 5 kg 10 karung")
    )
    assert len(wa.store.sent_messages) == 1
    assert "belum terdaftar" in str(wa.store.sent_messages[0]["text"])

    # 2. Reply combines the store name (first line) with the order (second line).
    intake.process_webhook(
        _wa_payload(
            sender=sender,
            message_id="wamid-onb-2",
            text="Toko tes\npesan beras premium 25kg 2 karung",
        )
    )

    conv = db_session.scalar(
        select(ConversationModel).where(ConversationModel.external_thread_id == "+6281119998888")
    )
    assert conv is not None
    assert conv.customer_id is not None, "visitor must be registered as a customer"

    # The second reply is the quotation, not another onboarding prompt.
    assert len(wa.store.sent_messages) == 2
    second = str(wa.store.sent_messages[1]["text"])
    assert "belum terdaftar" not in second
    assert "ringkasan penawaran" in second


def test_onboarding_still_rejects_order_only_replies(db_session: Session) -> None:
    """An order-only reply (no store name) is not treated as a store registration."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = MessageIntakeService(
        db_session,
        whatsapp=wa,
        ai_provider=DeterministicMockAIProvider(),
        allow_demo_self_onboarding=True,
    )
    sender = "6281117776666"

    intake.process_webhook(
        _wa_payload(sender=sender, message_id="wamid-onb-3", text="Bro pesan beras 5 kg 10 karung")
    )
    intake.process_webhook(
        _wa_payload(
            sender=sender, message_id="wamid-onb-4", text="pesan beras premium 25kg 2 karung"
        )
    )

    conv = db_session.scalar(
        select(ConversationModel).where(ConversationModel.external_thread_id == "+6281117776666")
    )
    assert conv is not None
    assert conv.customer_id is None, "order-only reply must not fabricate a store name"
    # The repeat gets a helpful nudge, not the identical onboarding prompt.
    assert len(wa.store.sent_messages) == 2
    second = str(wa.store.sent_messages[1]["text"])
    assert "belum terdaftar" not in second
    assert "Nama Toko" in second


def test_ambiguous_order_like_message_gets_one_nudge_for_new_visitors(
    db_session: Session,
) -> None:
    """A new visitor sending order-words the AI cannot act on gets one nudge."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = _intake(db_session, wa, _StubProvider(MessageIntent.NON_ORDER, 0.9))
    sender = "6281115554444"

    intake.process_webhook(
        _wa_payload(sender=sender, message_id="wamid-nudge-1", text="minta tolong dibantu ya")
    )
    assert len(wa.store.sent_messages) == 1
    nudge = str(wa.store.sent_messages[0]["text"])
    assert "beras premium 5 kg 2 karung" in nudge

    # The one-time nudge is not repeated for further ambiguous messages.
    intake.process_webhook(
        _wa_payload(sender=sender, message_id="wamid-nudge-2", text="minta info dong")
    )
    assert len(wa.store.sent_messages) == 1


def test_whitelisted_number_never_receives_nudge(db_session: Session) -> None:
    """Owner/test numbers on the exclusion list stay silent even when ambiguous."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = MessageIntakeService(
        db_session,
        whatsapp=wa,
        ai_provider=_StubProvider(MessageIntent.NON_ORDER, 0.9),
        nudge_exclude_numbers=["0811-5554-444"],
    )
    intake.process_webhook(
        _wa_payload(
            sender="+628115554444",
            message_id="wamid-excl-1",
            text="minta tolong dibantu ya",
        )
    )
    assert wa.store.sent_messages == []


def test_registered_customer_does_not_get_nudge(db_session: Session) -> None:
    """Known customers never receive the ambiguous-order nudge."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = _intake(db_session, wa, _StubProvider(MessageIntent.NON_ORDER, 0.9))
    intake.process_webhook(
        _wa_payload(
            sender="6281234567890",
            message_id="wamid-reg-1",
            text="minta tolong dibantu ya",
        )
    )
    assert wa.store.sent_messages == []


def test_nonsense_reply_is_not_accepted_as_store_name(db_session: Session) -> None:
    """A visitor answering the store-name prompt with nonsense stays unregistered."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = MessageIntakeService(
        db_session,
        whatsapp=wa,
        ai_provider=DeterministicMockAIProvider(),
        allow_demo_self_onboarding=True,
    )
    sender = "6281113332222"

    intake.process_webhook(
        _wa_payload(sender=sender, message_id="wamid-nr-1", text="Bro pesan beras 5 kg 10 karung")
    )
    assert len(wa.store.sent_messages) == 1  # onboarding prompt

    # "apalah" (nonsense) must NOT become the store name, and gets no reply.
    intake.process_webhook(_wa_payload(sender=sender, message_id="wamid-nr-2", text="apalah"))
    assert len(wa.store.sent_messages) == 1

    conv = db_session.scalar(
        select(ConversationModel).where(ConversationModel.external_thread_id == "+6281113332222")
    )
    assert conv is not None
    assert conv.customer_id is None


def test_unknown_product_gets_catalog_message_not_quantity_question(db_session: Session) -> None:
    """An order for a product outside the catalog says so instead of asking quantity."""
    from modules.agent.application.services import OrderInterpretationService
    from scripts.seed_demo import seed_demo_data

    seed_demo_data(db_session)
    service = OrderInterpretationService(db_session, DeterministicMockAIProvider())
    result = service.interpret_message(
        message="mau pesan babi panggang",
        whatsapp_number="+6281234567890",
    )
    task = result.order_task
    assert task is not None
    summary_issues = (task.draft.validation_summary or {}).get("issues") or []
    assert any("belum tersedia di katalog" in str(issue) for issue in summary_issues), (
        summary_issues
    )


def test_resume_landing_on_human_review_still_replies(db_session: Session) -> None:
    """A clarification reply that re-validates into human review must not end in silence.

    Production case (18 Dec 2026): the demo inventory snapshot was older than
    the freshness threshold, so the customer's reply moved the order to
    human_required and the intake sent nothing back.
    """
    from datetime import UTC, datetime, timedelta

    from modules.inventory.infrastructure.models import InventoryRecordModel
    from modules.orders.application.services import OrderDraftService
    from modules.workflows.application.services import WorkflowService

    _seed_catalog_and_customer(db_session)
    for rec in db_session.query(InventoryRecordModel).all():
        rec.recorded_at = datetime.now(UTC) - timedelta(days=3)
    db_session.commit()

    orders = OrderDraftService(db_session)
    task = orders.create_pending_clarification_draft(
        customer_identifier="CUST-GATE-001",
        unclear_items=[{"mentioned_name": "beras", "quantity": None, "unit": None}],
        issues=["Mohon informasikan jumlah dan satuan produk."],
    )
    db_session.commit()

    wf = WorkflowService(db_session, ai_provider=DeterministicMockAIProvider(), orders=orders)
    result = wf.handle_customer_reply(
        str(task.id),
        message="pesan beras premium 25kg 2 karung",
        idempotency_key="test-resume-human-review",
    )

    assert result.task.workflow_state == "human_required"
    assert result.reply_text is not None
    assert "ditinjau" in result.reply_text


def test_delivery_lifecycle_inquiry_and_receipt(db_session: Session) -> None:
    """After a sales order the agent answers delivery questions and records receipt."""
    _seed_catalog_and_customer(db_session)
    wa = MockWhatsAppGateway()
    intake = _intake(db_session, wa, DeterministicMockAIProvider())

    sender = "6281234567890"

    # 1. Clear ordering message -> quotation.
    intake.process_webhook(
        _wa_payload(
            sender=sender,
            message_id=f"wamid-d1-{uuid4().hex[:6]}",
            text="Mau pesan 2 karung beras premium 25kg",
        )
    )
    assert len(wa.store.sent_messages) == 1  # quotation summary

    # 2. Confirmation -> sales order created.
    intake.process_webhook(
        _wa_payload(
            sender=sender,
            message_id=f"wamid-d2-{uuid4().hex[:6]}",
            text="Setuju",
        )
    )
    sales_order = db_session.scalar(
        select(SalesOrderModel).order_by(SalesOrderModel.created_at.desc()).limit(1)
    )
    assert sales_order is not None
    assert sales_order.status == "created"
    assert len(wa.store.sent_messages) == 2  # sales-order confirmation

    # 3. Delivery question -> deterministic status answer with the order number.
    intake.process_webhook(
        _wa_payload(
            sender=sender,
            message_id=f"wamid-d3-{uuid4().hex[:6]}",
            text="pengiriman saya sampai mana?",
        )
    )
    assert len(wa.store.sent_messages) == 3
    status_msg = str(wa.store.sent_messages[2]["text"])
    assert sales_order.order_number in status_msg
    assert "Alamat pengiriman" in status_msg

    # 4. Receipt confirmation -> order marked delivered, thanks, conversation closed.
    intake.process_webhook(
        _wa_payload(
            sender=sender,
            message_id=f"wamid-d4-{uuid4().hex[:6]}",
            text="Barang sudah diterima, makasih ya",
        )
    )
    db_session.refresh(sales_order)
    assert sales_order.status == "delivered"
    assert len(wa.store.sent_messages) == 4
    assert "sudah diterima" in str(wa.store.sent_messages[3]["text"])

    conv = db_session.scalar(
        select(ConversationModel).where(ConversationModel.external_thread_id == "+6281234567890")
    )
    assert conv is not None
    assert conv.status == "closed"
