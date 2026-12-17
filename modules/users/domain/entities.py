"""Users domain entities."""

from dataclasses import dataclass
from uuid import UUID

from shared.security.rbac import Role


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """Verified dashboard user with authoritative RBAC role."""

    id: UUID
    email: str
    full_name: str
    role: Role
    is_active: bool
    tenant_id: UUID | None = None
    tenant_name: str | None = None
