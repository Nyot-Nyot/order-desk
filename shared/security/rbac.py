"""Role-Based Access Control (RBAC) definitions per PRD Section 3."""

from enum import StrEnum


class Role(StrEnum):
    """Dashboard user roles."""

    OWNER = "owner"
    MANAGER = "manager"
    STAFF = "staff"


class Permission(StrEnum):
    """Fine-grained capabilities aligned with PRD Section 3."""

    VIEW_DASHBOARD = "view_dashboard"
    VIEW_ORDERS = "view_orders"
    VIEW_CONVERSATIONS = "view_conversations"
    EDIT_ORDER_DRAFT = "edit_order_draft"
    APPROVE_RESTRICTED_ACTIONS = "approve_restricted_actions"
    MANAGE_AUTOMATION_POLICIES = "manage_automation_policies"
    MANAGE_PRODUCTS = "manage_products"
    MANAGE_CUSTOMERS = "manage_customers"
    MANAGE_INTEGRATIONS = "manage_integrations"
    MANAGE_USERS = "manage_users"
    VIEW_AUDIT_LOGS = "view_audit_logs"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OWNER: frozenset(Permission),
    Role.MANAGER: frozenset(
        {
            Permission.VIEW_DASHBOARD,
            Permission.VIEW_ORDERS,
            Permission.VIEW_CONVERSATIONS,
            Permission.EDIT_ORDER_DRAFT,
            Permission.APPROVE_RESTRICTED_ACTIONS,
            Permission.MANAGE_AUTOMATION_POLICIES,
            Permission.MANAGE_PRODUCTS,
            Permission.MANAGE_CUSTOMERS,
            Permission.VIEW_AUDIT_LOGS,
        }
    ),
    Role.STAFF: frozenset(
        {
            Permission.VIEW_DASHBOARD,
            Permission.VIEW_ORDERS,
            Permission.VIEW_CONVERSATIONS,
            Permission.EDIT_ORDER_DRAFT,
            Permission.VIEW_AUDIT_LOGS,
        }
    ),
}


def has_permission(role: Role, permission: Permission) -> bool:
    """Return True if the role grants the given permission."""
    return permission in ROLE_PERMISSIONS.get(role, frozenset())
