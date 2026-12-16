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

const STATUS_LABELS: Record<string, string> = {
  pending: "Menunggu",
  approved: "Disetujui",
  rejected: "Ditolak",
  all: "Semua",
};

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
        <Button
          size="sm"
          variant="bordered"
          startContent={<RefreshCw className="h-4 w-4" />}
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
        >
          <Tab key="pending" title="Menunggu" />
          <Tab key="approved" title="Disetujui" />
          <Tab key="rejected" title="Ditolak" />
          <Tab key="all" title="Semua" />
        </Tabs>

        {banner && (
          <div className="rounded-lg border border-divider bg-content1 px-4 py-3 text-sm text-default-600">
            {banner.text}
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
                    className={`w-full rounded-md border p-4 text-left ${
                      active
                        ? "border-divider bg-default-50"
                        : "border-divider bg-content1 hover:border-divider hover:bg-default-50"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-900">
                        {item.task_number ?? item.order_task_id.slice(0, 8)}
                      </span>
                      <StatusBadge status={item.status} />
                    </div>
                    <p className="mt-1 text-sm font-medium text-slate-900">
                      {ACTION_LABELS[item.approval_type] ?? item.approval_type}
                    </p>
                    <p className="mt-0.5 line-clamp-2 text-xs text-slate-600">{item.reason}</p>
                    <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
                      <span>{item.customer_name ?? "Pelanggan"}</span>
                      <span>{formatDateTime(item.created_at)}</span>
                    </div>
                  </button>
                );
              })}
            </div>

            {/* Detail */}
            <Card className="border border-divider bg-content1 rounded-md lg:col-span-7">
              {selected ? (
                <>
                  <CardHeader className="flex flex-wrap items-center justify-between gap-2 border-b border-divider px-4 py-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <h2 className="text-sm font-semibold text-slate-900">
                          {ACTION_LABELS[selected.approval_type] ?? selected.approval_type}
                        </h2>
                        <StatusBadge status={selected.status} />
                      </div>
                      <p className="text-xs text-slate-500">
                        Pesanan {selected.task_number ?? selected.order_task_id} &middot;{" "}
                        {selected.customer_name ?? "Pelanggan"}
                      </p>
                    </div>
                    <Button
                      as={Link}
                      href={`/orders/${selected.order_task_id}`}
                      size="sm"
                      variant="flat"
                      endContent={<ExternalLink className="h-4 w-4" />}
                    >
                      Buka pesanan
                    </Button>
                  </CardHeader>

                  <CardBody className="space-y-4 p-4">
                    <div className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
                      <div>
                        <p className="text-xs text-slate-500">Kebijakan</p>
                        <p className="font-mono text-xs font-semibold text-slate-800">
                          {selected.policy_rule}
                        </p>
                      </div>
                      <div>
                        <p className="text-xs text-slate-500">Tindakan yang diminta</p>
                        <p className="font-mono text-xs font-semibold text-slate-800">
                          {selected.requested_action}
                        </p>
                      </div>
                    </div>

                    <div>
                      <p className="text-xs text-slate-500">Alasan</p>
                      <p className="mt-1 rounded-lg border border-divider bg-default-50 p-3 text-sm text-slate-800">
                        {selected.reason}
                      </p>
                    </div>

                    {Object.keys(selected.context_snapshot ?? {}).length > 0 && (
                      <div>
                        <p className="text-xs text-slate-500">Konteks</p>
                        <pre className="mt-1 overflow-x-auto rounded-lg border border-divider bg-default-50 p-3 font-mono text-xs text-slate-700">
                          {JSON.stringify(selected.context_snapshot, null, 2)}
                        </pre>
                      </div>
                    )}

                    <Divider />

                    {selected.status === "pending" ? (
                      canApprove ? (
                        <div className="space-y-3">
                          <Textarea
                            label="Catatan keputusan (opsional)"
                            placeholder="Catat alasan menyetujui atau menolak…"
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
                              Setujui permintaan
                            </Button>
                            <Button
                              variant="flat"
                              startContent={<X className="h-4 w-4" />}
                              onPress={() => setRejectConfirmOpen(true)}
                            >
                              Tolak permintaan
                            </Button>
                          </div>
                        </div>
                      ) : (
                        <div className="flex items-center gap-2 rounded-lg border border-divider bg-default-50 p-3 text-xs text-slate-600">
                          <ShieldAlert className="h-4 w-4 text-slate-500" />
                          Hanya peran Owner atau Manager yang dapat menyetujui atau menolak tindakan terbatas.
                        </div>
                      )
                    ) : (
                      <div className="space-y-1 text-xs text-slate-600">
                        <p>
                          Diutus pada:{" "}
                          <span className="font-mono">{formatDateTime(selected.decided_at)}</span>
                        </p>
                        {selected.decision_note && <p>Catatan: {selected.decision_note}</p>}
                      </div>
                    )}
                  </CardBody>
                </>
              ) : null}
            </Card>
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
