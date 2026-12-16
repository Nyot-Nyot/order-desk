"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Button,
  Card,
  CardBody,
  CardHeader,
  Divider,
  Tab,
  Tabs,
  Textarea,
} from "@heroui/react";
import { Check, ExternalLink, RefreshCw, ShieldAlert, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDateTime, humanizeSnakeCase } from "@/lib/format";
import { hasPermission } from "@/lib/rbac";
import type { ApprovalItem } from "@/types/api";

export default function ApprovalsPage() {
  const { token, user } = useAuth();
  const canApprove = hasPermission(user?.role, "approve_restricted_actions");

  const [statusTab, setStatusTab] = useState("pending");
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState<"approve" | "reject" | null>(null);
  const [rejectConfirmOpen, setRejectConfirmOpen] = useState(false);

  const loadApprovals = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.listApprovals(token, {
        status: statusTab === "all" ? undefined : statusTab,
        limit: 100,
      });
      setApprovals(res.items);
      setSelectedId((prev) => {
        if (prev && res.items.some((a) => a.id === prev)) return prev;
        return res.items[0]?.id ?? null;
      });
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load approval queue");
    } finally {
      setLoading(false);
    }
  }, [token, statusTab]);

  useEffect(() => {
    void loadApprovals();
  }, [loadApprovals]);

  const selected = approvals.find((a) => a.id === selectedId) ?? null;

  const handleDecision = async (decision: "approve" | "reject") => {
    if (!token || !selected) return;
    setBusy(decision);
    setBanner(null);
    try {
      if (decision === "approve") {
        await api.approveRequest(token, selected.id, note.trim() || undefined);
        setBanner({ type: "success", text: "Approval granted and recorded in audit logs." });
      } else {
        await api.rejectRequest(token, selected.id, note.trim() || undefined);
        setBanner({ type: "success", text: "Approval rejected and recorded in audit logs." });
      }
      setNote("");
      setRejectConfirmOpen(false);
      await loadApprovals();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof ApiClientError ? err.message : "Failed to submit decision",
      });
    } finally {
      setBusy(null);
    }
  };

  return (
    <AppShell
      title="Antrean Persetujuan"
      subtitle="Persetujuan manajer/pemilik untuk pesanan bernilai besar atau pelanggan baru"
      actions={
        <Button
          size="sm"
          variant="bordered"
          startContent={<RefreshCw className="h-3.5 w-3.5" />}
          onPress={loadApprovals}
          isLoading={loading}
        >
          Muat Ulang
        </Button>
      }
    >
      <div className="space-y-4">
        <Tabs
          aria-label="Filter status persetujuan"
          selectedKey={statusTab}
          onSelectionChange={(k) => setStatusTab(String(k))}
          variant="underlined"
          color="primary"
        >
          <Tab key="pending" title="Menunggu" />
          <Tab key="approved" title="Disetujui" />
          <Tab key="rejected" title="Ditolak" />
          <Tab key="all" title="Semua" />
        </Tabs>

        {banner && (
          <div
            className={`rounded-xl border px-4 py-3 text-sm ${
              banner.type === "success"
                ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                : "border-red-200 bg-red-50 text-red-900"
            }`}
          >
            {banner.text}
          </div>
        )}

        {loading && approvals.length === 0 ? (
          <LoadingState message="Loading approval requests…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadApprovals} />
        ) : approvals.length === 0 ? (
          <EmptyState
            title="All approvals handled"
            description="No approval requests match the selected status filter."
          />
        ) : (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* List */}
            <div className="space-y-2.5 lg:col-span-5">
              {approvals.map((item) => {
                const active = item.id === selected?.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setSelectedId(item.id)}
                    className={`w-full rounded-2xl border p-4 text-left transition-all ${
                      active
                        ? "border-primary bg-primary-50/40 shadow-sm"
                        : "border-divider bg-content1 hover:border-primary/40 hover:shadow-sm"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-900">
                        {item.task_number ?? item.order_task_id.slice(0, 8)}
                      </span>
                      <StatusBadge status={item.status} />
                    </div>
                    <p className="mt-1 text-sm font-medium text-slate-900">
                      {humanizeSnakeCase(item.approval_type)}
                    </p>
                    <p className="mt-0.5 line-clamp-2 text-xs text-slate-600">{item.reason}</p>
                    <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
                      <span>{item.customer_name ?? "Customer"}</span>
                      <span>{formatDateTime(item.created_at)}</span>
                    </div>
                  </button>
                );
              })}
            </div>

            {/* Detail */}
            <Card shadow="sm" className="border border-divider bg-content1 lg:col-span-7">
              {selected ? (
                <>
                  <CardHeader className="flex flex-wrap items-center justify-between gap-2 border-b border-divider px-5 py-4">
                    <div>
                      <div className="flex items-center gap-2">
                        <h2 className="text-base font-semibold text-slate-900">
                          {humanizeSnakeCase(selected.approval_type)}
                        </h2>
                        <StatusBadge status={selected.status} />
                      </div>
                      <p className="text-xs text-slate-500">
                        Order {selected.task_number ?? selected.order_task_id} &middot;{" "}
                        {selected.customer_name ?? "Customer"}
                      </p>
                    </div>
                    <Button
                      as={Link}
                      href={`/orders/${selected.order_task_id}`}
                      size="sm"
                      variant="flat"
                      color="primary"
                      endContent={<ExternalLink className="h-3.5 w-3.5" />}
                    >
                      Open Order
                    </Button>
                  </CardHeader>

                  <CardBody className="space-y-4 p-5">
                    <div className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
                      <div>
                        <p className="text-xs text-slate-500">Policy Rule</p>
                        <p className="font-mono text-xs font-semibold text-slate-800">
                          {selected.policy_rule}
                        </p>
                      </div>
                      <div>
                        <p className="text-xs text-slate-500">Requested Action</p>
                        <p className="font-mono text-xs font-semibold text-slate-800">
                          {selected.requested_action}
                        </p>
                      </div>
                    </div>

                    <div>
                      <p className="text-xs text-slate-500">Reason</p>
                      <p className="mt-1 rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-800">
                        {selected.reason}
                      </p>
                    </div>

                    {Object.keys(selected.context_snapshot ?? {}).length > 0 && (
                      <div>
                        <p className="text-xs text-slate-500">Context Snapshot</p>
                        <pre className="mt-1 overflow-x-auto rounded-lg border border-slate-200 bg-slate-50 p-3 font-mono text-xs text-slate-700">
                          {JSON.stringify(selected.context_snapshot, null, 2)}
                        </pre>
                      </div>
                    )}

                    <Divider />

                    {selected.status === "pending" ? (
                      canApprove ? (
                        <div className="space-y-3">
                          <Textarea
                            label="Decision Note (optional)"
                            placeholder="Document reason for approving or rejecting…"
                            value={note}
                            onValueChange={setNote}
                            minRows={2}
                            variant="bordered"
                            size="sm"
                          />
                          <div className="flex flex-wrap gap-2">
                            <Button
                              color="success"
                              startContent={<Check className="h-4 w-4" />}
                              isLoading={busy === "approve"}
                              onPress={() => handleDecision("approve")}
                            >
                              Approve Request
                            </Button>
                            <Button
                              color="danger"
                              variant="flat"
                              startContent={<X className="h-4 w-4" />}
                              onPress={() => setRejectConfirmOpen(true)}
                            >
                              Reject Request
                            </Button>
                          </div>
                        </div>
                      ) : (
                        <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
                          <ShieldAlert className="h-4 w-4 text-slate-500" />
                          Only Owner or Manager roles can approve or reject restricted actions.
                        </div>
                      )
                    ) : (
                      <div className="space-y-1 text-xs text-slate-600">
                        <p>
                          Decided at:{" "}
                          <span className="font-mono">{formatDateTime(selected.decided_at)}</span>
                        </p>
                        {selected.decision_note && <p>Note: {selected.decision_note}</p>}
                      </div>
                    )}
                  </CardBody>
                </>
              ) : null}
            </Card>
          </div>
        )}
      </div>

      <ConfirmDialog
        isOpen={rejectConfirmOpen}
        onClose={() => setRejectConfirmOpen(false)}
        onConfirm={() => handleDecision("reject")}
        title="Reject Approval Request"
        description="Rejecting this approval request marks the order workflow as cancelled and records your decision in the audit log."
        confirmLabel="Reject"
        confirmColor="danger"
        isLoading={busy === "reject"}
      />
    </AppShell>
  );
}
