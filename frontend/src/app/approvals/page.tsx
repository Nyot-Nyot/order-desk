"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Check, CheckCircle2, ExternalLink, RefreshCw, ShieldAlert, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDateTime } from "@/lib/format";
import { hasPermission } from "@/lib/rbac";
import type { ApprovalItem } from "@/types/api";

const ACTION_LABELS: Record<string, string> = {
  approve_order: "Setujui pesanan",
  reject_order: "Tolak pesanan",
  approve_customer: "Setujui pelanggan baru",
  reject_customer: "Tolak pelanggan baru",
  approve_discount: "Setujui diskon",
  reject_discount: "Tolak diskon",
};

function FilterTab({ label, isActive, onClick }: { label: string; isActive: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`focus-ring rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
        isActive
          ? "border-primary bg-primary-50 text-primary-700"
          : "border-transparent text-default-600 hover:bg-default-50 hover:text-foreground"
      }`}
    >
      {label}
    </button>
  );
}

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
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat antrean persetujuan");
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
        setBanner({ type: "success", text: "Persetujuan dicatat dalam log audit." });
      } else {
        await api.rejectRequest(token, selected.id, note.trim() || undefined);
        setBanner({ type: "success", text: "Penolakan dicatat dalam log audit." });
      }
      setNote("");
      setRejectConfirmOpen(false);
      await loadApprovals();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof ApiClientError ? err.message : "Gagal menyimpan keputusan",
      });
    } finally {
      setBusy(null);
    }
  };

  return (
    <AppShell
      title="Antrean Persetujuan"
      subtitle="Persetujuan manajer atau pemilik untuk pesanan bernilai besar dan pelanggan baru"
      actions={
        <button
          type="button"
          className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
          
          onClick={loadApprovals}
          disabled={loading}
        >
          <RefreshCw className="h-4 w-4" />
          Muat Ulang
        </button>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-wrap gap-1.5">
          <FilterTab
            key="pending"
            label="Menunggu"
            isActive={statusTab === "pending"}
            onClick={() => setStatusTab("pending")}
          />
          <FilterTab
            key="approved"
            label="Disetujui"
            isActive={statusTab === "approved"}
            onClick={() => setStatusTab("approved")}
          />
          <FilterTab
            key="rejected"
            label="Ditolak"
            isActive={statusTab === "rejected"}
            onClick={() => setStatusTab("rejected")}
          />
          <FilterTab
            key="all"
            label="Semua"
            isActive={statusTab === "all"}
            onClick={() => setStatusTab("all")}
          />
        </div>

        {banner && (
          <div className="callout callout-success">
            <div className="callout-icon">
              <CheckCircle2 className="h-3.5 w-3.5 text-success-700" />
            </div>
            <div className="callout-content">
              <p className="callout-title">{banner.text}</p>
            </div>
          </div>
        )}

        {loading && approvals.length === 0 ? (
          <LoadingState message="Memuat permintaan persetujuan…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadApprovals} />
        ) : approvals.length === 0 ? (
          <EmptyState
            title="Semua persetujuan selesai ditangani"
            description="Tidak ada permintaan persetujuan yang cocok dengan filter status yang dipilih."
          />
        ) : (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* List */}
            <div className="space-y-3 lg:col-span-5">
              {approvals.map((item) => {
                const active = item.id === selectedId;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setSelectedId(item.id)}
                    className={`focus-ring w-full rounded-md border p-4 text-left transition-colors ${
                      active
                        ? "border-primary bg-primary-50"
                        : "border-transparent text-default-600 hover:bg-default-50 hover:border-divider"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-foreground">
                        {item.task_number ?? item.order_task_id.slice(0, 8)}
                      </span>
                      <StatusBadge status={item.status} />
                    </div>
                    <p className="mt-1 text-sm font-medium text-foreground">
                      {ACTION_LABELS[item.approval_type] ?? item.approval_type}
                    </p>
                    <p className="mt-0.5 line-clamp-2 text-xs text-default-600">{item.reason}</p>
                    <div className="mt-2 flex items-center justify-between text-[10px] text-default-400">
                      <span>{item.customer_name ?? "Pelanggan"}</span>
                      <span>{formatDateTime(item.created_at)}</span>
                    </div>
                  </button>
                );
              })}
            </div>

            {/* Detail */}
            <div className="rounded-md border border-divider bg-content1 lg:col-span-7 overflow-hidden">
              {selected ? (
                <div className="p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-divider pb-3 mb-4">
                    <div>
                      <div className="flex items-center gap-2">
                        <h2 className="text-sm font-semibold text-foreground">
                          {ACTION_LABELS[selected.approval_type] ?? selected.approval_type}
                        </h2>
                        <StatusBadge status={selected.status} />
                      </div>
                      <p className="text-[11px] text-default-500">
                        Pesanan {selected.task_number ?? selected.order_task_id} &middot;{" "}
                        {selected.customer_name ?? "Pelanggan"}
                      </p>
                    </div>
                    <Link
                      href={`/orders/${selected.order_task_id}`}
                      className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-[11px] font-medium text-default-600 hover:bg-default-50 transition-colors"
                    >
                      Buka pesanan <ExternalLink className="h-3 w-3" />
                    </Link>
                  </div>

                  <div className="space-y-4">
                    <div className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
                      <div>
                        <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                          Kebijakan
                        </p>
                        <p className="font-mono text-xs font-semibold text-default-800">
                          {selected.policy_rule}
                        </p>
                      </div>
                      <div>
                        <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                          Tindakan yang diminta
                        </p>
                        <p className="font-mono text-xs font-semibold text-default-800">
                          {selected.requested_action}
                        </p>
                      </div>
                    </div>

                    <div>
                      <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                        Alasan
                      </p>
                      <p className="mt-1 rounded-sm border border-divider bg-default-50 p-3 text-sm text-default-800">
                        {selected.reason}
                      </p>
                    </div>

                    {Object.keys(selected.context_snapshot ?? {}).length > 0 && (
                      <div>
                        <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                          Konteks
                        </p>
                        <pre className="mt-1 overflow-x-auto rounded-sm border border-divider bg-default-50 p-3 font-mono text-[11px] text-default-700">
                          {JSON.stringify(selected.context_snapshot, null, 2)}
                        </pre>
                      </div>
                    )}

                    <div className="border-t border-divider pt-3">
                      {selected.status === "pending" ? (
                        canApprove ? (
                          <div className="space-y-3">
                            <div className="space-y-2">
                              <label className="field-label">Catatan keputusan (opsional)</label>
                              <textarea
                                placeholder="Catat alasan menyetujui atau menolak…"
                                value={note}
                                onChange={(e) => setNote(e.target.value)}
                                rows={2}
                                className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                              />
                            </div>
                            <div className="flex flex-wrap gap-2">
                              <button
                                type="button"
                                className="focus-ring inline-flex items-center gap-2 rounded-md border border-success bg-success-50 px-3 py-2 text-xs font-semibold text-success-700 hover:bg-success-100 transition-colors"
                                
                                onClick={() => handleDecision("approve")}
                                disabled={busy === "approve"}
                              >
                                <Check className="h-3.5 w-3.5" />
                                Setujui permintaan
                              </button>
                              <button
                                type="button"
                                className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                                
                                onClick={() => setRejectConfirmOpen(true)}
                              >
                                <X className="h-3.5 w-3.5" />
                                Tolak permintaan
                              </button>
                            </div>
                          </div>
                        ) : (
                          <div className="callout callout-warning">
                            <div className="callout-icon">
                              <ShieldAlert className="h-3.5 w-3.5 text-warning-700" />
                            </div>
                            <div className="callout-content">
                              <p className="callout-title">
                                Hanya peran Owner atau Manager yang dapat menyetujui atau menolak tindakan terbatas.
                              </p>
                            </div>
                          </div>
                        )
                      ) : (
                        <div className="space-y-1 text-xs text-default-600">
                          <p>
                            Diutus pada:{""}
                            <span className="font-mono">{formatDateTime(selected.decided_at)}</span>
                          </p>
                          {selected.decision_note && <p>Catatan: {selected.decision_note}</p>}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ) : null}
            </div>
          </div>
        )}

        <ConfirmDialog
          isOpen={rejectConfirmOpen}
          onClose={() => setRejectConfirmOpen(false)}
          onConfirm={() => handleDecision("reject")}
          title="Tolak Permintaan Persetujuan"
          description="Menolak permintaan ini menandai workflow pesanan sebagai dibatalkan dan mencatat keputusan Anda dalam log audit."
          confirmLabel="Tolak"
          confirmColor="danger"
          isLoading={busy === "reject"}
        />
      </div>
    </AppShell>
  );
}
