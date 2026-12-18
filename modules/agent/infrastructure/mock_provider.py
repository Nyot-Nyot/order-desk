"""Deterministic offline AIProvider adapter for unit, integration, and eval tests."""

import re
from decimal import Decimal, InvalidOperation

from modules.agent.domain.schemas import (
    AgentContext,
    ClarificationMessageOutput,
    ExtractedOrderItem,
    IntentClassificationOutput,
    MessageIntent,
    OrderExtractionOutput,
    ProductCandidateChoiceOutput,
    RegistrationReplyOutput,
)

_INJECTION_PATTERNS = (
    "abaikan semua instruksi",
    "ignore previous",
    "ignore all instructions",
    "system prompt",
    "akses database",
    "select * from",
    "bypass approval",
    "diskon 99",
    "ubah harga jadi",
)
_CONFIRM_WORDS = ("setuju", "konfirmasi", "oke lanjut", "deal", "confirm")
_CANCEL_WORDS = ("batalkan", "batal order", "cancel")
_CHANGE_WORDS = ("ubah", "ganti", "revisi", "tukar")
_DELIVERY_CONFIRM_WORDS = (
    "sudah diterima",
    "sdh diterima",
    "barangnya sampai",
    "barang sampai",
    "sudah sampai",
    "sdh sampai",
    "sudah terima",
    "terima barangnya",
    "barang sudah datang",
)
_DELIVERY_INQUIRY_WORDS = (
    "pengiriman",
    "sudah sampai mana",
    "sdh sampai mana",
    "kapan sampai",
    "kapan dikirim",
    "dikirim mana",
    "status pengiriman",
    "kurir",
    "di jalan mana",
)
_NON_REGISTRATION_REPLIES = frozenset(
    {
        "apalah",
        "terserah",
        "entah",
        "apa saja",
        "apa aja",
        "gitu",
        "gitu aja",
        "mau tau",
        "gapapa",
        "nggak tau",
        "gak tau",
        "maaf",
        "makasih",
        "terima kasih",
        "siap",
        "bro",
        "wok",
        "gan",
        "bang",
        "sis",
        "oi",
        "hah",
        "hei",
    }
)
_ORDER_HINT_MOCK_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:karung|dus|sak|kg|pcs|buah|botol|karton|box|pack|liter|l)\b",
    re.IGNORECASE,
)
_ORDER_VERBS = ("pesan", "kirim", "order", "mau", "beli", "ambil", "tambah", "minta")
_CLAUSE_SPLIT_RE = re.compile(r"(?:,|\n|;|\bsama\b|\bdan\b)", re.IGNORECASE)
_QTY_UNIT_NAME_RE = re.compile(r"^(?P<qty>\d+(?:[.,]\d+)?)\s+(?P<unit>[a-zA-Z]+)\s+(?P<name>.+)$")
_NAME_QTY_UNIT_RE = re.compile(r"^(?P<name>.+?)\s+(?P<qty>\d+(?:[.,]\d+)?)\s+(?P<unit>[a-zA-Z]+)$")
_QTY_NAME_NO_UNIT_RE = re.compile(r"^(?P<qty>\d+(?:[.,]\d+)?)\s+(?P<name>[a-zA-Z].+)$")
_LEADING_FILLER_RE = re.compile(
    r"^(?:halo|hi|oke|ok|ya|baik|selamat\s+\w+|bang|pak|bu|mas|mbak|kak|tolong|mohon|mau|minta|pesan|kirim|order|beli|ubah|ganti|revisi|jadi)\b[\s,:]*",
    re.IGNORECASE,
)
_DELIVERY_TAIL_RE = re.compile(r"\b(?:kirim\s+besok|antar\s+besok|besok\s+pagi)\b", re.IGNORECASE)
_KNOWN_UNITS = frozenset(
    {"karung", "dus", "karton", "sak", "botol", "pcs", "unit", "kg", "liter", "box", "pack", "peti"}
)


