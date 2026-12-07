"""Integration tests for Customer endpoints and CSV import."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from modules.customers.application.services import CustomerService
from modules.customers.domain.rules import CustomerLookupStatus
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def test_customer_csv_import_normalizes_detects_conflicts_and_rejects_duplicates(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    _, manager_token = seed_user(
        db_session,
        fake_auth,
        email="manager@orderdesk.test",
        role=Role.MANAGER,
    )
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="staff@orderdesk.test",
        role=Role.STAFF,
    )

    csv_content = (
        "customer_id,customer_name,whatsapp_number,status,default_delivery_address\n"
        "CUS001,Toko Makmur,0812-3456-7890,active,Jl. Merdeka No. 1\n"
        "CUS002,Toko Jaya,+62 812 3456 7890,active,Jl. Sudirman No. 2\n"
        "CUS001,Duplicate ID,081399998888,active,Jl. Lain\n"
        "CUS003,Bad Phone,123,active,Jl. X\n"
    )

    # Staff cannot import customers (RBAC)
    forbidden = client.post(
        "/api/v1/customers/import",
        headers={"Authorization": f"Bearer {staff_token}"},
        files={"file": ("customers.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert forbidden.status_code == 403

    # Manager imports CSV
    resp = client.post(
        "/api/v1/customers/import",
        headers={"Authorization": f"Bearer {manager_token}"},
        files={"file": ("customers.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["created"] == 2
    assert data["rejected"] == 2
    assert data["conflicts"] == 1
    assert len(data["errors"]) == 2

    # List & get by code (allowed for staff too)
    list_resp = client.get(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert list_resp.status_code == 200
    items = list_resp.json()["data"]["items"]
    assert len(items) == 2
    assert all(item["whatsapp_conflict"] is True for item in items)
    assert all(item["whatsapp_number"] == "+6281234567890" for item in items)

    detail_resp = client.get(
        "/api/v1/customers/CUS001",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert detail_resp.status_code == 200
    assert detail_resp.json()["data"]["name"] == "Toko Makmur"

    # Lookup detects conflict
    lookup = CustomerService(db_session).identify_by_whatsapp("081234567890")
    assert lookup.status == CustomerLookupStatus.CUSTOMER_CONFLICT
    assert lookup.customer is None
    assert len(lookup.matching_customer_ids) == 2
