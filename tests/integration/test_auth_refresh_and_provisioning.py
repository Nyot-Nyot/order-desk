"""Tests for Phase 10 Task 3: refresh-token rotation and user provisioning sync."""

from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from modules.auth.infrastructure.local_demo_auth import LocalDemoAuthGateway
from modules.users.application.services import UserProvisioningService
from modules.users.infrastructure.models import UserModel
from shared.config import get_settings
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def test_login_issues_refresh_token_and_rotation_returns_new_session(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """A refresh token rotates into a new access/refresh pair and cannot be replayed."""
    seed_user(db_session, fake_auth, email="owner@orderdesk.test", role=Role.OWNER)

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@orderdesk.test", "password": "secret123"},
    )
    assert login.status_code == 200
    session = login.json()["data"]
    refresh_token = session["refresh_token"]
    assert refresh_token

    refreshed = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refreshed.status_code == 200
    rotated = refreshed.json()["data"]
    assert rotated["access_token"] != session["access_token"]
    assert rotated["refresh_token"] != refresh_token
    assert rotated["user"]["email"] == "owner@orderdesk.test"

    # The consumed refresh token is single-use.
    replay = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "INVALID_REFRESH_TOKEN"


def test_refresh_with_unknown_token_is_rejected(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Unknown or empty refresh tokens are rejected with an explicit error code."""
    resp = client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-token"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "INVALID_REFRESH_TOKEN"


def test_owner_can_create_user_with_provisioned_identity_account(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Creating a user provisions both the OrderDesk profile and the identity account."""
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="owner@orderdesk.test",
        role=Role.OWNER,
    )

    resp = client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "email": "new.staff@orderdesk.test",
            "full_name": "New Staff",
            "role": "staff",
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["user"]["email"] == "new.staff@orderdesk.test"
    assert data["user"]["role"] == "staff"
    assert data["temporary_password"]

    # Identity account exists and can sign in with the temporary password.
    assert "new.staff@orderdesk.test" in fake_auth.credentials
    local_user = db_session.query(UserModel).filter_by(email="new.staff@orderdesk.test").one()
    assert local_user.id == fake_auth.credentials["new.staff@orderdesk.test"][1]

    duplicate = client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "email": "new.staff@orderdesk.test",
            "full_name": "New Staff",
            "role": "staff",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "USER_ALREADY_EXISTS"


def test_business_owner_can_self_register_and_get_session(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """A new business owner can register without an existing account and is logged in."""
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "toko.baru@orderdesk.test",
            "password": "rahasia123",
            "full_name": "Budi Santoso",
            "tenant_name": "Toko Berkah Jaya",
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["user"]["email"] == "toko.baru@orderdesk.test"
    assert data["user"]["role"] == "owner"
    assert data["user"]["tenant_id"]
    assert data["user"]["tenant_name"] == "Toko Berkah Jaya"
    assert data["access_token"]
    assert data["refresh_token"]

    # A second registrant gets a different tenant.
    second = client.post(
        "/api/v1/auth/register",
        json={
            "email": "toko.kedua@orderdesk.test",
            "password": "rahasia123",
            "full_name": "Sari Rahma",
        },
    )
    assert second.status_code == 200
    second_user = second.json()["data"]["user"]
    assert second_user["tenant_id"] != data["user"]["tenant_id"]
    assert second_user["tenant_name"] == "Sari Rahma"

    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["data"]["email"] == "toko.baru@orderdesk.test"

    # The same email cannot be registered twice.
    duplicate = client.post(
        "/api/v1/auth/register",
        json={
            "email": "toko.baru@orderdesk.test",
            "password": "rahasia123",
            "full_name": "Toko Baru Lagi",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "USER_ALREADY_EXISTS"


def test_manager_cannot_create_users(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """User provisioning is restricted to owners."""
    _, manager_token = seed_user(
        db_session,
        fake_auth,
        email="manager@orderdesk.test",
        role=Role.MANAGER,
    )
    resp = client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={
            "email": "blocked@orderdesk.test",
            "full_name": "Blocked",
            "role": "staff",
        },
    )
    assert resp.status_code == 403


def test_sync_auth_accounts_creates_missing_local_profiles(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Identity accounts without a local profile are imported during synchronisation."""
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="owner@orderdesk.test",
        role=Role.OWNER,
    )
    # Account exists in the identity provider only.
    fake_auth.register_account(email="external@orderdesk.test", password="secret123")

    resp = client.post(
        "/api/v1/users/sync-auth",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"default_role": "staff"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["created_count"] == 1
    assert data["existing"] == 1

    imported = db_session.query(UserModel).filter_by(email="external@orderdesk.test").one()
    assert imported.role_id == "staff"
    assert imported.is_active is True


def test_sync_single_user_account_creates_identity_account(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """A single profile can be provisioned into the identity provider on demand."""
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="owner@orderdesk.test",
        role=Role.OWNER,
    )
    local_only = UserModel(
        id=uuid4(),
        email="local.only@orderdesk.test",
        full_name="Local Only",
        role_id="staff",
        is_active=True,
    )
    db_session.add(local_only)
    db_session.commit()

    resp = client.post(
        f"/api/v1/users/{local_only.id}/sync-auth",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["user"]["email"] == "local.only@orderdesk.test"
    assert data["temporary_password"]
    assert "local.only@orderdesk.test" in fake_auth.credentials


def test_create_user_works_with_a_gateway_backed_by_the_users_table(
    db_session: Session,
) -> None:
    """Gateways that materialise the profile themselves must not create duplicates.

    The local demo provider stores its accounts in ``public.users``; provisioning
    must reuse that row instead of inserting a second one with the same email.
    """
    settings = get_settings()
    gateway = LocalDemoAuthGateway(settings, db_session)
    service = UserProvisioningService(db_session, gateway=gateway)

    profile, temporary_password = service.create_user(
        email="New.Staff@orderdesk.test",
        password=None,
        full_name="New Staff",
        role=Role.MANAGER,
    )
    assert profile.email == "new.staff@orderdesk.test"
    assert profile.role_id == "manager"
    assert profile.full_name == "New Staff"
    assert temporary_password

    profiles = db_session.query(UserModel).filter_by(email="new.staff@orderdesk.test").all()
    assert len(profiles) == 1
    assert profiles[0].id == profile.id


def test_local_demo_registered_user_signs_in_with_own_password(
    db_session: Session,
) -> None:
    """Accounts registered through the demo gateway keep their chosen password.

    Regression: the demo gateway only accepted the shared demo password, so a
    self-registered owner could never sign in with the password they picked.
    """
    import pytest

    from modules.auth.infrastructure.local_demo_auth import LocalDemoAuthGateway
    from shared.exceptions.errors import AuthenticationError

    settings = get_settings()
    gateway = LocalDemoAuthGateway(settings, db_session)
    service = UserProvisioningService(db_session, gateway=gateway)

    profile, temporary_password = service.create_user(
        email="owner.baru@orderdesk.test",
        password="rahasia123",
        full_name="Owner Baru",
        role=Role.OWNER,
    )
    assert temporary_password is None
    assert profile.role_id == "owner"

    session = gateway.sign_in_with_password("owner.baru@orderdesk.test", "rahasia123")
    assert session.user_id == profile.id

    with pytest.raises(AuthenticationError):
        gateway.sign_in_with_password("owner.baru@orderdesk.test", "bukan-passwordnya")
