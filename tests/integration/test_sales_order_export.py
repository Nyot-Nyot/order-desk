"""Integration tests for Sales Order CSV export endpoint."""

import csv
import io
from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from modules.customers.infrastructure.models import CustomerModel
from modules.orders.infrastructure.models import SalesOrderItemModel, SalesOrderModel
from modules.products.infrastructure.models import ProductModel
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def _seed_sales_order(db_session: Session) -> str:
    customer = CustomerModel(
        customer_code="CUS-EXP",
        name="Export Customer",
        whatsapp_number="+6281234567890",
        status="active",
    )
    product = ProductModel(
        sku="SKU-EXP",
        name="Export Product",
        base_unit="pcs",
        selling_unit="box",
        status="active",
    )
    db_session.add_all([customer, product])
    db_session.flush()

    so_id = uuid4()
    so = SalesOrderModel(
        id=so_id,
        order_number="SO-EXP-0001",
        idempotency_key="idem-exp-1",
        order_task_id=uuid4(),
        quotation_id=uuid4(),
        confirmation_id=uuid4(),
        customer_id=customer.id,
        currency="IDR",
        subtotal_amount=Decimal("100000.00"),
        discount_amount=Decimal("0.00"),
        tax_amount=Decimal("0.00"),
        total_amount=Decimal("100000.00"),
        delivery_address="Jl. Raya No. 1",
        status="created",
    )
    item = SalesOrderItemModel(
        id=uuid4(),
        sales_order_id=so_id,
        product_id=product.id,
        sku="SKU-EXP",
        product_name="Export Product",
        quantity=Decimal("10"),
        unit="box",
        unit_price=Decimal("10000.00"),
        discount_amount=Decimal("0.00"),
        subtotal_amount=Decimal("100000.00"),
    )
    db_session.add_all([so, item])
    db_session.commit()
    return "SO-EXP-0001"


def test_sales_order_csv_export(
    client: TestClient, db_session: Session, fake_auth: FakeAuthGateway
) -> None:
    _, owner_token = seed_user(
        db_session, fake_auth, email="owner-export@test.test", role=Role.OWNER
    )
    _, staff_token = seed_user(
        db_session, fake_auth, email="stf-export@test.test", role=Role.STAFF
    )

    order_number = _seed_sales_order(db_session)

    # Staff can export (VIEW_ORDERS)
    resp = client.get(
        "/api/v1/orders/sales-orders/export",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"].startswith("text/csv")
    assert "attachment; filename=" in resp.headers.get("content-disposition", "")

    reader = csv.DictReader(io.StringIO(resp.text))
    rows = list(reader)
    assert len(rows) == 1
    assert rows[0]["order_number"] == order_number
    assert rows[0]["customer_id"] is not None
    assert rows[0]["status"] == "created"

    # Owner can export too
    resp2 = client.get(
        "/api/v1/orders/sales-orders/export",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert resp2.status_code == 200
