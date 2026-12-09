import type { Role } from "@/types/api";

export type Permission =
  | "view_dashboard"
  | "view_orders"
  | "view_conversations"
  | "edit_order_draft"
  | "approve_restricted_actions"
  | "manage_automation_policies"
  | "manage_products"
  | "manage_customers"
  | "manage_integrations"
  | "manage_users"
  | "view_audit_logs";

const ROLE_PERMISSIONS: Record<Role, ReadonlySet<Permission>> = {
  owner: new Set<Permission>([
    "view_dashboard",
    "view_orders",
    "view_conversations",
    "edit_order_draft",
    "approve_restricted_actions",
    "manage_automation_policies",
    "manage_products",
    "manage_customers",
    "manage_integrations",
    "manage_users",
    "view_audit_logs",
  ]),
  manager: new Set<Permission>([
    "view_dashboard",
    "view_orders",
    "view_conversations",
    "edit_order_draft",
    "approve_restricted_actions",
    "manage_automation_policies",
    "manage_products",
    "manage_customers",
    "view_audit_logs",
  ]),
  staff: new Set<Permission>([
    "view_dashboard",
    "view_orders",
    "view_conversations",
    "edit_order_draft",
    "view_audit_logs",
  ]),
};

export function hasPermission(role: Role | undefined | null, permission: Permission): boolean {
  if (!role) return false;
  return ROLE_PERMISSIONS[role]?.has(permission) ?? false;
}
