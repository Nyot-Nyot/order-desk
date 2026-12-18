"""Tests for human-friendly customer message formatting (Phase 12 Tasks 1-3)."""

from decimal import Decimal
from uuid import uuid4

from sqlalchemy.orm import Session

from modules.agent.application.services import OrderInterpretationService
from modules.agent.infrastructure.mock_provider import DeterministicMockAIProvider
from modules.integrations.whatsapp.adapter import MockWhatsAppGateway
from modules.messaging.application.services import MessageIntakeService
from modules.messaging.domain.customer_formatter import format_qty, format_rupiah
from scripts.seed_demo import seed_demo_data


def test_format_rupiah_and_qty() -> None:
    """Currencies format cleanly in IDR and quantities strip trailing zeroes."""
    assert format_rupiah(Decimal("375000.00")) == "Rp 375.000"
    assert format_rupiah(Decimal("12500.50")) == "Rp 12.500,50"
    assert format_qty(Decimal("3.0000")) == "3"
    assert format_qty(Decimal("2.5000")) == "2.5"


def test_ambiguous_and_partial_stock_clarifications_hide_skus(db_session: Session) -> None:
    """Customer clarifications mention product names rather than internal SKU codes."""
    seed_demo_data(db_session)
    service = OrderInterpretationService(db_session, DeterministicMockAIProvider())

    amb = service.interpret_message(
        message="Bang, pesan minyak kuning 2 dus",
        whatsapp_number="+6281234567892",
    )
    assert amb.reply_text is not None
    assert "MY001" not in amb.reply_text
    assert "MY002" not in amb.reply_text
    assert "Minyak Goreng" in amb.reply_text

    partial = service.interpret_message(
        message="Pesan gula pasir 10 sak",
        whatsapp_number="+6281234567893",
    )
    assert partial.reply_text is not None
    assert "GL001" not in partial.reply_text
    assert "6 sak" in partial.reply_text


def test_unknown_customer_and_non_order_replies_are_warm_and_friendly(db_session: Session) -> None:
    """Unrecognized numbers receive onboarding prompts; casual chat is never answered.

    Product decision (18 Dec 2026): the agent only replies to messages with a
    clear ordering/commercial intent. Casual or ambiguous messages (like asking
    opening hours) are intentionally left unanswered instead of risking
    replies to the owner's personal chats.
    """
    seed_demo_data(db_session)
    wa = MockWhatsAppGateway()
    intake = MessageIntakeService(
        db_session,
        whatsapp=wa,
        ai_provider=DeterministicMockAIProvider(),
    )

    intake.process_webhook(
        {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "messages": [
                                    {
                                        "id": f"wamid-fmt-{uuid4().hex[:6]}",
                                        "from": "6287778889990",
                                        "timestamp": "1733640000",
                                        "type": "text",
                                        "text": {"body": "Mau pesan 2 karung beras premium 5 kg"},
                                    }
                                ]
                            },
                        }
                    ]
                }
            ],
        }
    )
    assert len(wa.store.sent_messages) == 1
    onboarding = str(wa.store.sent_messages[0]["text"])
    assert "Nama Toko" in onboarding
    assert "Unknown customer" not in onboarding

    wa.store.sent_messages.clear()
    intake.process_webhook(
        {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "messages": [
                                    {
                                        "id": f"wamid-inq-{uuid4().hex[:6]}",
                                        "from": "6281234567890",
                                        "timestamp": "1733640010",
                                        "type": "text",
                                        "text": {"body": "Halo toko buka jam berapa?"},
                                    }
                                ]
                            },
                        }
                    ]
                }
            ],
        }
    )
    # Casual store-hours chatter with no active order: the agent stays silent.
    assert wa.store.sent_messages == []
