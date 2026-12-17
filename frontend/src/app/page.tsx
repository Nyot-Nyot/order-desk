"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Inbox,
  MessageSquarePlus,
  RefreshCw,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { DemoBoothModal } from "@/components/DemoBoothModal";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  formatCurrency,
  formatHumanStatus,
  formatRelativeTime,
  humanizeSnakeCase,
} from "@/lib/format";
import type {
  ActivityItem,
  ApprovalItem,
  DashboardSummary,
  ExceptionItem,
  SystemStatus,
} from "@/types/api";

function ProgressBar({ value, label }: { value: number; label: string }) {
  return (
    <div className="space-y-2">
      <div className="flex justify-between text-xs">
        <span className="text-default-500">{label}</span>
        <span className="font-semibold text-foreground tabular-nums">{value}%</span>
      </div>
      <div className="w-full h-1.5 rounded-sm bg-default-200 overflow-hidden">
        <div
          className="h-full bg-primary transition-all duration-500"
          style={{ width: `${Math.min(value, 100)}%` }}
        />
      </div>
    </div>
  );
}

function KpiCard({
  title,
  value,
  subtitle,
  icon,
  href,
}: {
  title: string;
  value: React.ReactNode;
  subtitle: string;
  icon: React.ReactNode;
  href: string;
}) {
  return (
    <Link
      href={href}
      className="block group rounded-md border border-divider bg-content1 p-4 hover:bg-default-50 transition-colors"
    >
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-default-500 uppercase tracking-wider">
          {title}
        </span>
        <div className="flex h-8 w-8 items-center justify-center rounded-sm bg-default-100 text-default-600">
          {icon}
        </div>
      </div>
      <p className="mt-3 text-xl font-semibold tracking-tight text-foreground tabular-nums">
        {value}
      </p>
      <p className="mt-1 text-[11px] text-default-500">{subtitle}</p>
    </Link>
  );
}

function ListItem({
  children,
  onClick,
  href,
}: {
  children: React.ReactNode;
  onClick?: () => void;
  href?: string;
}) {
  const className =
    "focus-ring block rounded-md border border-transparent bg-transparent p-3 text-left hover:bg-default-50 hover:border-divider transition-colors";
  if (href) {
    return (
      <Link href={href} onClick={onClick} className={className}>
        {children}
      </Link>
    );
  }
  return (
    <div onClick={onClick} className={className}>
      {children}
    </div>
  );
}

