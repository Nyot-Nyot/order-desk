"""Idempotent demo dataset seeder aligned with PRD Section 4.2.

Seeds:
- 3 RBAC users (owner, manager, staff)
- 100 Indonesian B2B distributor products across 10 categories with aliases
- 20 customers (including VIP accounts, 1 inactive account, 1 WhatsApp conflict pair)
- General price list + 3 customer-specific price lists (including promo discounts)
- Global & product-specific unit conversion rules
- Inventory records (healthy stock, low stock, and stale stock cases)
- Representative sample conversations, order tasks, quotations, approvals, and a sales order
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import NAMESPACE_DNS, uuid5

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from modules.agent.infrastructure.mock_provider import DeterministicMockAIProvider
from modules.customers.infrastructure.models import CustomerModel
from modules.integrations.whatsapp.adapter import MockWhatsAppGateway
from modules.inventory.application.services import InventoryService
from modules.inventory.infrastructure.repositories import InventoryRepository
from modules.messaging.application.services import MessageIntakeService
from modules.orders.application.sales_orders import SalesOrderService
from modules.orders.application.services import OrderDraftService, OrderItemInput
from modules.pricing.application.services import PricingService
from modules.pricing.infrastructure.repositories import PricingRepository
from modules.products.application.services import ProductService
from modules.products.domain.rules import normalize_product_text
from modules.products.infrastructure.models import ProductAliasModel, ProductModel
from modules.quotations.application.services import QuotationService
from modules.quotations.domain.enums import ConfirmationDecision
from modules.users.infrastructure.models import UserModel
from modules.users.infrastructure.repositories import UserRepository
from shared.database.schema import create_all_tables
from shared.database.session import create_db_engine, create_session_factory
from shared.exceptions.errors import ConflictError
from shared.security.rbac import Role

# 10 B2B distributor categories x 10 variants = 100 SKUs
_CATEGORY_SPECS: list[tuple[str, str, str, str, Decimal, list[tuple[str, str, list[str]]]]] = [
    (
        "BR",
        "Sembako",
        "kg",
        "karung",
        Decimal("125000.00"),
        [
            ("Beras Premium 5 kg", "PadiMas", ["beras premium", "beras 5 kilo"]),
            ("Beras Medium 5 kg", "PadiMas", ["beras medium"]),
            ("Beras Ramos 10 kg", "SawahJaya", ["beras ramos 10kg"]),
            ("Beras Pandan Wangi 5 kg", "SawahJaya", ["pandan wangi"]),
            ("Beras Pulen 25 kg", "PadiMas", ["beras pulen 25kg"]),
            ("Beras Merah Organik 2 kg", "SehatTani", ["beras merah"]),
            ("Beras Ketan Putih 5 kg", "SehatTani", ["ketan putih"]),
            ("Beras Basmati 5 kg", "RoyalGrain", ["basmati"]),
            ("Beras Ekonomis 10 kg", "HematMart", ["beras ekonomis"]),
            ("Beras Super Kepala 20 kg", "PadiMas", ["beras kepala"]),
        ],
    ),
    (
        "MY",
        "Minyak Goreng",
        "botol",
        "dus",
        Decimal("185000.00"),
        [
            ("Minyak Goreng 1 L", "SuryaOil", ["minyak 1 liter", "minyak kuning"]),
            ("Minyak Goreng 2 L", "SuryaOil", ["minyak 2 liter", "minyak kuning"]),
            ("Minyak Goreng Pouch 1 L", "SuryaOil", ["minyak pouch 1l"]),
            ("Minyak Goreng Pouch 2 L", "SuryaOil", ["minyak pouch 2l"]),
            ("Minyak Goreng Premium 5 L", "GoldDrop", ["minyak jerigen 5l"]),
            ("Minyak Kelapa Murni 1 L", "CocoPure", ["minyak kelapa"]),
            ("Minyak Wijen 500 ml", "DapurChef", ["minyak wijen"]),
            ("Minyak Jagung 1 L", "GoldDrop", ["minyak jagung"]),
            ("Minyak Goreng Curah 18 L", "SuryaOil", ["minyak curah 18l"]),
            ("Minyak Zaitun 500 ml", "Mediterra", ["olive oil 500ml"]),
        ],
    ),
    (
        "GL",
        "Gula & Pemanis",
        "kg",
        "sak",
        Decimal("260000.00"),
        [
            ("Gula Pasir 1 kg", "ManisTebu", ["gula pasir", "gula putih", "gula 1 kilo"]),
            ("Gula Pasir 5 kg", "ManisTebu", ["gula 5 kilo"]),
            ("Gula Pasir Karung 50 kg", "ManisTebu", ["gula 50kg"]),
            ("Gula Aren Bubuk 500 g", "NiraAsli", ["gula aren"]),
            ("Gula Merah Cetak 1 kg", "NiraAsli", ["gula jawa"]),
            ("Gula Halus 500 g", "ManisTebu", ["gula halus"]),
            ("Gula Batu 1 kg", "NiraAsli", ["gula batu"]),
            ("Sirup Coco Pandan 460 ml", "SegarManis", ["sirup cocopandan"]),
            ("Sirup Melon 460 ml", "SegarManis", ["sirup melon"]),
            ("Kental Manis Kaleng 370 g", "SusuJaya", ["susu kental manis"]),
        ],
    ),
    (
        "TP",
        "Tepung & Bahan Kue",
        "kg",
        "sak",
        Decimal("195000.00"),
        [
            ("Tepung Terigu Protein Tinggi 1 kg", "CakraBoga", ["terigu tinggi"]),
            ("Tepung Terigu Protein Sedang 1 kg", "SegitigaEm", ["terigu sedang"]),
            ("Tepung Terigu Protein Rendah 1 kg", "KunciMas", ["terigu rendah"]),
            ("Tepung Beras 500 g", "RoseBrand", ["tepung beras"]),
            ("Tepung Ketan 500 g", "RoseBrand", ["tepung ketan"]),
            ("Tepung Tapioka 1 kg", "TaniMaju", ["aci", "kanji"]),
            ("Tepung Maizena 300 g", "BintangKue", ["maizena"]),
            ("Tepung Bumbu Serbaguna 250 g", "KriukChef", ["tepung bumbu"]),
            ("Mentega Putih 500 g", "BakePro", ["mentega putih"]),
            ("Margarin Serbaguna 200 g", "BlueGold", ["margarin 200g"]),
        ],
    ),
    (
        "MN",
        "Air & Minuman",
        "botol",
        "dus",
        Decimal("48000.00"),
        [
            ("Air Mineral 600 ml", "AquaPure", ["air 600ml", "aqua 600 ml"]),
            ("Air Mineral 1500 ml", "AquaPure", ["air 1500ml", "aqua besar"]),
            ("Air Mineral Gelas 240 ml", "AquaPure", ["air gelas"]),
            ("Air Mineral Galon 19 L", "AquaPure", ["air galon"]),
            ("Teh Melati Botol 350 ml", "TehNusa", ["teh botol 350ml"]),
            ("Teh Hijau Botol 500 ml", "TehNusa", ["teh hijau"]),
            ("Kopi Hitam Sachet 20 g", "KopiNusantara", ["kopi sachet"]),
            ("Kopi Susu Kaleng 240 ml", "KopiNusantara", ["kopi kaleng"]),
            ("Minuman Isotonik 500 ml", "HydroPlus", ["isotonik"]),
            ("Susu UHT Full Cream 1 L", "DairyFarm", ["susu uht 1l"]),
        ],
    ),
    (
        "MI",
        "Mi & Pasta",
        "pcs",
        "karton",
        Decimal("112000.00"),
        [
            ("Mi Instan Goreng 85 g", "IndoRasa", ["mie goreng"]),
            ("Mi Instan Soto 70 g", "IndoRasa", ["mie soto"]),
            ("Mi Instan Ayam Bawang 70 g", "IndoRasa", ["mie ayam bawang"]),
            ("Mi Instan Kari Ayam 72 g", "IndoRasa", ["mie kari"]),
            ("Mi Telur Kering 200 g", "BintangMi", ["mie telur"]),
            ("Bihun Jagung 160 g", "Padamu", ["bihun jagung"]),
            ("Soun Kaca 100 g", "Padamu", ["soun"]),
            ("Kwetiau Kering 200 g", "BintangMi", ["kwetiau"]),
            ("Spaghetti 500 g", "PastaPrima", ["spaghetti"]),
            ("Makaroni Pipa 500 g", "PastaPrima", ["makaroni"]),
        ],
    ),
    (
        "BM",
        "Bumbu & Saus",
        "botol",
        "dus",
        Decimal("140000.00"),
        [
            ("Kecap Manis 600 ml", "BangoHitam", ["kecap manis 600ml"]),
            ("Kecap Asin 600 ml", "BangoHitam", ["kecap asin"]),
            ("Saus Sambal 335 ml", "PedasMantap", ["saus sambal"]),
            ("Saus Tomat 335 ml", "PedasMantap", ["saus tomat"]),
            ("Saus Tiram 270 ml", "DapurChef", ["saus tiram"]),
            ("Garam Beryodium 500 g", "DolphinSalt", ["garam dapur"]),
            ("Kaldu Ayam Bubuk 250 g", "RasaKu", ["kaldu ayam"]),
            ("Kaldu Sapi Bubuk 250 g", "RasaKu", ["kaldu sapi"]),
            ("Merica Putih Bubuk 100 g", "RempahAsli", ["lada putih"]),
            ("Cuka Makan 300 ml", "DapurChef", ["cuka makan"]),
        ],
    ),
    (
        "SN",
        "Makanan Ringan",
        "pak",
        "dus",
        Decimal("96000.00"),
        [
            ("Biskuit Kelapa 300 g", "RenyahMart", ["biskuit kelapa"]),
            ("Wafer Cokelat 150 g", "RenyahMart", ["wafer cokelat"]),
            ("Keripik Kentang Original 68 g", "CrispTime", ["keripik kentang"]),
            ("Kacang Atom 200 g", "GarudaJaya", ["kacang atom"]),
            ("Kacang Kulit Panggang 400 g", "GarudaJaya", ["kacang kulit"]),
            ("Cokelat Batang 60 g", "ChocoDelight", ["cokelat batang"]),
            ("Permen Mint Kaleng 50 g", "FreshMint", ["permen mint"]),
            ("Crackers Gandum 250 g", "RenyahMart", ["crackers"]),
            ("Roti Tawar Kupas 400 g", "SariRoti", ["roti tawar"]),
            ("Selai Kacang 350 g", "NutriSpread", ["selai kacang"]),
        ],
    ),
    (
        "PR",
        "Perawatan Rumah",
        "botol",
        "dus",
        Decimal("165000.00"),
        [
            ("Sabun Cuci Piring Jeruk 750 ml", "KilapClean", ["sabun cuci piring"]),
            ("Detergen Bubuk 800 g", "BersihWangi", ["detergen 800g"]),
            ("Detergen Cair 750 ml", "BersihWangi", ["detergen cair"]),
            ("Pewangi Pakaian 900 ml", "HarumSegar", ["pewangi pakaian"]),
            ("Pembersih Lantai Lemon 780 ml", "KilapClean", ["pel lantai"]),
            ("Pemutih Pakaian 500 ml", "KilapClean", ["pemutih"]),
            ("Pembersih Kaca 500 ml", "KilapClean", ["pembersih kaca"]),
            ("Karbol Wangi Cemara 750 ml", "BersihWangi", ["karbol"]),
            ("Tisu Wajah 250 Sheet", "SoftCare", ["tisu wajah"]),
            ("Tisu Dapur Gulung 2 Roll", "SoftCare", ["tisu dapur"]),
        ],
    ),
    (
        "PK",
        "Perawatan Diri",
        "pcs",
        "karton",
        Decimal("150000.00"),
        [
            ("Sabun Mandi Cair 450 ml", "FreshBody", ["sabun cair"]),
            ("Sabun Mandi Batang 85 g", "FreshBody", ["sabun batang"]),
            ("Sampo Anti Ketombe 340 ml", "HairCare", ["sampo 340ml"]),
            ("Pasta Gigi Mint 190 g", "DentalFresh", ["odol 190g"]),
            ("Sikat Gigi Soft 3 Pack", "DentalFresh", ["sikat gigi"]),
            ("Deodoran Roll On 50 ml", "FreshBody", ["deodoran"]),
            ("Hand Sanitizer 500 ml", "CarePlus", ["hand sanitizer"]),
            ("Kapas Wajah 100 g", "SoftCare", ["kapas wajah"]),
            ("Cotton Bud 100 Stick", "SoftCare", ["cotton bud"]),
            ("Bedak Bayi 200 g", "BabySoft", ["bedak bayi"]),
        ],
    ),
]


def _meta_text_webhook(msg_id: str, sender_digits: str, text: str) -> dict[str, object]:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "demo-waba",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messages": [
                                {
                                    "id": msg_id,
                                    "from": sender_digits,
                                    "timestamp": "1733640000",
                                    "type": "text",
                                    "text": {"body": text},
                                }
                            ]
                        },
                    }
                ],
            }
        ],
    }


@dataclass(frozen=True, slots=True)
class DemoSeedSummary:
    """Counts of seeded entities returned for verification."""

    users: int
    products: int
    customers: int
    price_lists: int
    unit_conversions: int
    inventory_records: int
    order_tasks: int


def seed_demo_data(db: Session) -> DemoSeedSummary:
    """Seed deterministic 100-product, 20-customer demo dataset idempotently."""
    UserRepository(db).ensure_default_roles()

    demo_users = [
        ("owner@orderdesk.demo", "Budi Santoso (Owner)", Role.OWNER.value),
        ("manager@orderdesk.demo", "Siti Rahma (Manager)", Role.MANAGER.value),
        ("staff@orderdesk.demo", "Andi Pratama (Staff)", Role.STAFF.value),
    ]
    for email, full_name, role_id in demo_users:
        if UserRepository(db).get_by_email(email) is None:
            user_id = uuid5(NAMESPACE_DNS, f"orderdesk-demo:{email}")
            if db.bind is not None and db.bind.dialect.name == "postgresql":
                auth_row = db.execute(
                    text("select id from auth.users where email = :email"),
                    {"email": email},
                ).first()
                if auth_row is not None:
                    user_id = auth_row[0]
                else:
                    db.execute(
                        text(
                            "insert into auth.users (id, email) values (:id, :email) "
                            "on conflict (id) do nothing"
                        ),
                        {"id": user_id, "email": email},
                    )
            db.add(
                UserModel(
                    id=user_id,
                    email=email,
                    full_name=full_name,
                    role_id=role_id,
                    is_active=True,
                )
            )
    db.flush()

    products_by_sku: dict[str, ProductModel] = {}
    for prefix, category, base_unit, selling_unit, _base_price, entries in _CATEGORY_SPECS:
        for idx, (name, brand, aliases) in enumerate(entries, start=1):
            sku = f"{prefix}{idx:03d}"
            product = db.scalar(select(ProductModel).where(ProductModel.sku == sku))
            if product is None:
                product = ProductModel(
                    sku=sku,
                    name=name,
                    brand=brand,
                    description=f"{category} — {name}",
                    base_unit=base_unit,
                    selling_unit=selling_unit,
                    status="active",
                )
                db.add(product)
                db.flush()
            products_by_sku[sku] = product

            for alias_text in aliases:
                norm = normalize_product_text(alias_text)
                exists_alias = db.scalar(
                    select(ProductAliasModel).where(
                        ProductAliasModel.product_id == product.id,
                        ProductAliasModel.normalized_alias == norm,
                    )
                )
                if exists_alias is None:
                    db.add(
                        ProductAliasModel(
                            product_id=product.id,
                            alias=alias_text,
                            normalized_alias=norm,
                        )
                    )
    db.flush()

    customer_specs = [
        ("CUS001", "Toko Makmur", "+6281234567890", False, "active", "Jl. Merdeka 1, Jakarta"),
        ("CUS002", "UD Sumber Rejeki", "+6281234567891", False, "active", "Jl. Sudirman 45"),
        ("CUS003", "CV Maju Jaya", "+6281234567892", False, "active", "Jl. Diponegoro 12"),
        ("CUS004", "Toko Berkah Abadi", "+6281234567893", False, "active", "Jl. Ahmad Yani 88"),
        ("CUS005", "Minimarket Harmoni", "+6281234567894", False, "active", "Jl. Gatot Subroto"),
        ("CUS006", "Warung Sejahtera", "+6281234567895", False, "active", "Jl. Pemuda 9"),
        ("CUS007", "PT Sentosa Dist", "+6281234567896", False, "active", "Jl. Asia Afrika 3"),
        ("CUS008", "Toko Harapan Baru", "+6281234567897", False, "active", "Jl. Slamet Riyadi"),
        ("CUS009", "Koperasi Prima", "+6281234567898", False, "active", "Jl. Rasuna Said 7"),
        ("CUS010", "Grosir Nusantara", "+6281234567899", False, "active", "Jl. Basuki Rahmat"),
        ("CUS011", "Toko Amanah", "+6281300000011", False, "active", "Jl. Pahlawan 14"),
        ("CUS012", "Pasar Mini Ceria", "+6281300000012", False, "active", "Jl. Veteran 22"),
        ("CUS013", "UD Karya Mandiri", "+6281300000013", False, "active", "Jl. Serpong 10"),
        ("CUS014", "Toko Sinar Terang", "+6281300000014", False, "active", "Jl. Margonda 33"),
        ("CUS015", "CV Bintang 9", "+6281300000015", False, "active", "Jl. Kartini 5"),
        ("CUS016", "Toko Pelita Jaya", "+6281300000016", False, "active", "Jl. Imam Bonjol 6"),
        ("CUS017", "Minimarket Kita", "+6281300000017", False, "active", "Jl. Pettarani 40"),
        ("CUS018", "Toko Nonaktif", "+6281300000018", False, "inactive", "Jl. Lama 99"),
        ("CUS019", "Toko Kembar A", "+6281300000099", True, "active", "Jl. Kembar 1"),
        ("CUS020", "Toko Kembar B", "+6281300000099", True, "active", "Jl. Kembar 2"),
    ]
    customers_by_code: dict[str, CustomerModel] = {}
    for code, name, wa, conflict, status, addr in customer_specs:
        cust = db.scalar(select(CustomerModel).where(CustomerModel.customer_code == code))
        if cust is None:
            cust = CustomerModel(
                customer_code=code,
                name=name,
                whatsapp_number=wa,
                whatsapp_conflict=conflict,
                status=status,
                default_delivery_address=addr,
            )
            db.add(cust)
            db.flush()
        customers_by_code[code] = cust

    product_svc = ProductService(db)
    if not product_svc.list_unit_conversions():
        conversion_specs: list[tuple[str, str, Decimal, str | None]] = [
            ("dus", "botol", Decimal("12"), None),
            ("karton", "pcs", Decimal("24"), None),
            ("dus", "pak", Decimal("20"), None),
            ("sak", "kg", Decimal("25"), None),
            ("karung", "kg", Decimal("5"), "BR001"),
            ("dus", "botol", Decimal("24"), "MN001"),
        ]
        for from_u, to_u, factor, rule_sku in conversion_specs:
            product_svc.register_unit_conversion(
                from_unit=from_u,
                to_unit=to_u,
                factor=factor,
                product_identifier=rule_sku,
            )

    pricing_repo = PricingRepository(db)
    pricing = PricingService(db, repo=pricing_repo)
    now = datetime.now(UTC)
    if pricing_repo.get_price_list_by_code("GEN-2026") is None:
        gen_pl = pricing.create_price_list(
            code="GEN-2026",
            name="General B2B Price List",
            priority=100,
        )
        for prefix, _cat, _bu, selling_u, base_price, entries in _CATEGORY_SPECS:
            for idx, _entry in enumerate(entries, start=1):
                sku = f"{prefix}{idx:03d}"
                prod = products_by_sku[sku]
                pricing.set_product_price(
                    price_list_id=gen_pl.id,
                    product_id=prod.id,
                    selling_unit=selling_u,
                    unit_price=base_price + Decimal(idx * 5000),
                    effective_from=now - timedelta(days=30),
                )

    vip_configs = [
        ("VIP-CUS001", "VIP Price List Toko Makmur", "CUS001", Decimal("5.00")),
        ("VIP-CUS002", "VIP Price List Sumber Rejeki", "CUS002", Decimal("7.50")),
        ("PROMO-CUS003", "Promo Price List CV Maju Jaya", "CUS003", Decimal("10.00")),
    ]
    for pl_code, pl_name, cust_code, discount_pct in vip_configs:
        if pricing_repo.get_price_list_by_code(pl_code) is None:
            pl = pricing.create_price_list(
                code=pl_code,
                name=pl_name,
                customer_id=customers_by_code[cust_code].id,
                priority=10,
            )
            for sku in ("BR001", "MY001", "GL001", "MN001", "MI001"):
                prod = products_by_sku[sku]
                pricing.set_product_price(
                    price_list_id=pl.id,
                    product_id=prod.id,
                    selling_unit=prod.selling_unit,
                    unit_price=(Decimal("100000.00") if sku == "BR001" else Decimal("180000.00")),
                    discount_percent=discount_pct,
                    effective_from=now - timedelta(days=7),
                )

    inv_repo = InventoryRepository(db)
    inv = InventoryService(db, repo=inv_repo, product_service=product_svc)
    existing_orders, total_orders = OrderDraftService(db).list_orders(limit=10)
    stale_cutoff = now - timedelta(hours=12)
    for sku, prod in products_by_sku.items():
        if sku == "GL001":
            qty, rec_at = Decimal("6"), now
        elif sku == "PK010":
            qty, rec_at = Decimal("50"), now - timedelta(hours=72)
        else:
            qty, rec_at = Decimal("120"), now

        existing_rec = inv_repo.get_record(product_id=prod.id)
        if existing_rec is None:
            inv.upsert_stock(
                product_id=prod.id,
                available_quantity=qty,
                unit=prod.selling_unit,
                recorded_at=rec_at,
            )
        elif not existing_orders or (
            sku != "PK010"
            and (
                existing_rec.recorded_at
                if existing_rec.recorded_at.tzinfo is not None
                else existing_rec.recorded_at.replace(tzinfo=UTC)
            )
            < stale_cutoff
        ):
            existing_rec.available_quantity = qty
            if not existing_orders:
                existing_rec.reserved_quantity = Decimal("0")
            existing_rec.recorded_at = rec_at

    if not existing_orders:
        intake = MessageIntakeService(
            db,
            whatsapp=MockWhatsAppGateway(),
            ai_provider=DeterministicMockAIProvider(),
        )
        intake.process_webhook(
            _meta_text_webhook(
                "demo-wamid-001", "6281234567890", "Pesan Beras Premium 5 kg 3 karung"
            )
        )
        intake.process_webhook(
            _meta_text_webhook("demo-wamid-002", "6281234567890", "YA KONFIRMASI")
        )
        intake.process_webhook(
            _meta_text_webhook("demo-wamid-003", "6281234567891", "Pesan minyak kuning 2 dus")
        )

        draft_svc = OrderDraftService(db)
        high_task = draft_svc.create_structured_draft(
            customer_identifier="CUS003",
            items=[
                OrderItemInput(
                    product_query="BR001",
                    sku="BR001",
                    quantity=Decimal("60"),
                    unit="karung",
                )
            ],
        )
        qt = QuotationService(db).generate_quotation(str(high_task.id))
        QuotationService(db).send_quotation(str(qt.id))
        QuotationService(db).record_confirmation(
            str(qt.id),
            decision=ConfirmationDecision.CONFIRMED,
            idempotency_key=f"demo-conf-{qt.id}",
            raw_response="Setuju",
        )
        try:
            SalesOrderService(db).create_sales_order(str(high_task.id))
        except ConflictError:
            pass

        intake.process_webhook(
            _meta_text_webhook("demo-wamid-004", "6289999888777", "Halo mau order beras 2 karung")
        )
        _, total_orders = OrderDraftService(db).list_orders(limit=10)

    db.commit()
    return DemoSeedSummary(
        users=len(demo_users),
        products=len(products_by_sku),
        customers=len(customers_by_code),
        price_lists=1 + len(vip_configs),
        unit_conversions=len(product_svc.list_unit_conversions()),
        inventory_records=len(products_by_sku),
        order_tasks=total_orders,
    )


def main() -> None:
    """CLI entrypoint to seed demo data into configured DATABASE_URL."""
    parser = argparse.ArgumentParser(description="Seed the OrderDesk demo dataset.")
    parser.add_argument(
        "--skip-schema-create",
        action="store_true",
        help=(
            "Do not create tables from the ORM metadata. Use this in deployed "
            "environments where `scripts.migrate.py` owns the schema."
        ),
    )
    args = parser.parse_args()

    engine = create_db_engine()
    if not args.skip_schema_create:
        create_all_tables(engine)
    factory = create_session_factory(engine)
    with factory() as db:
        summary = seed_demo_data(db)
        print(f"Demo seed complete: {summary}")


if __name__ == "__main__":
    main()
