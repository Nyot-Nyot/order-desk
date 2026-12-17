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


def test_whatsapp_runtime_bridge_secret_is_masked_and_preserved(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """The bridge secret must never be returned by the settings API.

    Regression: the live settings page rendered the raw ``bridge_secret``
    from ``whatsapp_runtime_config`` in the automation-policies table.
    Saving an unchanged (masked) value back must preserve the real secret.
    """
    from modules.integrations.whatsapp.runtime import WHATSAPP_RUNTIME_POLICY_KEY
    from modules.settings.infrastructure.repositories import AutomationPolicyRepository

    _, owner_token = seed_user(
        db_session, fake_auth, email="owner-runtime@test.test", role=Role.OWNER
    )
    real_secret = "super-secret-bridge-value-123"

    put_resp = client.put(
        f"/api/v1/settings/policies/{WHATSAPP_RUNTIME_POLICY_KEY}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "policy_value": {
                "whatsapp_mode": "web_bridge",
                "bridge_url": "https://bridge.example.com",
                "bridge_secret": real_secret,
            },
            "description": "Runtime WhatsApp bridge settings",
            "is_active": True,
        },
    )
    assert put_resp.status_code == 200, put_resp.text
    assert real_secret not in put_resp.text
    assert put_resp.json()["data"]["policy_value"]["bridge_secret"] == "***"

    list_resp = client.get(
        "/api/v1/settings/policies",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert list_resp.status_code == 200, list_resp.text
    assert real_secret not in list_resp.text

    # Simulate the settings UI saving the masked value back unchanged.
    resave_resp = client.put(
        f"/api/v1/settings/policies/{WHATSAPP_RUNTIME_POLICY_KEY}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "policy_value": {
                "whatsapp_mode": "web_bridge",
                "bridge_url": "https://bridge.example.com",
                "bridge_secret": "***",
            },
            "description": "Runtime WhatsApp bridge settings",
            "is_active": True,
        },
    )
    assert resave_resp.status_code == 200, resave_resp.text
    assert real_secret not in resave_resp.text

    db_session.expire_all()
    stored = AutomationPolicyRepository(db_session).get_by_key(WHATSAPP_RUNTIME_POLICY_KEY)
    assert stored is not None
    assert stored.policy_value["bridge_secret"] == real_secret


def test_whatsapp_cloud_credentials_self_setup_and_masking(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Owner can save Meta Cloud credentials from the dashboard (no script/env redeploy).

    Secrets must be masked in the policies API, blank resubmission must preserve
    stored secrets, and live status must report the cloud as configured.
    """
    _, owner_token = seed_user(
        db_session, fake_auth, email="owner-cloud@test.test", role=Role.OWNER
    )
    headers = {"Authorization": f"Bearer {owner_token}"}
    access_token = "EAAG-meta-access-token-value"
    app_secret = "meta-app-secret-value"

    put_resp = client.put(
        "/api/v1/dashboard/whatsapp-live",
        headers=headers,
        json={
            "whatsapp_mode": "cloud",
            "whatsapp_access_token": access_token,
            "whatsapp_phone_number_id": "1234567890",
            "whatsapp_app_secret": app_secret,
            "whatsapp_verify_token": "orderdesk-verify-token",
        },
    )
    assert put_resp.status_code == 200, put_resp.text
    data = put_resp.json()["data"]
    assert data["whatsapp_mode"] == "cloud"
    assert data["cloud_configured"] is True
    assert data["connected"] is True
    assert data["has_access_token"] is True
    assert data["has_app_secret"] is True
    assert data["phone_number_id"] == "1234567890"
    assert access_token not in put_resp.text
    assert app_secret not in put_resp.text

    list_resp = client.get("/api/v1/settings/policies", headers=headers)
    assert list_resp.status_code == 200, list_resp.text
    assert access_token not in list_resp.text
    assert app_secret not in list_resp.text

    # Re-saving with masked/blank secrets preserves the stored credentials.
    resave_resp = client.put(
        "/api/v1/dashboard/whatsapp-live",
        headers=headers,
        json={
            "whatsapp_mode": "cloud",
            "whatsapp_access_token": "***",
            "whatsapp_app_secret": "***",
        },
    )
    assert resave_resp.status_code == 200, resave_resp.text
    assert resave_resp.json()["data"]["cloud_configured"] is True
