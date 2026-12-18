"""Settings infrastructure repository operations."""

from typing import cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.settings.infrastructure.models import AutomationPolicyModel
from modules.tenants.application.services import tenant_id_filter
from modules.tenants.infrastructure.models import TenantModel
from shared.exceptions.errors import NotFoundError


class AutomationPolicyRepository:
    """Data access layer for automation policy rules (tenant-scoped)."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def _scoped(self, stmt, tenant: TenantModel | None):  # noqa: ANN001, ANN202
        if tenant is None:
            return stmt
        return stmt.where(tenant_id_filter(AutomationPolicyModel.tenant_id, tenant))

    def list_policies(self, tenant: TenantModel | None = None) -> list[AutomationPolicyModel]:
        """List automation policies visible to the tenant, ordered by key."""
        stmt = self._scoped(select(AutomationPolicyModel), tenant).order_by(
            AutomationPolicyModel.policy_key
        )
        return list(self._db.scalars(stmt).all())

    def get_by_key(
        self, policy_key: str, tenant: TenantModel | None = None
    ) -> AutomationPolicyModel | None:
        """Fetch a single automation policy by its key within the tenant scope."""
        stmt = self._scoped(
            select(AutomationPolicyModel).where(AutomationPolicyModel.policy_key == policy_key),
            tenant,
        )
        return cast(AutomationPolicyModel | None, self._db.scalar(stmt))

    def get_or_404(
        self, policy_key: str, tenant: TenantModel | None = None
    ) -> AutomationPolicyModel:
        """Fetch a policy by key or raise NotFoundError."""
        policy = self.get_by_key(policy_key, tenant)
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
        tenant: TenantModel | None = None,
    ) -> AutomationPolicyModel:
        """Insert or update an automation policy rule within the tenant scope."""
        policy = self.get_by_key(policy_key, tenant)
        if policy is None:
            policy = AutomationPolicyModel(
                policy_key=policy_key,
                policy_value=policy_value,
                description=description,
                is_active=is_active,
                tenant_id=tenant.id if tenant is not None else None,
            )
            self._db.add(policy)
        else:
            policy.policy_value = policy_value
            if description is not None:
                policy.description = description
            policy.is_active = is_active
        self._db.flush()
        return policy

    def delete_by_key(self, policy_key: str, tenant: TenantModel | None = None) -> None:
        """Delete an automation policy by its key within the tenant scope."""
        policy = self.get_or_404(policy_key, tenant)
        self._db.delete(policy)
        self._db.flush()
