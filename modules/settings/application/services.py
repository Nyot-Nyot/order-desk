"""Settings application services (automation policies)."""

from typing import Any

from sqlalchemy.orm import Session

from modules.integrations.whatsapp.runtime import (
    WHATSAPP_RUNTIME_POLICY_KEY,
    restore_masked_bridge_secret,
)
from modules.settings.infrastructure.models import AutomationPolicyModel
from modules.settings.infrastructure.repositories import AutomationPolicyRepository
from modules.tenants.infrastructure.models import TenantModel


class AutomationPolicyService:
    """Business operations for persistent automation policy rules (per tenant)."""

    def __init__(
        self,
        db: Session,
        repo: AutomationPolicyRepository | None = None,
        *,
        tenant: TenantModel | None = None,
    ) -> None:
        self._db = db
        self._repo = repo or AutomationPolicyRepository(db)
        self._tenant = tenant

    def list_policies(self) -> list[AutomationPolicyModel]:
        """List the tenant's automation policies ordered by key."""
        return self._repo.list_policies(self._tenant)

    def get_policy(self, policy_key: str) -> AutomationPolicyModel:
        """Fetch a single automation policy by its key."""
        return self._repo.get_or_404(policy_key, self._tenant)

    def upsert_policy(
        self,
        *,
        policy_key: str,
        policy_value: dict[str, Any],
        description: str | None = None,
        is_active: bool = True,
    ) -> AutomationPolicyModel:
        """Insert or update an automation policy rule."""
        if policy_key == WHATSAPP_RUNTIME_POLICY_KEY:
            existing = self._repo.get_by_key(policy_key, self._tenant)
            policy_value = restore_masked_bridge_secret(
                existing.policy_value if existing is not None else None,
                policy_value,
            )
        policy = self._repo.upsert(
            policy_key=policy_key,
            policy_value=policy_value,
            description=description,
            is_active=is_active,
            tenant=self._tenant,
        )
        self._db.commit()
        return policy

    def delete_policy(self, policy_key: str) -> None:
        """Delete an automation policy by its key."""
        self._repo.delete_by_key(policy_key, self._tenant)
        self._db.commit()
