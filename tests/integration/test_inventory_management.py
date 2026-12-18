"""Integration tests for tenant-scoped stock management APIs."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from modules.inventory.application.services import InventoryService
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_owner(
    client: TestClient, *, email: str, full_name: str = "Owner", tenant_name: str = "Toko Uji"
) -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "rahasia123",
            "full_name": full_name,
            "tenant_name": tenant_name,
        },
    )
    assert resp.status_code == 200, resp.text
    return str(resp.json()["data"]["access_token"])


def _create_product(
    client: TestClient,
    token: str,
    *,
    sku: str,
    name: str = "Produk Uji",
    base_unit: str = "pcs",
    selling_unit: str = "pcs",
) -> dict[str, object]:
    resp = client.post(
        "/api/v1/products",
        headers=_headers(token),
        json={
            "sku": sku,
            "name": name,
            "base_unit": base_unit,
            "selling_unit": selling_unit,
            "status": "active",
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["product"]


def _dec(value: object) -> Decimal:
    return Decimal(str(value))


def test_owner_sets_and_adjusts_stock_with_unit_conversion(client: TestClient) -> None:
    """Stock can be set, adjusted with unit conversion, and audited."""
    token = _register_owner(client, email="stock-owner@test.test")
    product = _create_product(
        client,
        token,
        sku="INM001",
        name="Minyak Goreng 1 L",
        base_unit="botol",
        selling_unit="dus",
    )
    conversion = client.post(
        "/api/v1/products/unit-conversions",
        headers=_headers(token),
        json={
            "product_identifier": "INM001",
            "from_unit": "dus",
            "to_unit": "botol",
            "factor": 12,
        },
    )
    assert conversion.status_code == 200, conversion.text

    initial = client.get("/api/v1/inventory", headers=_headers(token))
    assert initial.status_code == 200, initial.text
    initial_data = initial.json()["data"]
    assert initial_data["meta"]["total"] == 1
    assert initial_data["summary"]["total_products"] == 1
    assert initial_data["summary"]["unrecorded_count"] == 1
    item = initial_data["items"][0]
    assert item["sku"] == "INM001"
    assert item["has_inventory_record"] is False
    assert item["stock_status"] == "unrecorded"
    assert item["available_quantity"] is None

    set_resp = client.put(
        f"/api/v1/inventory/{product['id']}",
        headers=_headers(token),
        json={"available_quantity": 24, "unit": "botol"},
    )
    assert set_resp.status_code == 200, set_resp.text
    set_data = set_resp.json()["data"]
    assert _dec(set_data["available_quantity"]) == Decimal("24")
    assert _dec(set_data["reserved_quantity"]) == Decimal("0")
    assert _dec(set_data["sellable_quantity"]) == Decimal("24")
    assert set_data["unit"] == "botol"
    assert set_data["is_fresh"] is True
    assert set_data["stock_status"] == "available"
    assert set_data["recorded_at"] is not None

    # +2 dus = +24 botol
    adjust_in = client.post(
        "/api/v1/inventory/INM001/adjust",
        headers=_headers(token),
        json={"delta": 2, "unit": "dus"},
    )
    assert adjust_in.status_code == 200, adjust_in.text
    assert _dec(adjust_in.json()["data"]["available_quantity"]) == Decimal("48")
    assert adjust_in.json()["data"]["unit"] == "botol"

    adjust_out = client.post(
        "/api/v1/inventory/INM001/adjust",
        headers=_headers(token),
        json={"delta": -12, "unit": "botol"},
    )
    assert adjust_out.status_code == 200, adjust_out.text
    assert _dec(adjust_out.json()["data"]["available_quantity"]) == Decimal("36")

    too_much = client.post(
        "/api/v1/inventory/INM001/adjust",
        headers=_headers(token),
        json={"delta": -100, "unit": "botol"},
    )
    assert too_much.status_code == 409
    assert too_much.json()["error"]["code"] == "INVENTORY_INSUFFICIENT_TO_REMOVE"

    zero = client.post(
        "/api/v1/inventory/INM001/adjust",
        headers=_headers(token),
        json={"delta": 0},
    )
    assert zero.status_code == 422
    assert zero.json()["error"]["code"] == "INVALID_STOCK_ADJUSTMENT"

    # Filters apply to the table while summary stays tenant-wide.
    filtered_out = client.get(
        "/api/v1/inventory?status=out_of_stock", headers=_headers(token)
    ).json()["data"]
    assert filtered_out["meta"]["total"] == 0
    assert filtered_out["summary"]["available_count"] == 1

    searched = client.get(
        "/api/v1/inventory?search=minyak", headers=_headers(token)
    ).json()["data"]
    assert searched["meta"]["total"] == 1
    assert searched["items"][0]["stock_status"] == "available"

    logs = client.get(
        "/api/v1/audit-logs?entity_type=inventory_record", headers=_headers(token)
    )
    assert logs.status_code == 200, logs.text
    actions = {item["action"] for item in logs.json()["data"]["items"]}
    assert {"inventory.stock_updated", "inventory.stock_adjusted"} <= actions


def test_stock_cannot_drop_below_reserved_or_change_unit(
    client: TestClient, db_session: Session
) -> None:
    """Reserved commitments block stock decreases and unit changes."""
    token = _register_owner(client, email="reserved-owner@test.test")
    product = _create_product(client, token, sku="STK001", base_unit="botol", selling_unit="botol")
    InventoryService(db_session).upsert_stock(
        product_id=UUID(str(product["id"])),
        available_quantity=Decimal("10"),
        reserved_quantity=Decimal("4"),
        unit="botol",
        recorded_at=datetime.now(UTC),
    )

    detail = client.get("/api/v1/inventory/STK001", headers=_headers(token))
    assert detail.status_code == 200, detail.text
    data = detail.json()["data"]
    assert _dec(data["available_quantity"]) == Decimal("10")
    assert _dec(data["reserved_quantity"]) == Decimal("4")
    assert _dec(data["sellable_quantity"]) == Decimal("6")

    below_reserved = client.put(
        f"/api/v1/inventory/{product['id']}",
        headers=_headers(token),
        json={"available_quantity": 3},
    )
    assert below_reserved.status_code == 409
    assert below_reserved.json()["error"]["code"] == "INVENTORY_BELOW_RESERVED"

    unit_locked = client.put(
        f"/api/v1/inventory/{product['id']}",
        headers=_headers(token),
        json={"available_quantity": 10, "unit": "dus"},
    )
    assert unit_locked.status_code == 409
    assert unit_locked.json()["error"]["code"] == "INVENTORY_UNIT_LOCKED"

    adjusted_below = client.post(
        f"/api/v1/inventory/{product['id']}/adjust",
        headers=_headers(token),
        json={"delta": -7, "unit": "botol"},
    )
    assert adjusted_below.status_code == 409
    assert adjusted_below.json()["error"]["code"] == "INVENTORY_BELOW_RESERVED"

    # Reducing to exactly the reserved quantity is allowed and becomes out of stock.
    at_reserved = client.put(
        f"/api/v1/inventory/{product['id']}",
        headers=_headers(token),
        json={"available_quantity": 4, "unit": "botol"},
    )
    assert at_reserved.status_code == 200, at_reserved.text
    result = at_reserved.json()["data"]
    assert _dec(result["available_quantity"]) == Decimal("4")
    assert _dec(result["sellable_quantity"]) == Decimal("0")
    assert result["stock_status"] == "out_of_stock"
    assert result["is_fresh"] is True


def test_inventory_status_detects_stale_and_unrecorded_products(
    client: TestClient, db_session: Session
) -> None:
    """Stale snapshots are flagged until refreshed; missing records are unrecorded."""
    token = _register_owner(client, email="fresh-owner@test.test")
    stale_product = _create_product(client, token, sku="OLD001", name="Produk Lama")
    fresh_product = _create_product(client, token, sku="NEW001", name="Produk Baru")
    InventoryService(db_session, max_age_minutes=1440).upsert_stock(
        product_id=UUID(str(stale_product["id"])),
        available_quantity=Decimal("5"),
        unit="pcs",
        recorded_at=datetime.now(UTC) - timedelta(days=3),
    )

    listing = client.get("/api/v1/inventory", headers=_headers(token)).json()["data"]
    assert listing["meta"]["total"] == 2
    assert listing["summary"] == {
        "total_products": 2,
        "available_count": 0,
        "out_of_stock_count": 0,
        "stale_count": 1,
        "unrecorded_count": 1,
    }
    by_sku = {item["sku"]: item for item in listing["items"]}
    assert by_sku["OLD001"]["stock_status"] == "stale"
    assert by_sku["OLD001"]["is_fresh"] is False
    assert by_sku["NEW001"]["stock_status"] == "unrecorded"

    stale_only = client.get(
        "/api/v1/inventory?status=stale", headers=_headers(token)
    ).json()["data"]
    assert [item["sku"] for item in stale_only["items"]] == ["OLD001"]
    unrecorded_only = client.get(
        "/api/v1/inventory?status=unrecorded", headers=_headers(token)
    ).json()["data"]
    assert [item["sku"] for item in unrecorded_only["items"]] == ["NEW001"]

    refreshed = client.put(
        f"/api/v1/inventory/{stale_product['id']}",
        headers=_headers(token),
        json={"available_quantity": 5, "unit": "pcs"},
    )
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["data"]["stock_status"] == "available"
    assert refreshed.json()["data"]["is_fresh"] is True

    after = client.get("/api/v1/inventory", headers=_headers(token)).json()["data"]
    assert after["summary"]["available_count"] == 1
    assert after["summary"]["stale_count"] == 0
    assert after["summary"]["unrecorded_count"] == 1
    assert fresh_product["sku"] == "NEW001"


def test_inventory_staff_is_read_only(
    client: TestClient, db_session: Session, fake_auth: FakeAuthGateway
) -> None:
    """Staff can view stock but cannot change it; unauthenticated callers get 401."""
    _, owner_token = seed_user(db_session, fake_auth, email="inv.owner@test.test", role=Role.OWNER)
    _, staff_token = seed_user(db_session, fake_auth, email="inv.staff@test.test", role=Role.STAFF)
    product = _create_product(client, owner_token, sku="RBAC001", name="Produk RBAC")

    assert client.get("/api/v1/inventory").status_code == 401
    staff_list = client.get("/api/v1/inventory", headers=_headers(staff_token))
    assert staff_list.status_code == 200, staff_list.text
    assert staff_list.json()["data"]["meta"]["total"] == 1

    owner_set = client.put(
        f"/api/v1/inventory/{product['id']}",
        headers=_headers(owner_token),
        json={"available_quantity": 8, "unit": "pcs"},
    )
    assert owner_set.status_code == 200, owner_set.text

    staff_set = client.put(
        f"/api/v1/inventory/{product['id']}",
        headers=_headers(staff_token),
        json={"available_quantity": 9, "unit": "pcs"},
    )
    assert staff_set.status_code == 403
    staff_adjust = client.post(
        f"/api/v1/inventory/{product['id']}/adjust",
        headers=_headers(staff_token),
        json={"delta": 1, "unit": "pcs"},
    )
    assert staff_adjust.status_code == 403


def test_inventory_is_tenant_scoped(client: TestClient) -> None:
    """Inventories of different tenants never leak or accept cross-tenant writes."""
    token_a = _register_owner(client, email="inv-a@test.test", tenant_name="Toko Stok A")
    token_b = _register_owner(client, email="inv-b@test.test", tenant_name="Toko Stok B")
    product_a = _create_product(client, token_a, sku="SAME-001", name="Produk A")
    product_b = _create_product(client, token_b, sku="SAME-001", name="Produk B")

    set_a = client.put(
        f"/api/v1/inventory/{product_a['id']}",
        headers=_headers(token_a),
        json={"available_quantity": 7, "unit": "pcs"},
    )
    assert set_a.status_code == 200, set_a.text

    list_b = client.get("/api/v1/inventory", headers=_headers(token_b)).json()["data"]
    assert list_b["meta"]["total"] == 1
    assert [item["product_id"] for item in list_b["items"]] == [product_b["id"]]
    assert list_b["items"][0]["stock_status"] == "unrecorded"
    assert list_b["summary"]["available_count"] == 0

    cross_get = client.get(f"/api/v1/inventory/{product_a['id']}", headers=_headers(token_b))
    assert cross_get.status_code == 404
    cross_put = client.put(
        f"/api/v1/inventory/{product_a['id']}",
        headers=_headers(token_b),
        json={"available_quantity": 1, "unit": "pcs"},
    )
    assert cross_put.status_code == 404
    cross_adjust = client.post(
        f"/api/v1/inventory/{product_a['id']}/adjust",
        headers=_headers(token_b),
        json={"delta": 1, "unit": "pcs"},
    )
    assert cross_adjust.status_code == 404

    list_a = client.get("/api/v1/inventory", headers=_headers(token_a)).json()["data"]
    assert list_a["items"][0]["product_id"] == product_a["id"]
    assert _dec(list_a["items"][0]["available_quantity"]) == Decimal("7")
    assert list_a["summary"]["available_count"] == 1
