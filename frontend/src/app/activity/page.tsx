"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Button,
  Select,
  SelectItem,
  Table,
  TableBody,
  TableCell,
  TableColumn,
  TableHeader,
  TableRow,
} from "@heroui/react";
import { RefreshCw } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDateTime, humanizeSnakeCase } from "@/lib/format";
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
        <Button
          size="sm"
          variant="bordered"
          startContent={<RefreshCw className="h-4 w-4" />}
          onPress={loadLogs}
          isLoading={loading}
        >
          Muat Ulang
        </Button>
      }
    >
      <div className="space-y-4">
        <Select
          aria-label="Filter jenis entitas"
          selectedKeys={[entityFilter]}
          onSelectionChange={(keys) => {
            const first = Array.from(keys)[0];
            if (first) setEntityFilter(String(first));
          }}
          size="sm"
          variant="bordered"
          className="max-w-xs"
        >
          {Object.entries(ENTITY_LABELS).map(([key, label]) => (
            <SelectItem key={key}>{label}</SelectItem>
          ))}
        </Select>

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
          <Table
            aria-label="Tabel riwayat aktivitas"
            isStriped
            classNames={{
              wrapper: "border border-divider bg-content1 rounded-xl",
              th: "bg-default-50 text-default-500 text-xs font-semibold",
            }}
          >
            <TableHeader>
              <TableColumn>Waktu</TableColumn>
              <TableColumn>Aktor</TableColumn>
              <TableColumn>Aksi</TableColumn>
              <TableColumn>Entitas</TableColumn>
              <TableColumn>Detail</TableColumn>
              <TableColumn align="end">Pesanan</TableColumn>
            </TableHeader>
            <TableBody>
              {logs.map((log) => (
                <TableRow key={log.id}>
                  <TableCell className="font-mono text-xs text-slate-500 whitespace-nowrap">
                    {formatDateTime(log.created_at)}
                  </TableCell>
                  <TableCell>
                    <StatusBadge status={log.actor_type} label={log.actor_type} />
                  </TableCell>
                  <TableCell className="text-sm font-medium text-slate-900">
                    {ACTION_LABELS[log.action] ?? humanizeSnakeCase(log.action)}
                  </TableCell>
                  <TableCell className="font-mono text-xs text-slate-600">
                    {log.entity_type}:{log.entity_id.slice(0, 18)}
                  </TableCell>
                  <TableCell className="max-w-xs truncate font-mono text-[11px] text-slate-500">
                    {Object.keys(log.details ?? {}).length > 0
                      ? JSON.stringify(log.details)
                      : "—"}
                  </TableCell>
                  <TableCell>
                    {log.order_task_id ? (
                      <Link
                        href={`/orders/${log.order_task_id}`}
                        className="text-xs font-medium text-default-600 hover:underline"
                      >
                        Buka pesanan
                      </Link>
                    ) : (
                      <span className="text-xs text-slate-400">—</span>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </div>
    </AppShell>
  );
}
