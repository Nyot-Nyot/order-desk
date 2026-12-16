"""Integration tests for user/role management endpoint."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def test_users_list_and_role_update_rbac(
    client: TestClient, db_session: Session, fake_auth: FakeAuthGateway
) -> None:
    _, owner_token = seed_user(
        db_session, fake_auth, email="owner-users@test.test", role=Role.OWNER
    )
    _, manager_token = seed_user(
        db_session, fake_auth, email="mgr-users@test.test", role=Role.MANAGER
    )
    _, staff_token = seed_user(db_session, fake_auth, email="stf-users@test.test", role=Role.STAFF)

    # Staff cannot list users (RBAC)
    assert (
        client.get("/api/v1/users", headers={"Authorization": f"Bearer {staff_token}"}).status_code
        == 403
    )

    # Staff cannot update roles (RBAC) - assert BEFORE any role is mutated
    staff_user_id = None
    list_resp = client.get("/api/v1/users", headers={"Authorization": f"Bearer {owner_token}"})
    assert list_resp.status_code == 200, list_resp.text
    users = list_resp.json()["data"]["items"]
    staff_user = next(u for u in users if u["role"] == Role.STAFF)
    staff_user_id = staff_user["id"]

    staff_patch_resp = client.patch(
        f"/api/v1/users/{staff_user_id}/role",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={"role": "owner"},
    )
    assert staff_patch_resp.status_code == 403, staff_patch_resp.text

    # Manager can list users
    mgr_list = client.get("/api/v1/users", headers={"Authorization": f"Bearer {manager_token}"})
    assert mgr_list.status_code == 200

    # Owner updates a user's role from staff to manager
    update_resp = client.patch(
        f"/api/v1/users/{staff_user_id}/role",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"role": "manager"},
    )
    assert update_resp.status_code == 200, update_resp.text
    assert update_resp.json()["data"]["user"]["role"] == Role.MANAGER

    # Updating to an invalid role is rejected
    bad_role = client.patch(
        f"/api/v1/users/{staff_user_id}/role",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"role": "superadmin"},
    )
    assert bad_role.status_code == 422

    # Updating a non-existent user returns 404
    assert (
        client.patch(
            "/api/v1/users/00000000-0000-0000-0000-000000000000/role",
            headers={"Authorization": f"Bearer {owner_token}"},
            json={"role": "staff"},
        ).status_code
        == 404
    )
