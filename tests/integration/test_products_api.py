"""Integration tests for Product catalog, CSV import, aliases, and ambiguity detection."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def test_product_import_search_aliases_and_ambiguity(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="owner@orderdesk.test",
        role=Role.OWNER,
    )
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="staff@orderdesk.test",
        role=Role.STAFF,
    )

    csv_content = (
        "sku,product_name,brand,description,base_unit,selling_unit,product_status,aliases\n"
        "BR001,Beras Premium 5 kg,Cap Jago,Pulen,kg,karung,active,beras premium|beras 5 kilo\n"
        "MY001,Minyak Goreng 1 L,Bimoli,Minyak sawit,liter,dus,active,minyak 1 liter\n"
        "MY002,Minyak Goreng 2 L,Bimoli,Minyak sawit,liter,dus,active,minyak 2 liter\n"
        "BR001,Duplicate SKU,X,Dup,kg,karung,active,\n"
        "BAD01,Invalid Status,X,Desc,kg,karung,unknown_status,\n"
    )

    # Staff cannot import products
    forbidden = client.post(
        "/api/v1/products/import",
        headers={"Authorization": f"Bearer {staff_token}"},
        files={"file": ("products.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert forbidden.status_code == 403

    # Owner imports catalog
    import_resp = client.post(
        "/api/v1/products/import",
        headers={"Authorization": f"Bearer {owner_token}"},
        files={"file": ("products.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert import_resp.status_code == 200
    import_data = import_resp.json()["data"]
    assert import_data["created"] == 3
    assert import_data["rejected"] == 2
    assert len(import_data["errors"]) == 2

    # Search by alias finds exact SKU
    alias_search = client.get(
        "/api/v1/products/search",
        params={"q": "beras 5 kilo"},
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert alias_search.status_code == 200
    search_data = alias_search.json()["data"]
    assert search_data["is_ambiguous"] is False
    assert len(search_data["candidates"]) == 1
    assert search_data["candidates"][0]["product"]["sku"] == "BR001"
    assert search_data["candidates"][0]["match_type"] == "exact_alias"

    # Adding the same alias "minyak" to two SKUs flags ambiguity
    alias1 = client.post(
        "/api/v1/products/MY001/aliases",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"alias": "minyak kuning"},
    )
    assert alias1.status_code == 200
    assert alias1.json()["data"]["is_ambiguous"] is False

    alias2 = client.post(
        "/api/v1/products/MY002/aliases",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"alias": "Minyak Kuning"},
    )
    assert alias2.status_code == 200
    assert alias2.json()["data"]["is_ambiguous"] is True
    assert alias2.json()["data"]["ambiguous_with_skus"] == ["MY001"]

    # Searching ambiguous alias returns both candidates and is_ambiguous=True
    ambiguous_search = client.get(
        "/api/v1/products/search",
        params={"q": "minyak kuning"},
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert ambiguous_search.status_code == 200
    amb_data = ambiguous_search.json()["data"]
    assert amb_data["is_ambiguous"] is True
    assert {c["product"]["sku"] for c in amb_data["candidates"]} == {"MY001", "MY002"}

    # Get product detail by SKU
    detail = client.get(
        "/api/v1/products/BR001",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert detail.status_code == 200
    assert len(detail.json()["data"]["aliases"]) == 2


def test_create_and_edit_product_single_record(client, db_session, fake_auth) -> None:
    _, owner_token = seed_user(
        db_session, fake_auth, email="owner2@orderdesk.test", role=Role.OWNER
    )
    _, staff_token = seed_user(
        db_session, fake_auth, email="stf2@orderdesk.test", role=Role.STAFF
    )

    # Staff cannot create products (RBAC)
    forbidden = client.post(
        "/api/v1/products",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "sku": "STF-001",
            "name": "Staff Product",
            "base_unit": "pcs",
            "selling_unit": "box",
        },
    )
    assert forbidden.status_code == 403

    # Owner creates product (units normalized)
    resp = client.post(
        "/api/v1/products",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "sku": "MG-001",
            "name": "Minyak Goreng 1 Liter",
            "brand": "Bimoli",
            "description": "Cooking oil",
            "base_unit": "liter",
            "selling_unit": "dus",
            "status": "active",
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]["product"]
    assert data["sku"] == "MG-001"
    assert data["name"] == "Minyak Goreng 1 Liter"
    assert data["brand"] == "Bimoli"
    assert data["base_unit"] == "liter"
    assert data["selling_unit"] == "dus"
    assert data["status"] == "active"
    product_id = data["id"]

    # Duplicate SKU rejected
    dup = client.post(
        "/api/v1/products",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "sku": "MG-001",
            "name": "Dup",
            "base_unit": "pcs",
            "selling_unit": "box",
        },
    )
    assert dup.status_code == 409

    # Owner edits product (name + status), SKU unchanged
    edit = client.patch(
        f"/api/v1/products/{product_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"name": "Minyak Goreng 1L Baru", "status": "inactive"},
    )
    assert edit.status_code == 200, edit.text
    edit_data = edit.json()["data"]["product"]
    assert edit_data["name"] == "Minyak Goreng 1L Baru"
    assert edit_data["sku"] == "MG-001"
    assert edit_data["status"] == "inactive"

    # Staff cannot edit products (RBAC)
    forbidden_edit = client.patch(
        f"/api/v1/products/{product_id}",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={"name": "X"},
    )
    assert forbidden_edit.status_code == 403

    # Invalid status rejected
    bad_status = client.patch(
        f"/api/v1/products/{product_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"status": "not_a_status"},
    )
    assert bad_status.status_code == 422
