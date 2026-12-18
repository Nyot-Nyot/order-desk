"""User provisioning service keeping OrderDesk profiles and Supabase Auth accounts in sync."""

import secrets
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy.orm import Session

from modules.auth.application.ports import AuthGateway
from modules.users.infrastructure.models import UserModel
from modules.users.infrastructure.repositories import UserRepository
from shared.exceptions.errors import ConflictError, NotFoundError, ValidationAppError
from shared.security.rbac import Role


@dataclass(frozen=True, slots=True)
class UserSyncResult:
    """Outcome of an identity-provider synchronisation run."""

    created: list[UUID] = field(default_factory=list)
    existing: int = 0
    total: int = 0

    @property
    def created_count(self) -> int:
        """Number of local profiles created during the sync."""
        return len(self.created)


class UserProvisioningService:
    """Creates dashboard users and reconciles them with the identity provider."""

    def __init__(
        self,
        db: Session,
        *,
        gateway: AuthGateway,
        users: UserRepository | None = None,
    ) -> None:
        self._db = db
        self._gateway = gateway
        self._users = users or UserRepository(db)

    def create_user(
        self,
        *,
        email: str,
        password: str | None,
        full_name: str,
        role: Role,
        tenant_id: UUID | None = None,
    ) -> tuple[UserModel, str | None]:
        """Create a dashboard user and provision the matching identity account.

        Returns the created profile and the generated temporary password when one was
        issued (the caller is responsible for sharing it with the new user).
        """
        normalized = email.strip().lower()
        if "@" not in normalized or len(normalized) < 5:
            raise ValidationAppError(
                code="INVALID_EMAIL",
                message="A valid email address is required",
            )
        if not full_name.strip():
            raise ValidationAppError(
                code="INVALID_FULL_NAME",
                message="Full name is required",
            )
        if self._users.get_by_email(normalized) is not None:
            raise ConflictError(
                code="USER_ALREADY_EXISTS",
                message=f"User '{normalized}' already exists in OrderDesk",
            )

        temporary_password = password or self.generate_temporary_password()
        user_id = self._gateway.register_account(
            normalized,
            temporary_password,
            full_name=full_name.strip(),
        )

        self._users.ensure_default_roles()
        # Some identity gateways (e.g. the local demo provider) are backed by the
        # same ``public.users`` table and therefore materialise the profile
        # themselves. Reuse that row instead of inserting a duplicate.
        profile = self._users.get_by_id(user_id) or self._users.get_by_email(normalized)
        if profile is None:
            profile = UserModel(
                id=user_id,
                email=normalized,
                full_name=full_name.strip(),
                role_id=role.value,
                is_active=True,
            )
            self._users.add(profile)
        else:
            profile.full_name = full_name.strip()
            profile.role_id = role.value
            profile.is_active = True
        if tenant_id is not None:
            profile.tenant_id = tenant_id
        self._db.commit()
        self._db.refresh(profile)
        return profile, (None if password else temporary_password)

    def ensure_identity_account(
        self,
        user: UserModel,
        *,
        password: str | None = None,
    ) -> str | None:
        """Ensure the identity provider knows the given profile.

        Returns a temporary password when a new identity account had to be created.
        """
        temporary_password = password or self.generate_temporary_password()
        self._gateway.register_account(
            user.email,
            temporary_password,
            full_name=user.full_name,
        )
        return None if password else temporary_password

    def sync_from_identity_provider(
        self, *, default_role: Role = Role.STAFF, tenant_id: UUID | None = None
    ) -> UserSyncResult:
        """Create missing local profiles for identity-provider accounts."""
        accounts = self._gateway.list_accounts()
        created: list[UUID] = []
        existing = 0

        self._users.ensure_default_roles()
        for account in accounts:
            email = account.email.strip().lower()
            if not email:
                continue
            local = self._users.get_by_id(account.user_id) or self._users.get_by_email(email)
            if local is not None:
                existing += 1
                continue
            user = UserModel(
                id=account.user_id,
                email=email,
                full_name=email.split("@")[0],
                role_id=default_role.value,
                is_active=True,
                tenant_id=tenant_id,
            )
            self._users.add(user)
            created.append(account.user_id)

        self._db.commit()
        return UserSyncResult(created=created, existing=existing, total=len(accounts))

    def get_user(self, user_identifier: str) -> UserModel:
        """Return a user profile by id."""
        try:
            user_id = UUID(user_identifier)
        except ValueError as exc:
            raise NotFoundError(
                code="USER_NOT_FOUND",
                message=f"User '{user_identifier}' was not found",
            ) from exc
        user = self._users.get_by_id(user_id)
        if user is None:
            raise NotFoundError(
                code="USER_NOT_FOUND",
                message=f"User '{user_identifier}' was not found",
            )
        return user

    @staticmethod
    def generate_temporary_password() -> str:
        """Generate a strong temporary password for newly provisioned accounts."""
        alphabet = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789!@#$%"
        return "".join(secrets.choice(alphabet) for _ in range(20))
