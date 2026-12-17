"""Phase 17: multi-tenancy isolation between independently registered owners."""

from fastapi.testclient import TestClient


def _register_owner(
    client: TestClient, *, email: str, full_name: str, tenant_name: str
) -> tuple[str, str, str]:
    """Register a business owner; return (access_token, tenant_id, tenant_name)."""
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
    user = resp.json()["data"]["user"]
    return resp.json()["data"]["access_token"], user["tenant_id"], user["tenant_name"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_registered_owners_are_fully_isolated(client: TestClient) -> None:
    """Two self-registered owners must not see each other's products, customers, or orders."""
    token_a, tenant_a, name_a = _register_owner(
        client, email="owner-a@test.test", full_name="Andi", tenant_name="Toko A"
    )
    token_b, tenant_b, name_b = _register_owner(
        client, email="owner-b@test.test", full_name="Budi", tenant_name="Toko B"
    )
    assert tenant_a != tenant_b
    assert name_a == "Toko A"
    assert name_b == "Toko B"

    # --- Products: same SKU allowed in both tenants, lists are isolated ---
    prod_a = client.post(
        "/api/v1/products",
        headers=_headers(token_a),
        json={
            "sku": "SKU-001",
            "name": "Beras A",
            "base_unit": "kg",
            "selling_unit": "karung",
            "status": "active",
        },
    )
    assert prod_a.status_code == 200, prod_a.text
    product_a = prod_a.json()["data"]["product"]

    prod_b = client.post(
        "/api/v1/products",
        headers=_headers(token_b),
        json={
            "sku": "SKU-001",
            "name": "Beras B",
            "base_unit": "kg",
            "selling_unit": "karung",
            "status": "active",
        },
    )
    assert prod_b.status_code == 200, prod_b.text
    product_b = prod_b.json()["data"]["product"]
    assert product_a["id"] != product_b["id"]

    list_a = client.get("/api/v1/products", headers=_headers(token_a)).json()["data"]["items"]
    list_b = client.get("/api/v1/products", headers=_headers(token_b)).json()["data"]["items"]
    assert {p["id"] for p in list_a} == {product_a["id"]}
    assert {p["id"] for p in list_b} == {product_b["id"]}

    # Cross-tenant detail access is hidden (404).
    assert (
        client.get(f"/api/v1/products/{product_b['id']}", headers=_headers(token_a)).status_code
        == 404
    )
    assert (
        client.get(f"/api/v1/products/{product_a['id']}", headers=_headers(token_b)).status_code
        == 404
    )

    # --- Customers: same code allowed per tenant, lists isolated ---
    cust_a = client.post(
        "/api/v1/customers",
        headers=_headers(token_a),
        json={
            "customer_code": "CUS-001",
            "name": "Pelanggan A",
            "whatsapp_number": "+628110000001",
            "status": "active",
        },
    )
    assert cust_a.status_code == 200, cust_a.text
    customer_a = cust_a.json()["data"]["customer"]

    cust_b = client.post(
        "/api/v1/customers",
        headers=_headers(token_b),
        json={
            "customer_code": "CUS-001",
            "name": "Pelanggan B",
            "whatsapp_number": "+628110000002",
            "status": "active",
        },
    )
    assert cust_b.status_code == 200, cust_b.text

    customers_a = client.get("/api/v1/customers", headers=_headers(token_a)).json()["data"]["items"]
    assert [c["id"] for c in customers_a] == [customer_a["id"]]
    assert (
        client.get(f"/api/v1/customers/{customer_a['id']}", headers=_headers(token_b)).status_code
        == 404
    )

    # --- Orders: A creates a draft; B cannot list or fetch it ---
    draft = client.post(
        "/api/v1/orders/drafts",
        headers=_headers(token_a),
        json={
            "customer_identifier": "CUS-001",
            "items": [
                {"product_query": "Beras A", "sku": "SKU-001", "quantity": 2, "unit": "karung"}
            ],
        },
    )
    assert draft.status_code == 200, draft.text
    order_a = draft.json()["data"]

    orders_b = client.get("/api/v1/orders", headers=_headers(token_b)).json()["data"]["items"]
    assert all(o["id"] != order_a["id"] for o in orders_b)
    assert (
        client.get(f"/api/v1/orders/{order_a['id']}", headers=_headers(token_b)).status_code == 404
    )

    orders_a = client.get("/api/v1/orders", headers=_headers(token_a)).json()["data"]["items"]
    assert any(o["id"] == order_a["id"] for o in orders_a)


def test_whatsapp_config_is_per_tenant(client: TestClient) -> None:
    """Each tenant saves its own WhatsApp Cloud config; statuses stay separate."""
    token_a, _tenant_a, _name_a = _register_owner(
        client, email="wa-a@test.test", full_name="Andi", tenant_name="Toko WA A"
    )
    token_b, _tenant_b, _name_b = _register_owner(
        client, email="wa-b@test.test", full_name="Budi", tenant_name="Toko WA B"
    )

    put_a = client.put(
        "/api/v1/dashboard/whatsapp-live",
        headers=_headers(token_a),
        json={
            "whatsapp_mode": "cloud",
            "whatsapp_access_token": "token-a",
            "whatsapp_phone_number_id": "111111",
            "whatsapp_app_secret": "secret-a",
            "whatsapp_verify_token": "verify-a",
        },
    )
    assert put_a.status_code == 200, put_a.text
    assert put_a.json()["data"]["phone_number_id"] == "111111"
    assert put_a.json()["data"]["cloud_configured"] is True

    # B has not configured anything yet: A's config must not leak into B's status.
    status_b = client.get("/api/v1/dashboard/whatsapp-live", headers=_headers(token_b))
    assert status_b.status_code == 200, status_b.text
    data_b = status_b.json()["data"]
    assert data_b["phone_number_id"] is None
    assert data_b["cloud_configured"] is False

    put_b = client.put(
        "/api/v1/dashboard/whatsapp-live",
        headers=_headers(token_b),
        json={
            "whatsapp_mode": "cloud",
            "whatsapp_access_token": "token-b",
            "whatsapp_phone_number_id": "222222",
            "whatsapp_app_secret": "secret-b",
            "whatsapp_verify_token": "verify-b",
        },
    )
    assert put_b.status_code == 200, put_b.text

    status_a = client.get("/api/v1/dashboard/whatsapp-live", headers=_headers(token_a)).json()[
        "data"
    ]
    assert status_a["phone_number_id"] == "111111"
    assert status_a["cloud_configured"] is True
