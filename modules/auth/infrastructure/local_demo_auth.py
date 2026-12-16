"""Local non-production AuthGateway for offline demo and evaluation environments."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from sqlalchemy.orm import Session

from modules.auth.application.ports import AuthSession, VerifiedIdentity
from modules.users.infrastructure.repositories import UserRepository
from shared.config import Settings
from shared.exceptions.errors import AuthenticationError, ExternalServiceError

_REVOKED_TOKENS: set[str] = set()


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
        self._users = UserRepository(db)

    def sign_in_with_password(self, email: str, password: str) -> AuthSession:
        """Authenticate seeded demo user using configured demo password."""
        normalized = email.strip().lower()
        user = self._users.get_by_email(normalized)
        if user is None or password != self._settings.local_demo_password:
            raise AuthenticationError(
                message="Invalid email or password",
                code="INVALID_CREDENTIALS",
            )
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
        token = jwt.encode(payload, self._settings.local_demo_jwt_secret, algorithm="HS256")
        return AuthSession(
            user_id=user.id,
            email=user.email,
            access_token=token,
            refresh_token=f"demo-ref-{uuid4().hex}",
            token_type="bearer",
            expires_in=expires_in,
        )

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
