"""Grounded store Q&A: catalog, price, stock, and discount-policy answers.

Store-related questions ("ada apa saja?", "stok X ada?", "minta harga diskon")
are answered from real database records — active catalog, currently effective
price list, and the latest inventory snapshot — so the agent can reply without
inventing products, prices, or discounts. Discount requests always defer to the
store owner; the system never grants or fabricates a discount.
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.inventory.infrastructure.models import InventoryRecordModel
from modules.messaging.domain.customer_formatter import format_qty, format_rupiah
from modules.pricing.infrastructure.models import PriceListModel, ProductPriceModel
from modules.products.application.services import ProductService
from modules.products.infrastructure.models import ProductModel
from modules.tenants.infrastructure.models import TenantModel

# High-precision catalog-listing phrases (used to bypass AI classification).
_CATALOG_RE = re.compile(
    r"\b(?:ada\s+apa(?:\s+(?:saja|aja))?"
    r"|apa\s+(?:saja|aja)\s+(?:barang|produk|yang\s+(?:ada|dijual|tersedia))"
    r"|apa\s+yang\s+(?:ada|dijual|tersedia)"
    r"|(?:barang|produk)(?:nya)?\s+apa(?:\s+(?:saja|aja))?"
    r"(?:\s+(?:yang\s+)?(?:ada|dijual|tersedia))?"
    r"|(?:daftar|list)\s+(?:barang|produk|harga)(?:nya)?"
    r"|(?:berikan|beri|kasih|tampilkan|tunjukkan|lihat)\s+(?:saya\s+)?"
    r"(?:daftar\s+|list\s+|katalog\s+)?(?:barang|produk|harga)(?:nya)?"
    r"(?:\s+(?:yang\s+)?(?:ada|tersedia|dijual))?"
    r"|(?:yang\s+)?dijual\s+apa(?:\s+(?:saja|aja))?"
    r"|jual(?:an)?\s+apa(?:\s+(?:saja|aja))?"
    r"|katalog(?:nya)?"
    r"|stok\s+(?:apa|barang|produk))\b",
    re.IGNORECASE,
)
# Any store-related question (price, stock, catalog, discount) — used to answer
# grounded questions directly without an AI classification call and to decide
# whether a message is a store chat worth replying to.
_INQUIRY_RE = re.compile(
    r"\b(?:harga(?:nya)?|stok(?:nya)?|ready|tersedia|sedia|diskon|promo|"
    r"potongan\s+harga|katalog(?:nya)?|daftar\s+(?:barang|produk|harga)(?:nya)?|"
    r"list\s+(?:barang|produk|harga)(?:nya)?|jual(?:an)?\s+apa|menjual|"
    r"produk(?:nya)?\s+apa|barang(?:nya)?\s+apa|"
    r"apa\s+(?:saja|aja)\s+(?:barang|produk)|ada\s+apa)\b",
    re.IGNORECASE,
)
# Discount/promo requests — answered with official prices + owner referral.
_DISCOUNT_RE = re.compile(
    r"\b(?:diskon|promo|potongan\s+harga|harga\s+(?:khusus|murah|urah|bisa\s+kurang)"
    r"|minta\s+(?:harga\s+)?murah|kurangi\s+harga(?:nya)?|bisa\s+kurang(?:in)?\s+harga)\b",
    re.IGNORECASE,
)
# Capability/help questions ("apa saja yang bisa kamu lakukan?") get a short
# deterministic explanation of supported store tasks instead of silence/retry.
_HELP_RE = re.compile(
    r"\b(?:"
    r"apa\s+(?:(?:saja|aja)\s+)?(?:yang\s+)?(?:bisa|dapat)\s+"
    r"(?:kamu|anda|kalian)?\s*(?:lakukan|bantu)"
    r"|(?:kamu|anda|kalian)\s+(?:bisa|dapat)\s+(?:apa|bantu\s+apa)"
    r"|bisa\s+bantu\s+apa"
    r"|apa\s+fitur(?:mu|nya)?"
    r")\b",
    re.IGNORECASE,
)


# Common Indonesian question/filler words stripped before matching product tokens.
_MATCH_STOPWORDS = frozenset(
    {
        "ada",
        "adakah",
        "apa",
        "apakah",
        "saja",
        "aja",
        "dong",
        "ya",
        "yah",
        "kah",
        "kak",
        "kakak",
        "min",
        "admin",
        "toko",
        "barang",
        "barangnya",
        "produk",
        "produknya",
        "harga",
        "harganya",
        "stok",
        "stoknya",
        "berapa",
        "brp",
        "minta",
        "mau",
        "ingin",
        "diskon",
        "promo",
        "potongan",
        "bisa",
        "kurang",
        "kurangin",
        "khusus",
        "murah",
        "termurah",
        "terbaru",
        "tersedia",
        "ready",
        "sedia",
        "jual",
        "dijual",
        "jualan",
        "jualnya",
        "beli",
        "pesan",
        "order",
        "tanya",
        "nanya",
        "info",
        "informasi",
        "cek",
        "cekin",
        "lihat",
        "daftar",
        "list",
        "katalog",
        "yang",
        "dan",
        "atau",
        "untuk",
        "dengan",
        "sama",
        "di",
        "ke",
        "dari",
        "ini",
        "itu",
        "nya",
        "per",
        "satuan",
        "sekarang",
        "hari",
        "masih",
        "lagi",
        "kalau",
        "kalo",
        "klo",
        "gak",
        "ga",
        "nggak",
        "tidak",
        "enggak",
        "punya",
        "kamu",
        "anda",
        "saya",
        "aku",
        "kami",
        "kita",
        "boleh",
        "tolong",
        "mohon",
        "hallo",
        "halo",
        "hai",
        "pagi",
        "siang",
        "sore",
        "malam",
        "gan",
        "bang",
        "sis",
        "bro",
        "yg",
        "dgn",
        "utk",
        "sm",
        "sih",
        "deh",
        "nih",
        "tuh",
        "kok",
        "kan",
        "lah",
        "pun",
        "sudah",
        "udah",
        "dah",
        "belum",
        "kg",
        "liter",
        "karung",
        "dus",
        "sak",
        "pcs",
        "buah",
        "botol",
        "karton",
        "box",
        "pack",
        "kilogram",
        "gram",
        "ml",
    }
)
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _meaningful_tokens(text: str) -> set[str]:
    return {
        token
        for token in _TOKEN_RE.findall(text.lower())
        if len(token) >= 2 and token not in _MATCH_STOPWORDS
    }


@dataclass(frozen=True, slots=True)
class ProductFact:
    """Customer-facing facts about one catalog product."""

    name: str
    selling_unit: str
    price_text: str | None = None
    stock_text: str | None = None


class StoreQuestionService:
    """Builds grounded, deterministic answers for store-related inquiries."""

    def __init__(
        self,
        db: Session,
        products: ProductService | None = None,
        *,
        tenant: TenantModel | None = None,
    ) -> None:
        self._db = db
        self._products = products or ProductService(db, tenant=tenant)
        self._tenant = tenant

    # -- Intent detection --------------------------------------------------

    def is_catalog_request(self, message: str) -> bool:
        """Whether the message asks what the store sells (high-precision phrases)."""
        return bool(_CATALOG_RE.search(message))

    def is_discount_request(self, message: str) -> bool:
        """Whether the message asks for a discount, promo, or special price."""
        return bool(_DISCOUNT_RE.search(message))

    def is_help_request(self, message: str) -> bool:
        """Whether the message asks what the assistant can do."""
        return bool(_HELP_RE.search(message))

    def is_store_inquiry(self, message: str) -> bool:
        """Whether the message is a store-related question (catalog/price/stock/discount/help)."""
        return bool(
            _CATALOG_RE.search(message)
            or _DISCOUNT_RE.search(message)
            or _INQUIRY_RE.search(message)
            or _HELP_RE.search(message)
        )

    # -- Data access ---------------------------------------------------------

    def _prices_for(self, product_ids: list[UUID]) -> dict[UUID, tuple[Decimal, str]]:
        """Latest effective active price per product: (unit_price, currency)."""
        if not product_ids:
            return {}
        now = datetime.now(UTC)
        rows = self._db.execute(
            select(
                ProductPriceModel.product_id, ProductPriceModel.unit_price, PriceListModel.currency
            )
            .join(PriceListModel, ProductPriceModel.price_list_id == PriceListModel.id)
            .where(
                ProductPriceModel.product_id.in_(product_ids),
                ProductPriceModel.status == "active",
                PriceListModel.is_active.is_(True),
                ProductPriceModel.effective_from <= now,
                (ProductPriceModel.effective_to.is_(None))
                | (ProductPriceModel.effective_to >= now),
            )
            .order_by(ProductPriceModel.effective_from.desc())
        ).all()
        result: dict[UUID, tuple[Decimal, str]] = {}
        for product_id, unit_price, currency in rows:
            result.setdefault(product_id, (unit_price, currency))
        return result

    def _stock_for(self, product_ids: list[UUID]) -> dict[UUID, tuple[Decimal, str]]:
        """Latest inventory snapshot per product: (available - reserved, unit)."""
        if not product_ids:
            return {}
        rows = (
            self._db.execute(
                select(InventoryRecordModel)
                .where(InventoryRecordModel.product_id.in_(product_ids))
                .order_by(InventoryRecordModel.recorded_at.desc())
            )
            .scalars()
            .all()
        )
        result: dict[UUID, tuple[Decimal, str]] = {}
        for record in rows:
            if record.product_id not in result:
                result[record.product_id] = (
                    record.available_quantity - record.reserved_quantity,
                    record.unit,
                )
        return result

    def _facts(self, products: list[ProductModel]) -> list[ProductFact]:
        ids = [p.id for p in products]
        prices = self._prices_for(ids)
        stocks = self._stock_for(ids)
        facts: list[ProductFact] = []
        for product in products:
            price = prices.get(product.id)
            stock = stocks.get(product.id)
            price_text = (
                f"{format_rupiah(price[0], price[1])}/{product.selling_unit}" if price else None
            )
            stock_text: str | None = None
            if stock is not None:
                quantity = stock[0]
                stock_text = f"{format_qty(quantity)} {stock[1]}" if quantity > 0 else "stok habis"
            facts.append(
                ProductFact(
                    name=product.name,
                    selling_unit=product.selling_unit,
                    price_text=price_text,
                    stock_text=stock_text,
                )
            )
        return facts

    # -- Answer builders -----------------------------------------------------

    def _format_fact_line(self, index: int | None, fact: ProductFact) -> str:
        parts = [fact.name]
        if fact.price_text:
            parts.append(fact.price_text)
        if fact.stock_text:
            parts.append(f"stok {fact.stock_text}")
        body = " — ".join(parts[1:]) if len(parts) > 1 else ""
        prefix = f"{index}. " if index is not None else "- "
        return f"{prefix}{fact.name}{f' — {body}' if body else ''}"

    def _catalog_answer(self) -> str:
        products, _total = self._products.list_products(status="active", limit=10)
        if not products:
            return (
                "Halo! Katalog toko sedang kosong. Silakan hubungi pemilik toko "
                "untuk info ketersediaan produk."
            )
        facts = self._facts(products)
        lines = [self._format_fact_line(i, fact) for i, fact in enumerate(facts, start=1)]
        return (
            "Halo! Ini beberapa produk yang tersedia saat ini:\n"
            + "\n".join(lines)
            + "\n\nUntuk memesan, sebutkan nama produk + jumlah + satuan "
            "(contoh: beras premium 5 kg 2 karung)."
        )

    def _product_answer(self, products: list[ProductModel]) -> str:
        facts = self._facts(products)
        if len(facts) == 1:
            fact = facts[0]
            lines = [f'Halo! Info untuk produk "{fact.name}":']
            if fact.price_text:
                lines.append(f"- Harga resmi: {fact.price_text}")
            if fact.stock_text:
                lines.append(f"- Stok tersedia: {fact.stock_text}")
            lines.append("Mau pesan? Balas dengan jumlah + satuan ya (contoh: 2 karung).")
            return "\n".join(lines)
        lines = [self._format_fact_line(i, fact) for i, fact in enumerate(facts, start=1)]
        return (
            "Halo! Produk yang kami temukan:\n"
            + "\n".join(lines)
            + "\n\nSebutkan nama produk yang dimaksud beserta jumlah + satuannya ya."
        )

    def _find_products(self, message: str) -> list[ProductModel]:
        """Find active catalog products mentioned in a free-form customer message.

        Product search expects a short product query, while WhatsApp messages are
        full sentences ("harga beras premium berapa?"). We strip common Indonesian
        question/filler words and rank active products by token overlap with the
        product name, SKU, and aliases.
        """
        query_tokens = _meaningful_tokens(message)
        if query_tokens:
            all_products, _total = self._products.list_products(status="active", limit=200)
            scored: list[tuple[int, ProductModel]] = []
            for product in all_products:
                terms = [product.name, product.sku, *(a.alias for a in product.aliases)]
                product_tokens: set[str] = set()
                for term in terms:
                    product_tokens |= _meaningful_tokens(term or "")
                overlap = len(query_tokens & product_tokens)
                if overlap > 0:
                    scored.append((overlap, product))
            if scored:
                top = max(score for score, _ in scored)
                winners = [product for score, product in scored if score == top]
                return winners[:5]
        # Fall back to the repository search for exact short queries / SKUs.
        search = self._products.search_products(message, include_inactive=False)
        return [c.product for c in search.candidates[:5]]

    def _discount_answer(self, message: str) -> str:
        lines = [
            "Harga yang berlaku adalah harga resmi pada katalog kami dan tidak dapat "
            "diubah secara otomatis oleh sistem.",
            "Untuk permintaan diskon atau harga khusus, silakan ajukan langsung ke "
            "pemilik toko — beliau yang bisa menyetujui penawaran spesial.",
        ]
        candidates = self._find_products(message)[:3]
        if candidates:
            facts = self._facts(candidates)
            price_lines = [self._format_fact_line(None, fact) for fact in facts]
            lines.append("Harga resmi produk yang Anda tanyakan:")
            lines.extend(price_lines)
        lines.append("Ada produk lain yang bisa kami bantu?")
        return "\n".join(lines)

    def _help_answer(self) -> str:
        return (
            "Halo! Saya bisa bantu cek daftar barang, harga, stok, dan informasi "
            "diskon (permintaan diskon diteruskan ke pemilik toko), serta mencatat "
            "pesanan Anda. Contoh: 'daftar barang', 'harga beras premium', atau "
            "'pesan beras premium 5 kg 2 karung'."
        )

    # -- Entry point -----------------------------------------------------------

    def answer(self, message: str) -> str | None:
        """Build a grounded reply for a store-related message.

        Returns None when the message does not map to a supported store question
        (the caller then falls back to the fixed inquiry guidance).
        """
        if self.is_help_request(message):
            return self._help_answer()
        if self.is_discount_request(message):
            return self._discount_answer(message)
        if self.is_catalog_request(message):
            return self._catalog_answer()
        candidates = self._find_products(message)
        if candidates:
            return self._product_answer(candidates)
        if self.is_store_inquiry(message):
            return (
                "Maaf, produk yang Anda maksud belum tersedia di katalog kami. "
                "Balas 'daftar barang' untuk melihat produk yang tersedia saat ini."
            )
        return None
