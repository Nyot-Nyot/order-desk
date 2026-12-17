"""Local non-production AuthGateway for offline demo and evaluation environments."""

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid4

import jwt
from sqlalchemy import text
from sqlalchemy.orm import Session

from modules.auth.application.ports import AuthSession, VerifiedIdentity
from modules.users.infrastructure.models import UserModel
from modules.users.infrastructure.repositories import UserRepository
from shared.config import Settings
from shared.exceptions.errors import AuthenticationError, ExternalServiceError

_REVOKED_TOKENS: set[str] = set()
_REVOKED_REFRESH_TOKENS: set[str] = set()


class LocalDemoAuthGateway:
    """HMAC-JWT auth double backed by local public.users for non-production demos."""

    def __init__(self, settings: Settings, db: Session) -> None:
        if settings.app_env.strip().lower() == "production":
            raise ExternalServiceError(
                code="DEMO_AUTH_FORBIDDEN",
                message="Local demo auth cannot be enabled in production",
                status_code=500,
            )
        self._settings = settings
        self._db = db
        self._users = UserRepository(db)
        # Passwords of accounts registered through this gateway instance
        # (demo mode only; seeded accounts keep using the shared demo password).
        self._registered_password_hashes: dict[str, str] = {}

    def _issue_access_token(self, user: UserModel) -> str:
        now = datetime.now(UTC)
        expires_in = 8 * 3600
        payload = {
            "sub": str(user.id),
            "email": user.email,
            "role": user.role_id,
            "jti": uuid4().hex,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(seconds=expires_in)).timestamp()),
            "iss": "orderdesk-local-demo",
        }
        return jwt.encode(payload, self._settings.local_demo_jwt_secret, algorithm="HS256")

    def _issue_refresh_token(self, user: UserModel) -> str:
        now = datetime.now(UTC)
        payload = {
            "sub": str(user.id),
            "email": user.email,
            "type": "refresh",
            "jti": uuid4().hex,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(days=7)).timestamp()),
            "iss": "orderdesk-local-demo",
        }
        return jwt.encode(payload, self._settings.local_demo_jwt_secret, algorithm="HS256")

    def _is_postgres(self) -> bool:
        bind = self._db.bind
        return bind is not None and bind.dialect.name == "postgresql"

    @staticmethod
    def _hash_password(password: str) -> str:
        return sha256(password.encode()).hexdigest()

    def _ensure_auth_user_row(self, user_id: UUID, email: str, password_hash: str) -> None:
        """Create the Supabase-shim ``auth.users`` row required by the FK on Postgres.

        The registered password hash is kept in ``raw_user_meta_data`` so logins
        survive serverless cold starts (demo mode only).
        """
        if not self._is_postgres():
            return
        self._db.execute(
            text(
                "insert into auth.users (id, email, raw_user_meta_data) "
                "values (:id, :email, cast(:meta as jsonb)) "
                "on conflict (id) do update set raw_user_meta_data = excluded.raw_user_meta_data"
            ),
            {
                "id": user_id,
                "email": email,
                "meta": json.dumps({"orderdesk_password_hash": password_hash}),
            },
        )

    def _stored_password_hash(self, user_id: UUID) -> str | None:
        """Read the persisted demo password hash for a user, when available."""
        if not self._is_postgres():
            return None
        try:
            row = self._db.execute(
                text("select raw_user_meta_data from auth.users where id = :id"),
                {"id": user_id},
            ).first()
        except Exception:  # noqa: BLE001 - shim table may not exist everywhere
            self._db.rollback()
            return None
        if row is None or not isinstance(row[0], dict):
            return None
        value = row[0].get("orderdesk_password_hash")
        return value if isinstance(value, str) else None

    def sign_in_with_password(self, email: str, password: str) -> AuthSession:
        """Authenticate seeded demo user using configured demo password."""
        normalized = email.strip().lower()
        user = self._users.get_by_email(normalized)
        registered_hash = self._registered_password_hashes.get(normalized)
        if registered_hash is None and user is not None:
            registered_hash = self._stored_password_hash(user.id)
        if registered_hash is not None:
            password_ok = self._hash_password(password) == registered_hash
        else:
            password_ok = password == self._settings.local_demo_password
        if user is None or not password_ok:
            raise AuthenticationError(
                message="Invalid email or password",
                code="INVALID_CREDENTIALS",
            )
        expires_in = 8 * 3600
        return AuthSession(
            user_id=user.id,
            email=user.email,
            access_token=self._issue_access_token(user),
            refresh_token=self._issue_refresh_token(user),
            token_type="bearer",
            expires_in=expires_in,
        )

    def refresh_session(self, refresh_token: str) -> AuthSession:
        """Rotate a demo session, invalidating the consumed refresh token."""
        if not refresh_token.strip():
            raise AuthenticationError(
                message="Refresh token is required",
                code="INVALID_REFRESH_TOKEN",
            )
        if refresh_token in _REVOKED_REFRESH_TOKENS:
            raise AuthenticationError(
                message="Refresh token is invalid or has expired",
                code="INVALID_REFRESH_TOKEN",
            )
        try:
            payload = jwt.decode(
                refresh_token,
                self._settings.local_demo_jwt_secret,
                algorithms=["HS256"],
                issuer="orderdesk-local-demo",
            )
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationError(
                message="Refresh token is invalid or has expired",
                code="INVALID_REFRESH_TOKEN",
            ) from exc
        except jwt.PyJWTError as exc:
            raise AuthenticationError(
                message="Refresh token is invalid or has expired",
                code="INVALID_REFRESH_TOKEN",
            ) from exc

        if payload.get("type") != "refresh":
            raise AuthenticationError(
                message="Refresh token is invalid or has expired",
                code="INVALID_REFRESH_TOKEN",
            )

        try:
            uid = UUID(str(payload["sub"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise AuthenticationError(
                message="Invalid refresh token subject", code="INVALID_REFRESH_TOKEN"
            ) from exc

        user = self._users.get_by_id(uid)
        if user is None or not user.is_active:
            raise AuthenticationError(
                message="User account is not provisioned in OrderDesk",
                code="USER_NOT_PROVISIONED",
            )

        # Rotation: the consumed refresh token can no longer be replayed.
        _REVOKED_REFRESH_TOKENS.add(refresh_token)
        return AuthSession(
            user_id=user.id,
            email=user.email,
            access_token=self._issue_access_token(user),
            refresh_token=self._issue_refresh_token(user),
            token_type="bearer",
            expires_in=8 * 3600,
        )

    def register_account(
        self,
        email: str,
        password: str,
        *,
        full_name: str | None = None,
    ) -> UUID:
        """Create a local demo account backed by the public.users table."""
        normalized = email.strip().lower()
        password_hash = self._hash_password(password)
        existing = self._users.get_by_email(normalized)
        if existing is not None:
            self._registered_password_hashes[normalized] = password_hash
            self._ensure_auth_user_row(existing.id, normalized, password_hash)
            return existing.id
        self._users.ensure_default_roles()
        user = UserModel(
            id=uuid4(),
            email=normalized,
            full_name=full_name or normalized.split("@")[0],
            role_id="staff",
            is_active=True,
        )
        # On the Neon/Postgres demo database, public.users.id references
        # auth.users(id) (Supabase compatibility shim) — create that row first,
        # mirroring scripts/seed_demo.py.
        self._ensure_auth_user_row(user.id, normalized, password_hash)
        self._users.add(user)
        self._registered_password_hashes[normalized] = password_hash
        return user.id

    def list_accounts(self) -> list[VerifiedIdentity]:
        """List local demo accounts available for provisioning synchronisation."""
        users = self._users.list_all()
        return [VerifiedIdentity(user_id=user.id, email=user.email) for user in users]

    def sign_out(self, access_token: str) -> None:
        """Revoke the demo access token in memory."""
        self.verify_access_token(access_token)
        _REVOKED_TOKENS.add(access_token)

    def verify_access_token(self, access_token: str) -> VerifiedIdentity:
        """Decode and validate demo HS256 JWT."""
        if access_token in _REVOKED_TOKENS:
            raise AuthenticationError(message="Session is invalid or expired", code="INVALID_TOKEN")
        try:
            payload = jwt.decode(
                access_token,
                self._settings.local_demo_jwt_secret,
                algorithms=["HS256"],
                issuer="orderdesk-local-demo",
            )
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationError(message="Access token expired", code="TOKEN_EXPIRED") from exc
        except jwt.PyJWTError as exc:
            raise AuthenticationError(message="Invalid access token", code="INVALID_TOKEN") from exc

        try:
            uid = UUID(str(payload["sub"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise AuthenticationError(
                message="Invalid token subject", code="INVALID_TOKEN"
            ) from exc
        return VerifiedIdentity(user_id=uid, email=str(payload.get("email") or ""))