export default function OverviewPage() {
  const { token } = useAuth();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [exceptions, setExceptions] = useState<ExceptionItem[]>([]);
  const [activity, setActivity] = useState<ActivityItem[]>([]);
  const [pendingApprovals, setPendingApprovals] = useState<ApprovalItem[]>([]);
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [demoModalOpen, setDemoModalOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [sumRes, excRes, actRes, aprRes, sysRes] = await Promise.all([
        api.getDashboardSummary(token),
        api.getDashboardExceptions(token, 6, 0),
        api.getDashboardActivity(token, 10, 0),
        api.listApprovals(token, { status: "pending", limit: 5 }),
        api.getSystemStatus(token).catch(() => null),
      ]);
      setSummary(sumRes);
      setExceptions(excRes.items);
      setActivity(actRes.items);
      setPendingApprovals(aprRes.items);
      setSystemStatus(sysRes);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat ringkasan operasional");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  const totalTasks = summary
    ? Object.values(summary.state_counts).reduce((acc, count) => acc + count, 0)
    : 0;
  const awaitingCustomerCount = summary?.state_counts.waiting_for_customer ?? 0;
  const completedTotal = summary?.state_counts.completed ?? 0;
  const stpRate =
    totalTasks > 0 ? Math.round(((summary?.auto_processed_orders ?? 0) / totalTasks) * 100) : 0;
  const interventionRate =
    totalTasks > 0
      ? Math.round(((summary?.orders_needing_attention ?? 0) / totalTasks) * 100)
      : 0;

  return (
    <AppShell
      title="Ringkasan Operasional"
      subtitle="Pantau pesanan WhatsApp, persetujuan, dan tindak lanjut hari ini"
      actions={
        <div className="flex items-center gap-2">
          {systemStatus?.demo_booth_enabled && (
            <button
              type="button"
              className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
              onClick={() => setDemoModalOpen(true)}
            >
              <MessageSquarePlus className="h-4 w-4" />
              Simulasi Chat WA
            </button>
          )}
          <button
            type="button"
            className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
            onClick={loadOverview}
            disabled={loading}
          >
            <RefreshCw className="h-4 w-4" />
            Muat Ulang
          </button>
        </div>
      }
    >
      {loading && !summary ? (
        <LoadingState message="Memuat ringkasan operasional…" />
      ) : error ? (
        <ErrorState message={error} onRetry={loadOverview} />
      ) : (
        <div className="space-y-6">
          {systemStatus && (
            <div className="rounded-md border border-divider bg-content1 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-default-500">Status Sistem:</span>
                  <span
                    className={`inline-flex items-center gap-1 rounded-sm px-2 py-1 text-[10px] font-medium ${
                      systemStatus.database === "ok"
                        ? "bg-success-50 text-success-700"
                        : "bg-danger-50 text-danger-700"
                    }`}
                  >
                    Database {systemStatus.database === "ok" ? "Terhubung" : "Gangguan"}
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-sm px-2 py-1 text-[10px] font-medium bg-muted-50 text-muted-700">
                    AI: {systemStatus.ai_provider === "nvidia_nim" ? "NVIDIA NIM" : "Simulasi Lokal"}
                  </span>
                  <span
                    className={`inline-flex items-center gap-1 rounded-sm px-2 py-1 text-[10px] font-medium ${
                      systemStatus.whatsapp_bridge === "online"
                        ? "bg-success-50 text-success-700"
                        : systemStatus.whatsapp_mode === "cloud"
                          ? "bg-primary-50 text-primary-700"
                          : "bg-muted-50 text-muted-700"
                    }`}
                  >
                    WhatsApp:{systemStatus.whatsapp_bridge === "online"
                      ? "Bridge Aktif"
                      : systemStatus.whatsapp_mode === "cloud"
                        ? "Cloud API"
                        : "Simulasi Demo"}
                  </span>
                </div>
                {systemStatus.demo_booth_enabled && (
                  <button
                    type="button"
                    className="text-xs font-medium text-default-600 hover:underline"
                    onClick={() => setDemoModalOpen(true)}
                  >
                    Coba Simulasi Pesan Masuk →
                  </button>
                )}
              </div>
            </div>
          )}

          {/* KPI Summary Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              title="Pesanan masuk hari ini"
              value={summary?.orders_received_today ?? 0}
              subtitle={`${summary?.open_conversations ?? 0} percakapan WhatsApp aktif`}
              icon={<Inbox className="h-4 w-4" />}
              href="/orders"
            />
            <KpiCard
              title="Pesanan selesai"
              value={summary?.sales_orders_created_today ?? 0}
              subtitle={`${completedTotal} total pesanan siap kirim`}
              icon={<CheckCircle2 className="h-4 w-4" />}
              href="/orders?state=completed"
            />
            <KpiCard
              title="Menunggu konfirmasi"
              value={awaitingCustomerCount}
              subtitle="Klarifikasi & penawaran terkirim"
              icon={<Clock className="h-4 w-4" />}
              href="/orders?state=waiting_for_customer"
            />
            <KpiCard
              title="Perlu perhatian"
              value={summary?.orders_needing_attention ?? 0}
              subtitle={`${summary?.pending_approvals ?? 0} menunggu persetujuan`}
              icon={<AlertTriangle className="h-4 w-4" />}
              href="/exceptions"
            />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            {/* Attention Required Panel */}
            <div className="rounded-md border border-divider bg-content1 lg:col-span-2">
              <div className="flex items-center justify-between border-b border-divider px-4 py-3">
                <div>
                  <h2 className="text-sm font-semibold text-foreground">Perlu tindak lanjut</h2>
                  <p className="text-[11px] text-default-500">
                    Pesanan yang menunggu balasan pelanggan, tinjauan admin, atau persetujuan
                  </p>
                </div>
                <Link
                  href="/exceptions"
                  className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-[11px] font-medium text-default-600 hover:bg-default-50 hover:text-foreground transition-colors"
                >
                  Lihat semua <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
              <div className="p-4 space-y-3">
                {exceptions.length === 0 && pendingApprovals.length === 0 ? (
                  <EmptyState
                    title="Semua pesanan berjalan lancar"
                    description="Belum ada pesanan yang membutuhkan tindakan manual saat ini."
                  />
                ) : (
                  <>
                    {pendingApprovals.map((apr) => (
                      <ListItem key={apr.id} href="/approvals">
                        <div className="min-w-0 space-y-1">
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-semibold text-foreground">
                              {apr.customer_name ?? "Pelanggan"}
                            </span>
                            <StatusBadge status="waiting_for_approval" label="Butuh persetujuan" />
                          </div>
                          <p className="truncate text-xs text-default-600">{apr.reason}</p>
                        </div>
                        <span className="shrink-0 text-[11px] font-medium text-default-600">
                          Tinjau →
                        </span>
                      </ListItem>
                    ))}

                    {exceptions.map((item) => (
                      <ListItem
                        key={item.order_task_id}
                        href={`/orders/${item.order_task_id}`}
                      >
                        <div className="min-w-0 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-sm font-semibold text-foreground">
                              {item.customer_name ?? "Pelanggan baru (belum terdaftar)"}
                            </span>
                            <StatusBadge status={item.workflow_state} />
                          </div>
                          <p className="truncate text-xs text-default-600">
                            {item.attention_reason || "Perlu tindak lanjut tim"}
                          </p>
                        </div>
                        <div className="shrink-0 text-right">
                          <p className="text-xs font-semibold text-foreground tabular-nums">
                            {formatCurrency(item.total_amount)}
                          </p>
                          <p className="text-[10px] text-default-400">
                            {formatRelativeTime(item.updated_at)}
                          </p>
                        </div>
                      </ListItem>
                    ))}
                  </>
                )}
              </div>
            </div>

            {/* Automation Performance Panel */}
            <div className="rounded-md border border-divider bg-content1">
              <div className="border-b border-divider px-4 py-3">
                <h2 className="text-sm font-semibold text-foreground">Efisiensi otomatisasi</h2>
                <p className="text-[11px] text-default-500">
                  Proporsi pesanan diproses otomatis vs manual
                </p>
              </div>
              <div className="p-4 space-y-4">
                <ProgressBar value={stpRate} label="Diproses otomatis tanpa kendala" />
                <ProgressBar value={interventionRate} label="Butuh bantuan admin" />

                <div className="pt-2 border-t border-divider">
                  <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                    Ringkasan status ({totalTasks} pesanan)
                  </p>
                  {totalTasks === 0 ? (
                    <p className="text-[11px] text-default-500">Belum ada pesanan masuk.</p>
                  ) : (
                    <div className="space-y-2">
                      {Object.entries(summary?.state_counts ?? {}).map(([state, count]) => (
                        <div key={state} className="flex items-center justify-between text-xs">
                          <span className="text-default-600">
                            {formatHumanStatus(state)}
                          </span>
                          <span className="font-mono font-semibold text-foreground tabular-nums">
                            {count}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* Live Order Activity Feed */}
          <div className="rounded-md border border-divider bg-content1">
            <div className="flex items-center justify-between border-b border-divider px-4 py-3">
              <div>
                <h2 className="text-sm font-semibold text-foreground">Aktivitas terbaru</h2>
                <p className="text-[11px] text-default-500">
                  Catatan otomatis tindakan AI dan tim admin
                </p>
              </div>
              <Link
                href="/activity"
                className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-[11px] font-medium text-default-600 hover:bg-default-50 hover:text-foreground transition-colors"
              >
                Semua riwayat <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
            <div className="p-4">
              {activity.length === 0 ? (
                <EmptyState
                  title="Belum ada aktivitas terbaru"
                  description="Setiap pesan masuk dan pembaruan pesanan akan muncul di sini."
                />
              ) : (
                <div className="divide-y divide-divider">
                  {activity.map((ev) => (
                    <div
                      key={ev.id}
                      className="flex flex-wrap items-center justify-between gap-2 py-3 first:pt-0 last:pb-0"
                    >
                      <div className="flex flex-wrap items-center gap-2 min-w-0">
                        <StatusBadge status={ev.actor_type} />
                        <span className="text-sm font-medium text-foreground">
                          {humanizeSnakeCase(ev.action)}
                        </span>
                      </div>
                      <div className="flex items-center gap-3">
                        {ev.order_task_id && (
                          <Link
                            href={`/orders/${ev.order_task_id}`}
                            className="text-xs font-medium text-default-600 hover:underline"
                          >
                            Buka pesanan
                          </Link>
                        )}
                        <span className="font-mono text-[11px] text-default-400">
                          {formatRelativeTime(ev.created_at)}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <DemoBoothModal
            isOpen={demoModalOpen}
            onClose={() => setDemoModalOpen(false)}
            onCompleted={loadOverview}
          />
        </div>
      )}
    </AppShell>
  );
}
