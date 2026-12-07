"""Integration tests for Supabase-backed authentication and backend RBAC."""

from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from apps.api.dependencies import require_permission
from modules.users.domain.entities import AuthenticatedUser
from shared.schemas.api import ApiResponse, ok
from shared.security.rbac import Permission, Role
from tests.conftest import FakeAuthGateway, seed_user


def test_login_me_and_logout_lifecycle(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    seed_user(
        db_session,
        fake_auth,
        email="owner@orderdesk.test",
        password="correct-password",
        full_name="Owner User",
        role=Role.OWNER,
    )

    # Wrong password rejected
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@orderdesk.test", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["error"]["code"] == "INVALID_CREDENTIALS"

    # Unauthenticated /me rejected
    unauth_me = client.get("/api/v1/auth/me")
    assert unauth_me.status_code == 401

    # Valid login succeeds
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@orderdesk.test", "password": "correct-password"},
    )
    assert login_resp.status_code == 200
    body = login_resp.json()
    assert body["success"] is True
    token = body["data"]["access_token"]
    assert body["data"]["user"]["role"] == "owner"

    # /me succeeds with valid token
    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["data"]["email"] == "owner@orderdesk.test"

    # Logout invalidates session
    logout_resp = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout_resp.status_code == 200
    assert logout_resp.json()["data"]["logged_out"] is True

    # Reusing token after logout is rejected
    after_logout = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert after_logout.status_code == 401


def test_inactive_user_cannot_authenticate(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    _, token = seed_user(
        db_session,
        fake_auth,
        email="inactive@orderdesk.test",
        role=Role.STAFF,
        is_active=False,
    )

    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "USER_INACTIVE"


def test_rbac_permission_enforced_by_backend(
    app: FastAPI,
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    @app.get("/api/v1/_test/manage-products")
    def protected_route(
        user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.MANAGE_PRODUCTS))],
    ) -> ApiResponse[dict[str, str]]:
        return ok({"role": user.role.value})

    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="staff@orderdesk.test",
        role=Role.STAFF,
    )
    _, manager_token = seed_user(
        db_session,
        fake_auth,
        email="manager@orderdesk.test",
        role=Role.MANAGER,
    )

    staff_resp = client.get(
        "/api/v1/_test/manage-products",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert staff_resp.status_code == 403
    assert staff_resp.json()["error"]["code"] == "FORBIDDEN"

    manager_resp = client.get(
        "/api/v1/_test/manage-products",
        headers={"Authorization": f"Bearer {manager_token}"},
    )
    assert manager_resp.status_code == 200
    assert manager_resp.json()["data"] == {"role": "manager"}
