"""Integration tests for automation policies settings endpoint."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def test_automation_policies_crud_and_rbac(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    _, owner_token = seed_user(
        db_session, fake_auth, email="owner-policy@test.test", role=Role.OWNER
    )
    _, manager_token = seed_user(
        db_session, fake_auth, email="mgr-policy@test.test", role=Role.MANAGER
    )
    _, staff_token = seed_user(
        db_session, fake_auth, email="stf-policy@test.test", role=Role.STAFF
    )

    # Staff cannot read policies
    assert (
        client.get(
            "/api/v1/settings/policies",
            headers={"Authorization": f"Bearer {staff_token}"},
        ).status_code
        == 403
    )

    # Owner creates a policy
    create_resp = client.put(
        "/api/v1/settings/policies/auto_approve_max_total",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "policy_value": {"amount": 5000000, "currency": "IDR"},
            "description": "Auto-approve orders up to 5 million IDR",
            "is_active": True,
        },
    )
    assert create_resp.status_code == 200, create_resp.text
    assert create_resp.json()["data"]["policy_key"] == "auto_approve_max_total"
    assert create_resp.json()["data"]["is_active"] is True

    # Manager can also upsert a policy
    manager_resp = client.put(
        "/api/v1/settings/policies/inventory_freshness_minutes",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={
            "policy_value": {"minutes": 1440},
            "description": "Inventory freshness window",
            "is_active": True,
        },
    )
    assert manager_resp.status_code == 200, manager_resp.text

    # Staff cannot upsert
    assert (
        client.put(
            "/api/v1/settings/policies/x",
            headers={"Authorization": f"Bearer {staff_token}"},
            json={"policy_value": {}},
        ).status_code
        == 403
    )

    # List policies (owner can read; staff is forbidden - asserted above)
    list_resp = client.get(
        "/api/v1/settings/policies",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert list_resp.status_code == 200, list_resp.text
    keys = {item["policy_key"] for item in list_resp.json()["data"]["items"]}
    assert "auto_approve_max_total" in keys
    assert "inventory_freshness_minutes" in keys

    # Toggle via update (set inactive)
    toggle_resp = client.put(
        "/api/v1/settings/policies/auto_approve_max_total",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "policy_value": {"amount": 5000000, "currency": "IDR"},
            "description": "Auto-approve orders up to 5 million IDR",
            "is_active": False,
        },
    )
    assert toggle_resp.status_code == 200
    assert toggle_resp.json()["data"]["is_active"] is False

    # Delete a policy (owner only)
    del_resp = client.delete(
        "/api/v1/settings/policies/inventory_freshness_minutes",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert del_resp.status_code == 200, del_resp.text

    # Staff cannot delete
    assert (
        client.delete(
            "/api/v1/settings/policies/auto_approve_max_total",
            headers={"Authorization": f"Bearer {staff_token}"},
        ).status_code
        == 403
    )

    # Deleted policy is gone
    list_resp2 = client.get(
        "/api/v1/settings/policies",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    keys2 = {item["policy_key"] for item in list_resp2.json()["data"]["items"]}
    assert "inventory_freshness_minutes" not in keys2
    assert "auto_approve_max_total" in keys2

    # Delete non-existent policy returns 404
    assert (
        client.delete(
            "/api/v1/settings/policies/does_not_exist",
            headers={"Authorization": f"Bearer {owner_token}"},
        ).status_code
        == 404
    )
