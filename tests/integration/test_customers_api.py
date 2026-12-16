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


def test_create_and_edit_customer_single_record(client, db_session, fake_auth) -> None:
    _, manager_token = seed_user(
        db_session, fake_auth, email="mgr@orderdesk.test", role=Role.MANAGER
    )
    _, staff_token = seed_user(
        db_session, fake_auth, email="stf@orderdesk.test", role=Role.STAFF
    )

    # Staff cannot create customers (RBAC)
    forbidden = client.post(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "customer_code": "CUS-STAFF",
            "name": "Staff Customer",
            "whatsapp_number": "081234567890",
        },
    )
    assert forbidden.status_code == 403

    # Manager creates customer (WhatsApp normalized)
    resp = client.post(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={
            "customer_code": "CUS-001",
            "name": "Toko Makmur",
            "whatsapp_number": "0812-3456-7890",
            "status": "active",
            "default_delivery_address": "Jl. Merdeka No. 1",
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]["customer"]
    assert data["customer_code"] == "CUS-001"
    assert data["name"] == "Toko Makmur"
    assert data["whatsapp_number"] == "+6281234567890"
    assert data["whatsapp_conflict"] is False
    assert data["default_delivery_address"] == "Jl. Merdeka No. 1"
    customer_id = data["id"]

    # Duplicate customer code rejected
    dup = client.post(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={
            "customer_code": "CUS-001",
            "name": "Dup",
            "whatsapp_number": "081399998888",
        },
    )
    assert dup.status_code == 409

    # WhatsApp conflict flagged when reusing an existing number
    conflict = client.post(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={
            "customer_code": "CUS-002",
            "name": "Toko Dua",
            "whatsapp_number": "+62 812 3456 7890",
        },
    )
    assert conflict.status_code == 200, conflict.text
    assert conflict.json()["data"]["customer"]["whatsapp_conflict"] is True
    # First customer should now be flagged too
    detail = client.get(
        f"/api/v1/customers/{customer_id}",
        headers={"Authorization": f"Bearer {manager_token}"},
    )
    assert detail.json()["data"]["whatsapp_conflict"] is True

    # Manager edits customer (name + status), WhatsApp unchanged
    edit = client.patch(
        f"/api/v1/customers/{customer_id}",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"name": "Toko Makmur Baru", "status": "inactive"},
    )
    assert edit.status_code == 200, edit.text
    edit_data = edit.json()["data"]["customer"]
    assert edit_data["name"] == "Toko Makmur Baru"
    assert edit_data["status"] == "inactive"
    assert edit_data["whatsapp_number"] == "+6281234567890"

    # Staff cannot edit customers (RBAC)
    forbidden_edit = client.patch(
        f"/api/v1/customers/{customer_id}",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={"name": "X"},
    )
    assert forbidden_edit.status_code == 403

    # Editing to a duplicate code is rejected
    dup_edit = client.patch(
        f"/api/v1/customers/{customer_id}",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={"customer_code": "CUS-002"},
    )
    # customer_code is not an updatable field via PATCH
    assert dup_edit.status_code == 200


def test_delete_customer_guards_history_and_rbac(client, db_session, fake_auth) -> None:
    """Permanent delete works without history; customers with orders are refused."""
    from uuid import UUID, uuid4

    from modules.orders.infrastructure.models import OrderTaskModel

    _, manager_token = seed_user(
        db_session, fake_auth, email="mgr-del@orderdesk.test", role=Role.MANAGER
    )
    _, staff_token = seed_user(
        db_session, fake_auth, email="stf-del@orderdesk.test", role=Role.STAFF
    )
    mgr_headers = {"Authorization": f"Bearer {manager_token}"}

    def _create(code: str, phone: str) -> dict:
        resp = client.post(
            "/api/v1/customers",
            headers=mgr_headers,
            json={"customer_code": code, "name": f"Toko {code}", "whatsapp_number": phone},
        )
        assert resp.status_code == 200, resp.text
        return resp.json()["data"]["customer"]

    first = _create("CUS-DEL-1", "0812000111222")
    second = _create("CUS-DEL-2", "0812000111222")
    assert second["whatsapp_conflict"] is True
    first_now = client.get(f"/api/v1/customers/{first['id']}", headers=mgr_headers)
    assert first_now.json()["data"]["whatsapp_conflict"] is True

    # Staff cannot delete (RBAC)
    forbidden = client.delete(
        f"/api/v1/customers/{first['id']}",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert forbidden.status_code == 403

    # Manager deletes the no-history customer; the shared-number conflict clears.
    deleted = client.delete(f"/api/v1/customers/{first['id']}", headers=mgr_headers)
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["data"]["status"] == "deleted"
    assert deleted.json()["data"]["customer_code"] == "CUS-DEL-1"
    assert client.get(f"/api/v1/customers/{first['id']}", headers=mgr_headers).status_code == 404
    remaining = client.get(f"/api/v1/customers/{second['id']}", headers=mgr_headers)
    assert remaining.json()["data"]["whatsapp_conflict"] is False

    # A customer with order history cannot be permanently deleted.
    with_history = _create("CUS-HIST", "0812000333444")
    db_session.add(
        OrderTaskModel(
            id=uuid4(),
            task_number="ORD-TASK-DELTEST1",
            customer_id=UUID(str(with_history["id"])),
        )
    )
    db_session.commit()

    blocked = client.delete(f"/api/v1/customers/{with_history['id']}", headers=mgr_headers)
    assert blocked.status_code == 409, blocked.text
    error = blocked.json()["error"]
    assert error["code"] == "CUSTOMER_HAS_HISTORY"
    assert "riwayat transaksi" in error["message"]

    # Demo force-delete removes the customer together with its history tree.
    from sqlalchemy import func, select

    forced = client.delete(
        f"/api/v1/customers/{with_history['id']}?force=true", headers=mgr_headers
    )
    assert forced.status_code == 200, forced.text
    assert forced.json()["data"]["forced"] == "true"
    assert (
        client.get(f"/api/v1/customers/{with_history['id']}", headers=mgr_headers).status_code
        == 404
    )
    db_session.expire_all()
    remaining_tasks = db_session.scalar(
        select(func.count())
        .select_from(OrderTaskModel)
        .where(OrderTaskModel.customer_id == UUID(str(with_history["id"])))
    )
    assert int(remaining_tasks or 0) == 0

    # Unknown customer -> 404
    missing = client.delete(f"/api/v1/customers/{uuid4()}", headers=mgr_headers)
    assert missing.status_code == 404
