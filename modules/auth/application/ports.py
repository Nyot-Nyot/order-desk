"""Auth gateway ports and value objects."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class AuthSession:
    """Token bundle returned by authentication provider."""

    user_id: UUID
    email: str
    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int


@dataclass(frozen=True, slots=True)
class VerifiedIdentity:
    """Verified identity extracted from an access token."""

    user_id: UUID
    email: str


class AuthGateway(Protocol):
    """Port for external identity provider (Supabase Auth)."""

    def sign_in_with_password(self, email: str, password: str) -> AuthSession:
        """Authenticate credentials and return session tokens."""
        ...

    def sign_out(self, access_token: str) -> None:
        """Invalidate the active session for the given access token."""
        ...

    def verify_access_token(self, access_token: str) -> VerifiedIdentity:
        """Verify access token signature, claims, and active session."""
        ...
