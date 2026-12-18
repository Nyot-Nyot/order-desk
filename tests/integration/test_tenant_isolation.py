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


def test_settings_user_management_is_tenant_scoped(
    client: TestClient, db_session, fake_auth
) -> None:
    """User management only covers the caller's own business accounts."""
    from shared.security.rbac import Role
    from tests.conftest import seed_user

    seed_user(db_session, fake_auth, email="demo.owner@orderdesk.test", role=Role.OWNER)
    seed_user(db_session, fake_auth, email="demo.staff@orderdesk.test", role=Role.STAFF)
    demo_token = fake_auth.sign_in_with_password(
        "demo.owner@orderdesk.test", "secret123"
    ).access_token

    new_token, _tenant, _name = _register_owner(
        client, email="new.owner@settings.test", full_name="New", tenant_name="Toko Baru"
    )

    # The demo owner still sees every account of the default tenant.
    demo_emails = {
        u["email"]
        for u in client.get("/api/v1/users", headers=_headers(demo_token)).json()["data"]["items"]
    }
    assert {"demo.owner@orderdesk.test", "demo.staff@orderdesk.test"} <= demo_emails

    # A brand-new owner sees only their own account — no demo staff.
    new_emails = {
        u["email"]
        for u in client.get("/api/v1/users", headers=_headers(new_token)).json()["data"]["items"]
    }
    assert new_emails == {"new.owner@settings.test"}

    # The new owner provisions staff inside their own tenant.
    created = client.post(
        "/api/v1/users",
        headers=_headers(new_token),
        json={
            "email": "staff.toko.baru@orderdesk.test",
            "password": "rahasia123",
            "full_name": "Staff Baru",
            "role": "staff",
        },
    )
    assert created.status_code == 200, created.text
    staff_id = created.json()["data"]["user"]["id"]

    demo_emails_after = {
        u["email"]
        for u in client.get("/api/v1/users", headers=_headers(demo_token)).json()["data"]["items"]
    }
    assert "staff.toko.baru@orderdesk.test" not in demo_emails_after
    new_emails_after = {
        u["email"]
        for u in client.get("/api/v1/users", headers=_headers(new_token)).json()["data"]["items"]
    }
    assert "demo.staff@orderdesk.test" not in new_emails_after
    assert "staff.toko.baru@orderdesk.test" in new_emails_after

    # Cross-tenant role changes are hidden (404), both directions.
    forbidden = client.patch(
        f"/api/v1/users/{staff_id}/role",
        headers=_headers(demo_token),
        json={"role": "manager"},
    )
    assert forbidden.status_code == 404
    allowed = client.patch(
        f"/api/v1/users/{staff_id}/role",
        headers=_headers(new_token),
        json={"role": "manager"},
    )
    assert allowed.status_code == 200, allowed.text


def test_policies_and_wa_settings_do_not_leak_to_new_tenants(
    client: TestClient, db_session, fake_auth
) -> None:
    """Automation policies and the demo WhatsApp bridge stay with the default tenant."""
    from shared.security.rbac import Role
    from tests.conftest import seed_user

    seed_user(db_session, fake_auth, email="demo.wa@orderdesk.test", role=Role.OWNER)
    demo_token = fake_auth.sign_in_with_password("demo.wa@orderdesk.test", "secret123").access_token
    new_token, _tenant, _name = _register_owner(
        client, email="new.wa@orderdesk.test", full_name="New", tenant_name="Toko WA Baru"
    )

    # Demo owner configures a web bridge for their store.
    put_demo = client.put(
        "/api/v1/dashboard/whatsapp-live",
        headers=_headers(demo_token),
        json={
            "whatsapp_mode": "web_bridge",
            "bridge_url": "https://bridge.example.com",
            "bridge_secret": "rahasia-bridge",
        },
    )
    assert put_demo.status_code == 200, put_demo.text

    status_demo = client.get(
        "/api/v1/dashboard/whatsapp-live", headers=_headers(demo_token)
    ).json()["data"]
    assert status_demo["whatsapp_mode"] == "web_bridge"
    assert status_demo["bridge_url"] == "https://bridge.example.com"

    # Demo owner saves an automation policy.
    put_policy = client.put(
        "/api/v1/settings/policies/booth_welcome",
        headers=_headers(demo_token),
        json={"policy_value": {"enabled": True}, "description": "Demo policy"},
    )
    assert put_policy.status_code == 200, put_policy.text
    demo_policies = client.get("/api/v1/settings/policies", headers=_headers(demo_token)).json()[
        "data"
    ]["items"]
    assert any(p["policy_key"] == "booth_welcome" for p in demo_policies)

    # New tenant: no policies, no demo bridge, no demo secrets.
    new_policies = client.get("/api/v1/settings/policies", headers=_headers(new_token)).json()[
        "data"
    ]["items"]
    assert new_policies == []

    status_new = client.get("/api/v1/dashboard/whatsapp-live", headers=_headers(new_token)).json()[
        "data"
    ]
    assert status_new["whatsapp_mode"] != "web_bridge"
    assert status_new["bridge_url"] is None
    assert status_new["has_bridge_secret"] is False

    # A policy saved by the new tenant is invisible to the demo owner.
    put_new_policy = client.put(
        "/api/v1/settings/policies/toko_barujam",
        headers=_headers(new_token),
        json={"policy_value": {"enabled": False}, "description": "Policy toko baru"},
    )
    assert put_new_policy.status_code == 200, put_new_policy.text
    demo_policies_after = client.get(
        "/api/v1/settings/policies", headers=_headers(demo_token)
    ).json()["data"]["items"]
    assert all(p["policy_key"] != "toko_barujam" for p in demo_policies_after)
