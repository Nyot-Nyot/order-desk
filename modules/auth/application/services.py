"""Authentication application service."""

from modules.auth.application.ports import AuthGateway, AuthSession
from modules.users.domain.entities import AuthenticatedUser
from modules.users.infrastructure.repositories import UserRepository
from shared.exceptions.errors import AuthenticationError, AuthorizationError
from shared.security.rbac import Role


class AuthService:
    """Coordinates Supabase Auth tokens with local RBAC user profiles."""

    def __init__(self, gateway: AuthGateway, users: UserRepository) -> None:
        self._gateway = gateway
        self._users = users

    def login(self, email: str, password: str) -> tuple[AuthSession, AuthenticatedUser]:
        """Verify credentials and return session tokens plus RBAC user profile."""
        session = self._gateway.sign_in_with_password(email=email, password=password)
        user = self._resolve_active_user(session.user_id)
        return session, user

    def refresh(self, refresh_token: str) -> tuple[AuthSession, AuthenticatedUser]:
        """Rotate an expiring session using a refresh token."""
        session = self._gateway.refresh_session(refresh_token)
        user = self._resolve_active_user(session.user_id)
        return session, user

    def logout(self, access_token: str) -> None:
        """Invalidate the current session."""
        self._gateway.sign_out(access_token)

    def authenticate_token(self, access_token: str) -> AuthenticatedUser:
        """Verify token and load active user with authoritative RBAC role."""
        identity = self._gateway.verify_access_token(access_token)
        return self._resolve_active_user(identity.user_id)

    def _resolve_active_user(self, user_id: object) -> AuthenticatedUser:
        from uuid import UUID

        uid = user_id if isinstance(user_id, UUID) else UUID(str(user_id))
        record = self._users.get_by_id(uid)
        if record is None:
            raise AuthenticationError(
                message="User account is not provisioned in OrderDesk",
                code="USER_NOT_PROVISIONED",
            )
        if not record.is_active:
            raise AuthorizationError(
                message="User account is inactive",
                code="USER_INACTIVE",
            )
        try:
            role = Role(record.role_id)
        except ValueError as exc:
            raise AuthorizationError(
                message="User has an invalid role assignment",
                code="INVALID_ROLE",
            ) from exc

        return AuthenticatedUser(
            id=record.id,
            email=record.email,
            full_name=record.full_name,
            role=role,
            is_active=record.is_active,
        )
