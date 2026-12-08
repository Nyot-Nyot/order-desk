"""Settings infrastructure repository operations."""


from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.settings.infrastructure.models import AutomationPolicyModel
from shared.exceptions.errors import NotFoundError


class AutomationPolicyRepository:
    """Data access layer for automation policy rules."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def list_policies(self) -> list[AutomationPolicyModel]:
        """List all automation policies ordered by key."""
        stmt = select(AutomationPolicyModel).order_by(AutomationPolicyModel.policy_key)
        return list(self._db.scalars(stmt).all())

    def get_by_key(self, policy_key: str) -> AutomationPolicyModel | None:
        """Fetch a single automation policy by its key."""
        stmt = select(AutomationPolicyModel).where(AutomationPolicyModel.policy_key == policy_key)
        return self._db.scalar(stmt)

    def get_or_404(self, policy_key: str) -> AutomationPolicyModel:
        """Fetch a policy by key or raise NotFoundError."""
        policy = self.get_by_key(policy_key)
        if policy is None:
            raise NotFoundError(
                code="AUTOMATION_POLICY_NOT_FOUND",
                message=f"Automation policy '{policy_key}' was not found",
            )
        return policy

    def upsert(
        self,
        *,
        policy_key: str,
        policy_value: dict[str, object],
        description: str | None = None,
        is_active: bool = True,
    ) -> AutomationPolicyModel:
        """Insert or update an automation policy rule."""
        policy = self.get_by_key(policy_key)
        if policy is None:
            policy = AutomationPolicyModel(
                policy_key=policy_key,
                policy_value=policy_value,
                description=description,
                is_active=is_active,
            )
            self._db.add(policy)
        else:
            policy.policy_value = policy_value
            if description is not None:
                policy.description = description
            policy.is_active = is_active
        self._db.flush()
        return policy

    def delete_by_key(self, policy_key: str) -> None:
        """Delete an automation policy by its key."""
        policy = self.get_or_404(policy_key)
        self._db.delete(policy)
        self._db.flush()
