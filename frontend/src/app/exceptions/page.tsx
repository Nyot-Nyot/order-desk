"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, ExternalLink, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatCurrency, formatDateTime } from "@/lib/format";
import type { ExceptionItem } from "@/types/api";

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

function suggestedResolution(item: ExceptionItem): string {
  const val = item.validation_status;
  if (val === "requires_clarification") {
    return "Pantau balasan pelanggan di Percakapan WA atau perbarui rincian item pesanan.";
  }
  if (val === "partially_available") {
    return "Konfirmasikan ketersediaan stok parsial ke pelanggan atau sesuaikan jumlah item.";
  }
  if (val === "source_unavailable") {
    return "Periksa pembaruan stok gudang atau daftar harga produk terkait.";
  }
  if (val === "requires_human_review") {
    return "Verifikasi atau daftarkan toko pelanggan terlebih dahulu, lalu buka Detail Pesanan.";
  }
  if (item.workflow_state === "failed" || item.workflow_state === "blocked") {
    return "Periksa riwayat proses di halaman Detail Pesanan untuk melihat penyebab hambatan.";
  }
  return "Buka Detail Pesanan untuk mengecek rincian validasi dan menyelesaikan kendala.";
}

export default function ExceptionsPage() {
  const { token } = useAuth();
  const [items, setItems] = useState<ExceptionItem[]>([]);
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadExceptions = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.getDashboardExceptions(token, 100, 0);
      setItems(res.items);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat daftar kendala");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadExceptions();
  }, [loadExceptions]);

  const filtered =
    filter === "all" ? items : items.filter((item) => item.workflow_state === filter);

  return (
    <AppShell
      title="Perlu Perhatian"
      subtitle="Pesanan yang tertahan karena produk belum jelas, stok terbatas, atau pelanggan baru"
      actions={
        <button
          type="button"
          className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
          
          onClick={loadExceptions}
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
            key="all"
            label={`Semua (${items.length})`}
            isActive={filter === "all"}
            onClick={() => setFilter("all")}
          />
          <FilterTab
            key="human_required"
            label="Butuh Tinjauan Admin"
            isActive={filter === "human_required"}
            onClick={() => setFilter("human_required")}
          />
          <FilterTab
            key="waiting_for_customer"
            label="Menunggu Balasan Pelanggan"
            isActive={filter === "waiting_for_customer"}
            onClick={() => setFilter("waiting_for_customer")}
          />
          <FilterTab
            key="blocked"
            label="Tertahan"
            isActive={filter === "blocked"}
            onClick={() => setFilter("blocked")}
          />
          <FilterTab
            key="failed"
            label="Gagal"
            isActive={filter === "failed"}
            onClick={() => setFilter("failed")}
          />
        </div>

        {loading && items.length === 0 ? (
          <LoadingState message="Memuat daftar kendala…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadExceptions} />
        ) : filtered.length === 0 ? (
          <EmptyState
            title="Tidak ada kendala pada filter ini"
            description="Semua pesanan berjalan lancar tanpa hambatan."
          />
        ) : (
          <div className="space-y-3">
            {filtered.map((item) => (
              <div
                key={item.order_task_id}
                className="rounded-md border border-divider bg-content1 overflow-hidden"
              >
                <div className="flex flex-wrap items-center justify-between gap-3 p-4">
                  <div className="min-w-0 space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <AlertTriangle className="h-4 w-4 text-default-500 shrink-0" />
                      <Link
                        href={`/orders/${item.order_task_id}`}
                        className="text-sm font-semibold text-foreground hover:underline"
                      >
                        {item.customer_name ?? "Pelanggan baru (belum terdaftar)"}
                      </Link>
                      <StatusBadge status={item.workflow_state ?? item.validation_status} />
                    </div>
                    <p className="text-xs text-default-600">
                      {item.attention_reason || "Membutuhkan verifikasi dari admin."}
                    </p>
                    <p className="text-xs text-default-600">
                      <span className="font-semibold text-default-700">Langkah disarankan:</span>{" "}
                      {suggestedResolution(item)}
                    </p>
                  </div>

                  <div className="flex shrink-0 flex-row items-center justify-between gap-3 sm:flex-col sm:items-end">
                    <div className="text-left sm:text-right">
                      <p className="font-mono text-sm font-semibold text-foreground tabular-nums">
                        {formatCurrency(item.total_amount)}
                      </p>
                      <p className="text-[10px] text-default-400">
                        Diperbarui {formatDateTime(item.updated_at)}
                      </p>
                    </div>
                    <Link
                      href={`/orders/${item.order_task_id}`}
                      className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                    >
                      Tangani Pesanan <ExternalLink className="h-3 w-3" />
                    </Link>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
