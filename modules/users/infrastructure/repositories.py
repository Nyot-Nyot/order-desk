"""Users repository operations."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.users.infrastructure.models import RoleModel, UserModel


class UserRepository:
    """Data access layer for dashboard users and roles."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, user_id: UUID) -> UserModel | None:
        """Fetch user profile by UUID."""
        return self._db.get(UserModel, user_id)

    def get_by_email(self, email: str) -> UserModel | None:
        """Fetch user profile by normalized email."""
        stmt = select(UserModel).where(UserModel.email == email.strip().lower())
        return self._db.scalar(stmt)

    def add(self, user: UserModel) -> UserModel:
        """Persist a new user profile."""
        self._db.add(user)
        self._db.flush()
        return user

    def list_all(self) -> list[UserModel]:
        """Return every user profile ordered by creation time."""
        stmt = select(UserModel).order_by(UserModel.created_at.asc())
        return list(self._db.scalars(stmt).all())

    def ensure_default_roles(self) -> None:
        """Seed standard RBAC roles if absent (useful in test databases)."""
        defaults = [
            ("owner", "Business Owner", "Full access to operations and configuration"),
            ("manager", "Operations Manager", "Manage orders, master data, and approvals"),
            ("staff", "Order Administration Staff", "Monitor orders and edit drafts"),
        ]
        for role_id, name, desc in defaults:
            if self._db.get(RoleModel, role_id) is None:
                self._db.add(RoleModel(id=role_id, name=name, description=desc))
        self._db.flush()
