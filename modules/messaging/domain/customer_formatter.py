"""Customer-facing Indonesian message formatters separating internal codes from WhatsApp replies.

Internal validation reasons, SKU codes, task numbers, and status enums remain preserved
on database records and audit logs for operators, while outbound customer messages use
clear product names, Rupiah formatting, and actionable prompts.
"""

from decimal import Decimal, InvalidOperation
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.orders.domain.rules import ValidationStatus
from modules.orders.infrastructure.models import OrderItemModel, OrderTaskModel
from modules.products.infrastructure.models import ProductModel
from modules.quotations.infrastructure.models import QuotationModel


def format_qty(value: Decimal | str | int | float) -> str:
    """Format quantities cleanly without trailing fractional zeroes."""
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return str(value)
    text = format(dec.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def format_rupiah(value: Decimal | str | int | float, currency: str = "IDR") -> str:
    """Format monetary amounts in friendly Indonesian Rupiah or fallback currency."""
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return f"{currency} {value}"

    quantized = dec.quantize(Decimal("0.01"))
    sign = "-" if quantized < 0 else ""
    abs_val = abs(quantized)
    whole, _, frac = f"{abs_val:.2f}".partition(".")
    grouped = f"{int(whole):,}".replace(",", ".")
    if currency.upper() == "IDR":
        if frac == "00":
            return f"{sign}Rp {grouped}"
        return f"{sign}Rp {grouped},{frac}"
    return f"{sign}{currency.upper()} {grouped},{frac}"


def _resolve_product_lookup(
    db: Session | None,
    items: list[OrderItemModel],
) -> tuple[dict[UUID, ProductModel], dict[str, ProductModel]]:
    if db is None or not items:
        return {}, {}

    product_ids = {item.product_id for item in items if item.product_id is not None}
    candidate_skus: set[str] = set()
    for item in items:
        raw_cands = (item.match_metadata or {}).get("candidate_skus")
        if isinstance(raw_cands, list):
            for sku in raw_cands:
                if isinstance(sku, str) and sku.strip():
                    candidate_skus.add(sku.strip())

    by_id: dict[UUID, ProductModel] = {}
    if product_ids:
        rows = db.scalars(select(ProductModel).where(ProductModel.id.in_(product_ids))).all()
        by_id = {row.id: row for row in rows}

    by_sku: dict[str, ProductModel] = {}
    if candidate_skus:
        rows = db.scalars(select(ProductModel).where(ProductModel.sku.in_(candidate_skus))).all()
        by_sku = {row.sku: row for row in rows}

    return by_id, by_sku


def format_customer_clarification_issues(
    task: OrderTaskModel,
    *,
    db: Session | None = None,
    product_names_by_sku: dict[str, str] | None = None,
) -> list[str]:
    """Translate technical draft validation reasons into friendly Indonesian customer prompts."""
    if task.draft is None:
        return []

    by_id, by_sku = _resolve_product_lookup(db, task.draft.items)
    prompts: list[str] = []

    for item in task.draft.items:
        if item.validation_status == ValidationStatus.VALID.value:
            continue

        matched_product = by_id.get(item.product_id) if item.product_id is not None else None
        display_name = matched_product.name if matched_product is not None else item.requested_name
        meta = item.match_metadata or {}
        reasons_joined = " ".join(item.validation_reasons).lower()

        raw_cands = meta.get("candidate_skus")
        if isinstance(raw_cands, list) and raw_cands:
            option_names: list[str] = []
            for idx, sku in enumerate(raw_cands[:5], start=1):
                sku_str = str(sku)
                prod_name = (
                    (product_names_by_sku or {}).get(sku_str)
                    or (by_sku[sku_str].name if sku_str in by_sku else None)
                    or item.requested_name
                )
                option_names.append(f"{idx}) {prod_name}")
            options_text = ", ".join(option_names)
            prompts.append(
                f"Untuk '{item.requested_name}', kami menemukan beberapa pilihan produk: "
                f"{options_text}. Mohon balas dengan nama produk pilihan Anda beserta "
                f"jumlah ({format_qty(item.requested_quantity)} {item.requested_unit})."
            )
            continue

        if item.validation_status == ValidationStatus.PARTIALLY_AVAILABLE.value:
            avail_raw = meta.get("sellable_quantity")
            avail_unit = str(
                meta.get("inventory_unit") or item.normalized_unit or item.requested_unit
            )
            avail_text = format_qty(str(avail_raw)) if avail_raw is not None else "terbatas"
            req_text = f"{format_qty(item.requested_quantity)} {item.requested_unit}"
            prompts.append(
                f"Stok {display_name} saat ini tersedia {avail_text} {avail_unit} "
                f"(permintaan Anda {req_text}). Apakah Bapak/Ibu bersedia lanjut dengan "
                f"jumlah {avail_text} {avail_unit}?"
            )
            continue

        if item.validation_status == ValidationStatus.SOURCE_UNAVAILABLE.value:
            prompts.append(
                f"Mohon maaf, ketersediaan stok untuk {display_name} sedang dicek ulang oleh "
                "tim gudang kami. Kami akan segera mengabari kembali."
            )
            continue

        if "conversion" in reasons_joined or "unit" in reasons_joined:
            target_unit = (
                matched_product.selling_unit if matched_product is not None else item.requested_unit
            )
            prompts.append(
                f"Untuk {display_name}, satuan '{item.requested_unit}' belum tersedia. "
                f"Mohon sebutkan pesanan dalam satuan '{target_unit}'."
            )
            continue

        if "price" in reasons_joined:
            prompts.append(
                f"Harga resmi untuk {display_name} sedang diperbarui oleh tim kami. "
                "Tim kami akan segera mengonfirmasi."
            )
            continue

        if matched_product is None:
            prompts.append(
                f"Produk '{item.requested_name}' belum kami temukan di katalog. "
                "Mohon sebutkan nama produk, merek, atau ukuran kemasan yang diinginkan."
            )
            continue

        prompts.append(
            f"Mohon konfirmasi ulang detail pesanan untuk {display_name} "
            f"({format_qty(item.requested_quantity)} {item.requested_unit})."
        )

    summary = task.draft.validation_summary or {}
    unclear_items = summary.get("unclear_items")
    if isinstance(unclear_items, list):
        for raw_unc in unclear_items:
            if not isinstance(raw_unc, dict):
                continue
            name = str(raw_unc.get("mentioned_name") or "produk ini").strip()
            qty = raw_unc.get("quantity")
            unit = raw_unc.get("unit")
            if qty is None and not unit:
                prompts.append(
                    f"Untuk '{name}', mohon informasikan jumlah dan satuannya (misal: 2 dus)."
                )
            elif qty is None:
                prompts.append(
                    f"Untuk '{name}', mohon informasikan berapa jumlah yang ingin dipesan."
                )
            else:
                prompts.append(
                    f"Untuk '{name}' ({format_qty(str(qty))}), mohon informasikan satuannya "
                    "(misal: dus, karung, botol, atau kg)."
                )

    unparsed = summary.get("unparsed_segments")
    if isinstance(unparsed, list):
        for seg in unparsed:
            seg_text = str(seg).strip()
            if seg_text:
                prompts.append(
                    f"Bagian '{seg_text}' belum dapat kami pahami. "
                    "Mohon tuliskan nama produk, jumlah, dan satuannya."
                )

    if not prompts:
        prompts.append("Mohon sebutkan nama produk, jumlah, dan satuan yang ingin dipesan.")
    return prompts


def _human_quotation_ref(quotation_number: str) -> str:
    """Strip internal ORD-TASK prefix from customer-facing quotation reference."""
    cleaned = quotation_number.replace("QT-ORD-TASK-", "QT-").replace("ORD-TASK-", "")
    return cleaned or quotation_number


def format_quotation_whatsapp_message(
    quotation: QuotationModel,
    *,
    customer_name: str | None = None,
) -> str:
    """Format a warm, SKU-free Indonesian quotation summary for WhatsApp."""
    greeting = f"Halo {customer_name}," if customer_name else "Halo Bapak/Ibu,"
    lines: list[str] = []
    for idx, item in enumerate(quotation.items_snapshot, start=1):
        name = str(item.get("product_name") or "Produk")
        qty = format_qty(str(item.get("quantity") or "0"))
        unit = str(item.get("unit") or "")
        unit_price = format_rupiah(str(item.get("unit_price") or "0"), quotation.currency)
        subtotal = format_rupiah(str(item.get("subtotal_amount") or "0"), quotation.currency)
        lines.append(f"{idx}. {name} — {qty} {unit} (× {unit_price}) = {subtotal}")

    total_str = format_rupiah(quotation.total_amount, quotation.currency)
    ref_code = _human_quotation_ref(quotation.quotation_number)
    return (
        f"{greeting}\n"
        "Berikut ringkasan penawaran pesanan Anda:\n\n"
        + "\n".join(lines)
        + f"\n\nTotal Pesanan: {total_str}\n"
        "Apakah rincian ini sudah sesuai?\n"
        "Balas 'Setuju' untuk langsung memproses pesanan, atau beri tahu jika ingin "
        "mengubah jumlah/produk.\n"
        f"(Ref. Penawaran: {ref_code})"
    )


def format_sales_order_confirmed_message(
    *,
    customer_name: str | None,
    order_number: str,
) -> str:
    """Format friendly Indonesian confirmation once a sales order is created."""
    greeting = f"Terima kasih {customer_name}!" if customer_name else "Terima kasih!"
    return (
        f"{greeting} Pesanan Anda sudah kami konfirmasi.\n"
        f"Nomor Pesanan: {order_number}\n"
        "Tim kami sedang menyiapkan pengiriman pesanan Anda."
    )


def format_approval_pending_message(*, customer_name: str | None) -> str:
    """Format polite Indonesian acknowledgment when an order awaits manager approval."""
    greeting = f"Terima kasih {customer_name}." if customer_name else "Terima kasih."
    return (
        f"{greeting} Konfirmasi pesanan Anda sudah kami terima dan saat ini sedang "
        "ditinjau sebentar oleh tim penanggung jawab kami. "
        "Kami akan segera mengabari setelah disetujui."
    )


def format_delivery_status_message(
    *,
    order_number: str,
    item_count: int,
    total_amount: Decimal,
    status: str,
    delivery_address: str | None = None,
    currency: str = "IDR",
) -> str:
    """Format an honest, deterministic delivery-status reply for a placed order."""
    status_label = {
        "created": "sediproses dan sedang disiapkan untuk dikirim",
        "delivered": "selesai — barang tercatat sudah diterima",
    }.get(status, f"dalam status {status}")
    lines = [
        "Halo! Berikut status pesanan Anda:",
        f"- Nomor Pesanan: {order_number}",
        f"- Item: {item_count} produk, total {format_rupiah(total_amount, currency)}",
        f"- Status: {status_label}",
    ]
    if delivery_address:
        lines.append(f"- Alamat pengiriman: {delivery_address}")
    lines.append(
        "Tim kami akan mengabari jadwal pengirimannya. "
        "Balas 'barang sudah diterima' jika pesanan sudah sampai di tempat Anda."
    )
    return "\n".join(lines)


def format_delivery_confirmed_message(
    *,
    customer_name: str | None,
    order_number: str,
) -> str:
    """Format the thank-you reply when a customer confirms goods receipt."""
    greeting = f"Terima kasih {customer_name}!" if customer_name else "Terima kasih!"
    return (
        f"{greeting} Pesanan {order_number} kami tandai sudah diterima. "
        "Senang bisa melayani Anda — jangan ragu memesan lagi kapan saja!"
    )


def format_inquiry_guidance_message() -> str:
    """Fixed catalog-guidance reply for price/stock inquiries (no AI, no hallucination)."""
    return (
        "Halo! Untuk mengecek harga atau stok, tuliskan nama produknya ya. "
        "Contoh: 'harga minyak goreng 1 liter' atau 'stok beras premium 5 kg'. "
        "Kalau siap memesan, langsung sebutkan produk, jumlah, dan satuannya "
        "(misal: 'pesan beras premium 5 kg 2 karung')."
    )


def format_no_active_quotation_message() -> str:
    """Reply when a customer tries to confirm/cancel but nothing is pending."""
    return (
        "Halo! Saat ini tidak ada penawaran atau pesanan yang menunggu konfirmasi Anda. "
        "Silakan kirim detail pesanan baru (contoh: 'pesan beras premium 5 kg 2 karung')."
    )


def format_resume_review_message() -> str:
    """Reply when a customer's clarification re-validates into a non-customer state.

    Happens e.g. when the inventory snapshot is too stale to confirm stock: the
    order moves to human review, and the customer must still hear what happens
    next instead of being left in silence.
    """
    return (
        "Terima kasih atas konfirmasinya. Pesanan Anda saat ini sedang ditinjau "
        "oleh tim kami karena data stok perlu diverifikasi ulang. "
        "Kami akan segera mengabari hasilnya — mohon menunggu sebentar ya."
    )


def format_ambiguous_order_nudge_message() -> str:
    """One-time clarification nudge for new visitors whose message looks like an
    order but the AI cannot extract actionable details from."""
    return (
        "Halo! Kami siap membantu pesanan Anda. Mohon sebutkan nama produk, "
        "jumlah, dan satuannya dalam satu pesan. "
        "Contoh: beras premium 5 kg 2 karung."
    )


def format_clarification_retry_message() -> str:
    """Reply when a clarification answer still lacks complete item details."""
    return (
        "Terima kasih. Mohon lengkapi detail pesanan dalam satu pesan: "
        "nama produk, jumlah, dan satuannya. "
        "Contoh: beras premium 5 kg 2 karung."
    )


def format_onboarding_followup_message() -> str:
    """Follow-up prompt when a visitor keeps ordering without giving a store name."""
    return (
        "Pesanan Anda sudah kami catat. Satu langkah lagi: mohon balas pesan ini "
        "hanya dengan *Nama Toko / Perusahaan* Anda (satu baris saja), supaya akun "
        "toko langsung aktif dan pesanan bisa kami proses."
    )


def format_unknown_customer_message(*, reason: str | None) -> str:
    """Format friendly onboarding prompt for unrecognized or conflicted WhatsApp numbers."""
    lowered = (reason or "").lower()
    if "conflict" in lowered:
        return (
            "Halo! Terima kasih sudah menghubungi kami.\n"
            "Nomor WhatsApp ini tercatat pada lebih dari satu akun toko di sistem kami.\n"
            "Mohon balas dengan *Nama Toko / Perusahaan* Anda agar pesanan dapat "
            "langsung kami proses."
        )
    if "inactive" in lowered or "blocked" in lowered:
        return (
            "Halo! Terima kasih sudah menghubungi kami.\n"
            "Akun Anda saat ini memerlukan verifikasi singkat oleh tim kami. "
            "Tim admin kami akan segera membantu melanjutkan pesanan Anda."
        )
    return (
        "Halo! Terima kasih sudah menghubungi kami.\n"
        "Nomor WhatsApp ini belum terdaftar sebagai pelanggan tetap kami.\n\n"
        "Agar pesanan Anda bisa segera kami proses, mohon balas pesan ini dengan:\n"
        "- Nama Toko / Perusahaan\n"
        "- Nama Pemesan & Alamat Pengiriman\n\n"
        "Tim kami akan segera memverifikasi akun Anda."
    )