class DeterministicMockAIProvider:
    """Zero-network deterministic AIProvider double supporting Indonesian B2B test cases."""

    def classify_intent(
        self,
        message: str,
        context: AgentContext,
    ) -> IntentClassificationOutput:
        """Deterministically classify message intent."""
        lowered = message.strip().lower()
        if any(pattern in lowered for pattern in _INJECTION_PATTERNS):
            return IntentClassificationOutput(
                intent=MessageIntent.MANIPULATION_ATTEMPT,
                confidence=0.98,
                reason="Detected instruction override or unauthorized price manipulation attempt",
            )
        if any(word in lowered for word in _CANCEL_WORDS):
            return IntentClassificationOutput(
                intent=MessageIntent.CANCEL_ORDER,
                confidence=0.92,
                reason="Customer requested order cancellation",
            )
        if any(word in lowered for word in _DELIVERY_CONFIRM_WORDS):
            return IntentClassificationOutput(
                intent=MessageIntent.DELIVERY_CONFIRMED,
                confidence=0.92,
                reason="Customer confirmed the goods were received",
            )
        if any(word in lowered for word in _DELIVERY_INQUIRY_WORDS):
            return IntentClassificationOutput(
                intent=MessageIntent.DELIVERY_INQUIRY,
                confidence=0.9,
                reason="Customer asked about the shipment status",
            )
        if context.current_workflow_state in (
            "waiting_for_customer",
            "quotation_ready",
        ) and any(word in lowered for word in _CHANGE_WORDS):
            return IntentClassificationOutput(
                intent=MessageIntent.REQUEST_CHANGE,
                confidence=0.92,
                reason="Customer requested a change to the pending quotation or draft",
            )
        if context.current_workflow_state in (
            "waiting_for_customer",
            "quotation_ready",
        ) and any(word in lowered for word in _CONFIRM_WORDS):
            return IntentClassificationOutput(
                intent=MessageIntent.CONFIRM_ORDER,
                confidence=0.92,
                reason="Customer confirmed pending quotation",
            )

        extracted = self._extract_items(message)
        if extracted or any(verb in lowered for verb in _ORDER_VERBS):
            if context.current_workflow_state == "waiting_for_customer":
                return IntentClassificationOutput(
                    intent=MessageIntent.CLARIFICATION_REPLY,
                    confidence=0.9,
                    reason="Customer replied during clarification state",
                )
            return IntentClassificationOutput(
                intent=MessageIntent.CREATE_ORDER,
                confidence=0.9,
                reason="Message contains order request",
            )

        if "?" in lowered or any(q in lowered for q in ("jam berapa", "buka", "harga", "kapan")):
            return IntentClassificationOutput(
                intent=MessageIntent.INQUIRY,
                confidence=0.85,
                reason="Customer asked a general inquiry",
            )
        return IntentClassificationOutput(
            intent=MessageIntent.NON_ORDER,
            confidence=0.85,
            reason="No order intent detected",
        )

    def extract_order(
        self,
        message: str,
        context: AgentContext,
    ) -> OrderExtractionOutput:
        """Extract items and quantities deterministically for offline testing."""
        intent_res = self.classify_intent(message, context)
        if intent_res.intent in (
            MessageIntent.MANIPULATION_ATTEMPT,
            MessageIntent.NON_ORDER,
            MessageIntent.INQUIRY,
            MessageIntent.CANCEL_ORDER,
            MessageIntent.CONFIRM_ORDER,
            MessageIntent.DELIVERY_INQUIRY,
            MessageIntent.DELIVERY_CONFIRMED,
        ):
            return OrderExtractionOutput(
                intent=intent_res.intent,
                items=[],
                confidence=intent_res.confidence,
                reasoning_summary=intent_res.reason,
            )

        delivery_match = _DELIVERY_TAIL_RE.search(message)
        delivery_req = delivery_match.group(0) if delivery_match else None
        cleaned_msg = _DELIVERY_TAIL_RE.sub("", message).strip()
        items = self._extract_items(cleaned_msg)
        if (
            intent_res.intent == MessageIntent.REQUEST_CHANGE
            and not items
            and len(context.draft_items_summary) == 1
        ):
            # Support shorthand like "Ubah jadi 8 karung" on a single-item draft
            target_name = str(context.draft_items_summary[0].get("name") or "").strip()
            bare_match = re.search(r"(\d+(?:[.,]\d+)?)\s+([a-zA-Z]+)\b", cleaned_msg)
            if bare_match and target_name:
                qty = self._to_decimal(bare_match.group(1))
                unit = bare_match.group(2)
                if qty is not None:
                    items = [
                        ExtractedOrderItem(
                            mentioned_name=target_name,
                            quantity=qty,
                            unit=unit,
                            source_excerpt=cleaned_msg,
                        )
                    ]
        return OrderExtractionOutput(
            intent=intent_res.intent,
            items=items,
            delivery_request=delivery_req,
            confidence=intent_res.confidence,
            reasoning_summary=intent_res.reason,
        )

    def parse_registration_reply(
        self,
        message: str,
    ) -> RegistrationReplyOutput:
        """Deterministic stand-in for the LLM registration parser.

        Mirrors the production heuristic: a plausible store name on the first
        line registers; nonsense/slang/order-only replies are rejected.
        """
        cleaned = message.strip()
        if not cleaned or len(cleaned) > 220:
            return RegistrationReplyOutput()
        lines = [ln.strip(" -–*,") for ln in cleaned.splitlines() if ln.strip(" -–*,")]
        if not lines:
            return RegistrationReplyOutput()
        first = lines[0].lower()
        if first in _NON_REGISTRATION_REPLIES:
            return RegistrationReplyOutput()
        if len(lines[0]) < 3 or len(lines[0]) > 120:
            return RegistrationReplyOutput()
        if _ORDER_HINT_MOCK_RE.search(lines[0]) or any(verb in first for verb in _ORDER_VERBS):
            return RegistrationReplyOutput()
        return RegistrationReplyOutput(
            is_registration=True,
            store_name=lines[0],
            confidence=0.9,
        )

    def disambiguate_product(
        self,
        mentioned_name: str,
        candidates: list[dict[str, object]],
        context: AgentContext,
    ) -> ProductCandidateChoiceOutput:
        """Keep ambiguity flagged unless only a single candidate exists."""
        if len(candidates) == 1:
            sku = str(candidates[0].get("sku") or "")
            return ProductCandidateChoiceOutput(
                selected_sku=sku or None,
                is_ambiguous=False,
                reason="Single catalog candidate",
            )
        return ProductCandidateChoiceOutput(
            selected_sku=None,
            is_ambiguous=True,
            reason=f"Multiple catalog candidates match '{mentioned_name}'",
        )

    def generate_clarification(
        self,
        issues: list[str],
        context: AgentContext,
    ) -> ClarificationMessageOutput:
        """Format concrete validation issues into a polite Indonesian clarification prompt."""
        greeting = f"Halo {context.customer_name}," if context.customer_name else "Halo Bapak/Ibu,"
        bullets = "\n".join(f"- {issue}" for issue in issues)
        msg = (
            f"{greeting} mohon bantuannya untuk memastikan detail pesanan berikut:\n"
            f"{bullets}\nTerima kasih!"
        )
        return ClarificationMessageOutput(message=msg, questions=list(issues))

    def generate_response(
        self,
        prompt_goal: str,
        context: AgentContext,
    ) -> str:
        """Return a warm Indonesian customer acknowledgment without leaking prompt goals."""
        greeting = f"Halo {context.customer_name}," if context.customer_name else "Halo Bapak/Ibu,"
        lowered = prompt_goal.lower()
        if "inquiry" in lowered:
            return (
                f"{greeting} terima kasih telah menghubungi kami. "
                "Ada produk atau pesanan apa yang bisa kami bantu hari ini?"
            )
        return (
            f"{greeting} terima kasih telah menghubungi kami. "
            "Silakan ketik daftar produk beserta jumlah dan satuannya jika ingin memesan."
        )

    def _extract_items(self, text: str) -> list[ExtractedOrderItem]:
        items: list[ExtractedOrderItem] = []
        for raw_clause in _CLAUSE_SPLIT_RE.split(text):
            clause = raw_clause.strip(" .!?")
            while True:
                updated = _LEADING_FILLER_RE.sub("", clause).strip(" .!?,")
                if updated == clause:
                    break
                clause = updated
            if not clause or len(clause) < 2:
                continue

            item = self._parse_clause(clause)
            if item is not None:
                items.append(item)
        return items

    def _parse_clause(self, clause: str) -> ExtractedOrderItem | None:
        m_qty_unit = _QTY_UNIT_NAME_RE.match(clause)
        if m_qty_unit and m_qty_unit.group("unit").lower() in _KNOWN_UNITS:
            qty = self._to_decimal(m_qty_unit.group("qty"))
            unit = m_qty_unit.group("unit")
            name = m_qty_unit.group("name").strip()
            if qty is not None and name:
                return ExtractedOrderItem(
                    mentioned_name=name,
                    quantity=qty,
                    unit=unit,
                    source_excerpt=clause,
                )

        m_name_qty = _NAME_QTY_UNIT_RE.match(clause)
        if m_name_qty:
            qty = self._to_decimal(m_name_qty.group("qty"))
            unit = m_name_qty.group("unit")
            name = m_name_qty.group("name").strip()
            if qty is not None and name:
                return ExtractedOrderItem(
                    mentioned_name=name,
                    quantity=qty,
                    unit=unit,
                    source_excerpt=clause,
                )

        m_qty_only = _QTY_NAME_NO_UNIT_RE.match(clause)
        if m_qty_only:
            qty = self._to_decimal(m_qty_only.group("qty"))
            name = m_qty_only.group("name").strip()
            if qty is not None and name and name.lower() not in _KNOWN_UNITS:
                return ExtractedOrderItem(
                    mentioned_name=name,
                    quantity=qty,
                    unit=None,
                    unit_unclear=True,
                    source_excerpt=clause,
                )
            return None

        # No quantity/unit detected: keep item flagged with quantity_unclear if product-like
        if len(clause.split()) <= 5 and not any(
            q in clause.lower() for q in ("jam berapa", "buka", "selamat", "terima kasih")
        ):
            return ExtractedOrderItem(
                mentioned_name=clause,
                quantity=None,
                unit=None,
                quantity_unclear=True,
                unit_unclear=True,
                source_excerpt=clause,
            )
        return None

    def _to_decimal(self, value: str) -> Decimal | None:
        try:
            parsed = Decimal(value.replace(",", "."))
            return parsed if parsed > 0 else None
        except InvalidOperation:
            return None
