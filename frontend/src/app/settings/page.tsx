"use client";

import React, { useEffect, useState } from "react";
import { Card, CardBody, CardHeader, Chip } from "@heroui/react";
import { CheckCircle2, Shield, XCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api, API_BASE_URL } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { hasPermission, type Permission } from "@/lib/rbac";

const PERMISSIONS_LIST: Array<{ key: Permission; label: string }> = [
  { key: "view_dashboard", label: "View Operational Overview" },
  { key: "view_orders", label: "View Live Orders & Details" },
  { key: "view_conversations", label: "View & Reply to Conversations" },
  { key: "edit_order_draft", label: "Edit Order Drafts & Quotations" },
  { key: "approve_restricted_actions", label: "Approve / Reject Restricted Actions" },
  { key: "manage_products", label: "Manage Products & Aliases" },
  { key: "manage_customers", label: "Manage Customer Master Data" },
  { key: "manage_automation_policies", label: "Manage Automation Policies" },
  { key: "manage_integrations", label: "Manage Integrations" },
  { key: "view_audit_logs", label: "View Audit Logs" },
];

export default function SettingsPage() {
  const { user } = useAuth();
  const [health, setHealth] = useState<{ status: string; service: string } | null>(null);
  const [healthErr, setHealthErr] = useState<string | null>(null);

  useEffect(() => {
    api
      .health()
      .then((res) => {
        setHealth(res);
        setHealthErr(null);
      })
      .catch(() => {
        setHealth(null);
        setHealthErr("Backend /health endpoint unreachable");
      });
  }, []);

  return (
    <AppShell
      title="Settings & System Status"
      subtitle="Account role permissions, backend connectivity, and integration endpoints"
    >
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card shadow="sm" className="border border-divider bg-content1">
          <CardHeader className="border-b border-divider px-5 py-4">
            <div className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-[#0F4C81]" />
              <h2 className="text-sm font-semibold text-slate-900">Account &amp; RBAC Profile</h2>
            </div>
          </CardHeader>
          <CardBody className="space-y-4 p-5">
            {user && (
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div>
                  <p className="text-xs text-slate-500">Full Name</p>
                  <p className="font-medium text-slate-900">{user.full_name}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Role</p>
                  <Chip size="sm" color="primary" variant="flat" className="capitalize mt-0.5">
                    {user.role}
                  </Chip>
                </div>
                <div className="col-span-2">
                  <p className="text-xs text-slate-500">Email</p>
                  <p className="font-mono text-xs text-slate-800">{user.email}</p>
                </div>
              </div>
            )}

            <div className="space-y-2 border-t border-slate-100 pt-3">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Granted Capabilities
              </p>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {PERMISSIONS_LIST.map((p) => {
                  const allowed = hasPermission(user?.role, p.key);
                  return (
                    <div key={p.key} className="flex items-center gap-2 text-xs">
                      {allowed ? (
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                      ) : (
                        <XCircle className="h-3.5 w-3.5 shrink-0 text-slate-300" />
                      )}
                      <span className={allowed ? "text-slate-800" : "text-slate-400"}>
                        {p.label}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          </CardBody>
        </Card>

        <Card shadow="sm" className="border border-divider bg-content1">
          <CardHeader className="border-b border-divider px-5 py-4">
            <h2 className="text-sm font-semibold text-slate-900">Backend &amp; Integrations</h2>
          </CardHeader>
          <CardBody className="space-y-4 p-5 text-sm">
            <div>
              <p className="text-xs text-slate-500">API Base URL</p>
              <p className="font-mono text-xs text-slate-800">{API_BASE_URL}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Backend Health</p>
              {health ? (
                <div className="mt-1 flex items-center gap-2">
                  <Chip size="sm" color="success" variant="flat">
                    Online ({health.status})
                  </Chip>
                  <span className="text-xs text-slate-600">{health.service}</span>
                </div>
              ) : (
                <p className="mt-1 text-xs text-red-600">{healthErr || "Checking…"}</p>
              )}
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-600 space-y-1">
              <p className="font-semibold text-slate-800">Authoritative Architecture Note</p>
              <p>
                All pricing, unit conversion, inventory freshness, approval policies, and sales order
                creation rules are enforced by the FastAPI backend and PostgreSQL constraints.
              </p>
            </div>
          </CardBody>
        </Card>
      </div>
    </AppShell>
  );
}
