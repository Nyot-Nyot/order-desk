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
