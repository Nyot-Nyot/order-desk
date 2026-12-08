"""Performance benchmarks (PRD 10.2) and security hardening checks (TDD 13)."""

import time

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from apps.api.dependencies import get_whatsapp_gateway
from modules.customers.application.services import CustomerService
from modules.integrations.whatsapp.adapter import MockWhatsAppGateway
from scripts.seed_demo import seed_demo_data
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def test_prd_performance_targets_under_demo_load(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Verify PRD Section 10.2 latency targets on 100-product, 20-customer dataset."""
    seed_demo_data(db_session)
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="perf-owner@orderdesk.test",
        role=Role.OWNER,
    )
    headers = {"Authorization": f"Bearer {owner_token}"}

    # 1. Customer lookup <= 1.0s
    t0 = time.perf_counter()
    cust_res = CustomerService(db_session).identify_by_whatsapp("081234567890")
    t_cust = time.perf_counter() - t0
    assert cust_res.customer is not None
    assert t_cust <= 1.0, f"Customer lookup took {t_cust:.3f}s (> 1.0s)"

    # 2. Product search <= 2.0s
    t1 = time.perf_counter()
    search_resp = client.get("/api/v1/products/search?q=beras+premium", headers=headers)
    t_search = time.perf_counter() - t1
    assert search_resp.status_code == 200
    assert t_search <= 2.0, f"Product search took {t_search:.3f}s (> 2.0s)"

    # 3. Deterministic validation <= 2.0s
    t2 = time.perf_counter()
    draft_resp = client.post(
        "/api/v1/orders/drafts",
        headers=headers,
        json={
            "customer_identifier": "CUS001",
            "items": [
                {"product_query": "BR001", "sku": "BR001", "quantity": 2, "unit": "karung"},
                {"product_query": "MY001", "sku": "MY001", "quantity": 3, "unit": "dus"},
            ],
        },
    )
    t_val = time.perf_counter() - t2
    assert draft_resp.status_code == 200
    assert t_val <= 2.0, f"Deterministic validation took {t_val:.3f}s (> 2.0s)"
    task_id = draft_resp.json()["data"]["id"]

    # 4. Order detail retrieval <= 2.0s
    t3 = time.perf_counter()
    detail_resp = client.get(f"/api/v1/orders/{task_id}", headers=headers)
    t_detail = time.perf_counter() - t3
    assert detail_resp.status_code == 200
    assert t_detail <= 2.0, f"Order detail took {t_detail:.3f}s (> 2.0s)"

    # 5. Dashboard summary <= 2.0s
    t4 = time.perf_counter()
    summary_resp = client.get("/api/v1/dashboard/summary", headers=headers)
    t_summary = time.perf_counter() - t4
    assert summary_resp.status_code == 200
    assert t_summary <= 2.0, f"Dashboard summary took {t_summary:.3f}s (> 2.0s)"


def test_security_rbac_webhook_signature_and_append_only_audit(
    app: FastAPI,
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Verify TDD Section 13 auth, RBAC, webhook signature, and append-only audit guarantees."""
    seed_demo_data(db_session)
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="sec-staff@orderdesk.test",
        role=Role.STAFF,
    )
    staff_headers = {"Authorization": f"Bearer {staff_token}"}

    # 1. Protected routes reject missing Bearer token
    for path in (
        "/api/v1/auth/me",
        "/api/v1/dashboard/summary",
        "/api/v1/orders",
        "/api/v1/conversations",
        "/api/v1/approvals",
        "/api/v1/customers",
        "/api/v1/products",
        "/api/v1/audit-logs",
    ):
        assert client.get(path).status_code == 401

    # 2. Staff cannot access Manager/Owner master-data or approval endpoints
    csv_files = {"file": ("test.csv", b"sku,name,base_unit,selling_unit,status\n", "text/csv")}
    assert (
        client.post("/api/v1/products/import", headers=staff_headers, files=csv_files).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/customers/import",
            headers=staff_headers,
            files={"file": ("c.csv", b"customer_code,name,whatsapp_number\n", "text/csv")},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/products/BR001/aliases",
            headers=staff_headers,
            json={"alias": "beras staf"},
        ).status_code
        == 403
    )

    approvals = client.get("/api/v1/approvals?status=pending", headers=staff_headers).json()[
        "data"
    ]["items"]
    assert len(approvals) >= 1
    apr_id = approvals[0]["id"]
    assert (
        client.post(f"/api/v1/approvals/{apr_id}/approve", headers=staff_headers).status_code == 403
    )
    assert (
        client.post(f"/api/v1/approvals/{apr_id}/reject", headers=staff_headers).status_code == 403
    )

    # 3. Webhook signature & verification token enforcement
    app.dependency_overrides[get_whatsapp_gateway] = lambda: MockWhatsAppGateway(
        app_secret="top-secret-hmac"
    )
    bad_verify = client.get(
        "/api/v1/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "123"},
    )
    assert bad_verify.status_code == 401

    bad_sig = client.post(
        "/api/v1/webhooks/whatsapp",
        content=b"{}",
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=deadbeef"},
    )
    assert bad_sig.status_code == 401

    # 4. Audit logs expose zero mutation endpoints (append-only enforcement)
    audit_methods = {
        method
        for route in app.routes
        if getattr(route, "path", "").startswith("/api/v1/audit-logs")
        for method in getattr(route, "methods", set())
    }
    assert audit_methods <= {"GET", "HEAD", "OPTIONS"}
