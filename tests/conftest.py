"""Shared pytest fixtures for OrderDesk backend tests."""

from collections.abc import Generator
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from apps.api.dependencies import get_ai_provider, get_auth_gateway, get_whatsapp_gateway
from apps.api.main import create_app
from modules.agent.infrastructure.mock_provider import DeterministicMockAIProvider
from modules.auth.application.ports import AuthSession, VerifiedIdentity
from modules.integrations.whatsapp.adapter import MockWhatsAppGateway
from modules.users.infrastructure.models import UserModel
from modules.users.infrastructure.repositories import UserRepository
from shared.database.base import Base
from shared.database.schema import import_all_models
from shared.database.session import create_db_engine, create_session_factory, get_db
from shared.exceptions.errors import AuthenticationError
from shared.security.rbac import Role


@dataclass
class FakeAuthGateway:
    """In-memory AuthGateway double simulating Supabase Auth sessions."""

    credentials: dict[str, tuple[str, UUID]] = field(default_factory=dict)
    active_tokens: dict[str, VerifiedIdentity] = field(default_factory=dict)
    refresh_tokens: dict[str, VerifiedIdentity] = field(default_factory=dict)
    revoked_refresh_tokens: set[str] = field(default_factory=set)

    def register_account(
        self,
        email: str,
        password: str,
        *,
        full_name: str | None = None,
        user_id: UUID | None = None,
    ) -> UUID:
        uid = user_id or uuid4()
        self.credentials[email.strip().lower()] = (password, uid)
        return uid

    def issue_token_for(self, user_id: UUID, email: str) -> str:
        token = f"tok-{uuid4().hex}"
        self.active_tokens[token] = VerifiedIdentity(user_id=user_id, email=email)
        return token

    def sign_in_with_password(self, email: str, password: str) -> AuthSession:
        normalized = email.strip().lower()
        record = self.credentials.get(normalized)
        if record is None or record[0] != password:
            raise AuthenticationError(
                message="Invalid email or password",
                code="INVALID_CREDENTIALS",
            )
        uid = record[1]
        token = self.issue_token_for(uid, normalized)
        refresh_token = f"ref-{uuid4().hex}"
        self.refresh_tokens[refresh_token] = VerifiedIdentity(user_id=uid, email=normalized)
        return AuthSession(
            user_id=uid,
            email=normalized,
            access_token=token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=3600,
        )

    def refresh_session(self, refresh_token: str) -> AuthSession:
        if refresh_token in self.revoked_refresh_tokens:
            raise AuthenticationError(
                message="Refresh token is invalid or has expired",
                code="INVALID_REFRESH_TOKEN",
            )
        identity = self.refresh_tokens.get(refresh_token)
        if identity is None:
            raise AuthenticationError(
                message="Refresh token is invalid or has expired",
                code="INVALID_REFRESH_TOKEN",
            )
        # Rotation: the consumed refresh token can no longer be replayed.
        del self.refresh_tokens[refresh_token]
        self.revoked_refresh_tokens.add(refresh_token)
        access_token = self.issue_token_for(identity.user_id, identity.email)
        rotated = f"ref-{uuid4().hex}"
        self.refresh_tokens[rotated] = identity
        return AuthSession(
            user_id=identity.user_id,
            email=identity.email,
            access_token=access_token,
            refresh_token=rotated,
            token_type="bearer",
            expires_in=3600,
        )

    def sign_out(self, access_token: str) -> None:
        if access_token not in self.active_tokens:
            raise AuthenticationError(message="Invalid or expired session", code="INVALID_TOKEN")
        del self.active_tokens[access_token]

    def verify_access_token(self, access_token: str) -> VerifiedIdentity:
        identity = self.active_tokens.get(access_token)
        if identity is None:
            raise AuthenticationError(message="Session is invalid or expired", code="INVALID_TOKEN")
        return identity

    def list_accounts(self) -> list[VerifiedIdentity]:
        return [
            VerifiedIdentity(user_id=uid, email=email)
            for email, (_password, uid) in self.credentials.items()
        ]


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session]:
    """Provide a clean SQLite-backed database session per test."""
    db_file = tmp_path / "test_orderdesk.db"
    engine = create_db_engine(f"sqlite:///{db_file}")
    import_all_models()
    Base.metadata.create_all(engine)
    factory = create_session_factory(engine)
    session = factory()
    UserRepository(session).ensure_default_roles()
    session.commit()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def fake_auth() -> FakeAuthGateway:
    """Provide an isolated fake Supabase Auth gateway."""
    return FakeAuthGateway()


@pytest.fixture()
def mock_whatsapp() -> MockWhatsAppGateway:
    """Provide an isolated Mock WhatsApp gateway storing sent messages in-memory."""
    return MockWhatsAppGateway()


@pytest.fixture()
def app(
    db_session: Session,
    fake_auth: FakeAuthGateway,
    mock_whatsapp: MockWhatsAppGateway,
) -> FastAPI:
    """Create FastAPI app wired to test DB session and fake auth gateway."""
    application = create_app()

    def _override_db() -> Generator[Session]:
        yield db_session

    application.dependency_overrides[get_db] = _override_db
    application.dependency_overrides[get_auth_gateway] = lambda: fake_auth
    application.dependency_overrides[get_ai_provider] = lambda: DeterministicMockAIProvider()
    application.dependency_overrides[get_whatsapp_gateway] = lambda: mock_whatsapp
    return application


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    """Return a FastAPI TestClient."""
    return TestClient(app)


def seed_user(
    db_session: Session,
    fake_auth: FakeAuthGateway,
    *,
    email: str,
    password: str = "secret123",
    full_name: str = "Test User",
    role: Role = Role.OWNER,
    is_active: bool = True,
) -> tuple[UserModel, str]:
    """Create a user in both fake Supabase Auth and local users table, returning user and JWT."""
    uid = fake_auth.register_account(email=email, password=password)
    user = UserModel(
        id=uid,
        email=email.strip().lower(),
        full_name=full_name,
        role_id=role.value,
        is_active=is_active,
    )
    db_session.add(user)
    db_session.commit()
    token = fake_auth.issue_token_for(uid, user.email)
    return user, token
