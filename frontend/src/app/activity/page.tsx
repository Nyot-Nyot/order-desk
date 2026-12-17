"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { RefreshCw } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDateTime } from "@/lib/format";
import type { ActivityItem } from "@/types/api";

const ENTITY_LABELS: Record<string, string> = {
  all: "Semua entitas",
  order_task: "Tugas pesanan",
  quotation: "Penawaran",
  approval: "Persetujuan",
  sales_order: "Pesanan penjualan",
  conversation: "Percakapan",
  message: "Pesan",
};

const ACTION_LABELS: Record<string, string> = {
  order_created: "Pesanan dibuat",
  order_updated: "Pesanan diperbarui",
  quotation_created: "Penawaran dibuat",
  quotation_confirmed: "Penawaran disetujui pelanggan",
  quotation_rejected: "Penawaran ditolak pelanggan",
  sales_order_created: "Pesanan penjualan dibuat",
  approval_requested: "Persetujuan diminta",
  approval_granted: "Persetujuan diberikan",
  approval_rejected: "Persetujuan ditolak",
  customer_created: "Pelanggan dibuat",
  customer_updated: "Pelanggan diperbarui",
  product_created: "Produk dibuat",
  product_updated: "Produk diperbarui",
  conversation_created: "Percakapan dimulai",
  message_received: "Pesan masuk",
  message_sent: "Pesan keluar",
  human_takeover: "Diambil alih admin",
  release_to_ai: "Kembali ke asisten AI",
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

export default function ActivityLogsPage() {
  const { token } = useAuth();
  const [entityFilter, setEntityFilter] = useState("all");
  const [logs, setLogs] = useState<ActivityItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadLogs = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.listAuditLogs(token, {
        entity_type: entityFilter === "all" ? undefined : entityFilter,
        limit: 100,
      });
      setLogs(res.items);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat riwayat aktivitas");
    } finally {
      setLoading(false);
    }
  }, [token, entityFilter]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  return (
    <AppShell
      title="Riwayat Aktivitas"
      subtitle="Catatan setiap tindakan AI, keputusan persetujuan, dan pembuatan pesanan penjualan"
      actions={
        <button
          type="button"
          className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
          
          onClick={loadLogs}
          disabled={loading}
        >
          <RefreshCw className="h-4 w-4" />
          Muat Ulang
        </button>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-wrap gap-1.5 w-full max-w-xs">
          {Object.entries(ENTITY_LABELS).map(([key, label]) => (
            <FilterTab
              key={key}
              label={label}
              isActive={entityFilter === key}
              onClick={() => setEntityFilter(key)}
            />
          ))}
        </div>

        {loading && logs.length === 0 ? (
          <LoadingState message="Memuat riwayat aktivitas…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadLogs} />
        ) : logs.length === 0 ? (
          <EmptyState
            title="Belum ada catatan aktivitas"
            description="Setiap transisi workflow, keputusan persetujuan, dan pembuatan pesanan penjualan dicatat di sini."
          />
        ) : (
          <div className="rounded-md border border-divider bg-content1 overflow-hidden">
            <table className="data-table">
              <thead>
                <tr>
                  <th className="w-24">Waktu</th>
                  <th>Aktor</th>
                  <th>Aksi</th>
                  <th className="w-32">Entitas</th>
                  <th className="w-40 text-left">Detail</th>
                  <th className="w-20 text-right">Pesanan</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id} className="group">
                    <td className="font-mono text-xs text-default-500 whitespace-nowrap">
                      {formatDateTime(log.created_at)}
                    </td>
                    <td>
                      <StatusBadge status={log.actor_type} />
                    </td>
                    <td className="text-sm font-medium text-foreground">
                      {ACTION_LABELS[log.action] ?? log.action}
                    </td>
                    <td className="font-mono text-xs text-default-600">
                      {log.entity_type}:{log.entity_id.slice(0, 18)}
                    </td>
                    <td className="max-w-xs truncate font-mono text-[11px] text-default-500">
                      {Object.keys(log.details ?? {}).length > 0
                        ? JSON.stringify(log.details)
                        : "—"}
                    </td>
                    <td className="text-right">
                      {log.order_task_id ? (
                        <Link
                          href={`/orders/${log.order_task_id}`}
                          className="text-xs font-medium text-default-600 hover:underline"
                        >
                          Buka pesanan
                        </Link>
                      ) : (
                        <span className="text-xs text-default-400">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </AppShell>
  );
}
