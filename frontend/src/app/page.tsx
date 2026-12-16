"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Button, Card, CardBody, CardHeader, Progress } from "@heroui/react";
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
      setError(err instanceof ApiClientError ? err.message : "Failed to load dashboard overview");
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
            <Button
              size="sm"
              color="primary"
              variant="flat"
              startContent={<MessageSquarePlus className="h-3.5 w-3.5" />}
              onPress={() => setDemoModalOpen(true)}
            >
              Simulasi Chat WA
            </Button>
          )}
          <Button
            size="sm"
            variant="bordered"
            startContent={<RefreshCw className="h-3.5 w-3.5" />}
            onPress={loadOverview}
            isLoading={loading}
          >
            Muat Ulang
          </Button>
        </div>
      }
    >
      {loading && !summary ? (
        <LoadingState message="Loading operational summary…" />
      ) : error ? (
        <ErrorState message={error} onRetry={loadOverview} />
      ) : (
        <div className="space-y-6">
          {systemStatus && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-divider bg-content1 px-4 py-2.5 text-xs shadow-sm">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-semibold text-foreground">Status Sistem:</span>
                <span className="inline-flex items-center gap-1 rounded-full bg-success-50 px-2.5 py-0.5 font-medium text-success">
                  Database {systemStatus.database === "ok" ? "Terhubung" : "Gangguan"}
                </span>
                <span className="inline-flex items-center gap-1 rounded-full bg-primary-50 px-2.5 py-0.5 font-medium text-primary">
                  AI: {systemStatus.ai_provider === "nvidia_nim" ? "NVIDIA NIM" : "Simulasi Lokal"}
                </span>
                <span className="inline-flex items-center gap-1 rounded-full bg-default-100 px-2.5 py-0.5 font-medium text-default-700">
                  WhatsApp: {systemStatus.whatsapp_bridge === "online" ? "Bridge Aktif" : systemStatus.whatsapp_mode === "cloud" ? "Cloud API" : "Simulasi Demo"}
                </span>
              </div>
              {systemStatus.demo_booth_enabled && (
                <button
                  type="button"
                  onClick={() => setDemoModalOpen(true)}
                  className="font-medium text-primary hover:underline"
                >
                  Coba Simulasi Pesan Masuk &rarr;
                </button>
              )}
            </div>
          )}

          {/* KPI Summary Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Link href="/orders" className="block group">
              <Card shadow="sm" className="border border-divider bg-content1 transition-all group-hover:border-primary/40 group-hover:shadow-md">
                <CardBody className="p-5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase tracking-wider text-default-500">
                      Pesanan Masuk Hari Ini
                    </span>
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary-50 text-primary">
                      <Inbox className="h-4 w-4" />
                    </div>
                  </div>
                  <p className="mt-3 text-3xl font-bold tracking-tight text-foreground">
                    {summary?.orders_received_today ?? 0}
                  </p>
                  <p className="mt-1 text-xs text-default-500">
                    {summary?.open_conversations ?? 0} percakapan WhatsApp aktif
                  </p>
                </CardBody>
              </Card>
            </Link>

            <Link href="/orders?state=completed" className="block group">
              <Card shadow="sm" className="border border-divider bg-content1 transition-all group-hover:border-success/40 group-hover:shadow-md">
                <CardBody className="p-5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase tracking-wider text-default-500">
                      Pesanan Selesai
                    </span>
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-success-50 text-success">
                      <CheckCircle2 className="h-4 w-4" />
                    </div>
                  </div>
                  <p className="mt-3 text-3xl font-bold tracking-tight text-foreground">
                    {summary?.sales_orders_created_today ?? 0}
                  </p>
                  <p className="mt-1 text-xs text-default-500">
                    {completedTotal} total pesanan siap kirim
                  </p>
                </CardBody>
              </Card>
            </Link>

            <Link href="/orders?state=waiting_for_customer" className="block group">
              <Card shadow="sm" className="border border-divider bg-content1 transition-all group-hover:border-warning/40 group-hover:shadow-md">
                <CardBody className="p-5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase tracking-wider text-default-500">
                      Menunggu Konfirmasi
                    </span>
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-warning-50 text-warning">
                      <Clock className="h-4 w-4" />
                    </div>
                  </div>
                  <p className="mt-3 text-3xl font-bold tracking-tight text-foreground">
                    {awaitingCustomerCount}
                  </p>
                  <p className="mt-1 text-xs text-default-500">
                    Klarifikasi &amp; penawaran terkirim
                  </p>
                </CardBody>
              </Card>
            </Link>

            <Link href="/exceptions" className="block group">
              <Card shadow="sm" className="border border-divider bg-content1 transition-all group-hover:border-danger/40 group-hover:shadow-md">
                <CardBody className="p-5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase tracking-wider text-default-500">
                      Perlu Perhatian
                    </span>
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-danger-50 text-danger">
                      <AlertTriangle className="h-4 w-4" />
                    </div>
                  </div>
                  <p className="mt-3 text-3xl font-bold tracking-tight text-foreground">
                    {summary?.orders_needing_attention ?? 0}
                  </p>
                  <p className="mt-1 text-xs text-default-500">
                    {summary?.pending_approvals ?? 0} menunggu persetujuan
                  </p>
                </CardBody>
              </Card>
            </Link>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            {/* Attention Required Panel */}
            <Card shadow="sm" className="border border-divider bg-content1 lg:col-span-2">
              <CardHeader className="flex items-center justify-between border-b border-divider px-5 py-4">
                <div>
                  <h2 className="text-sm font-semibold text-foreground">Perlu Tindak Lanjut</h2>
                  <p className="text-xs text-default-500">
                    Pesanan yang menunggu balasan pelanggan, tinjauan admin, atau persetujuan
                  </p>
                </div>
                <Button
                  as={Link}
                  href="/exceptions"
                  size="sm"
                  variant="flat"
                  color="primary"
                  endContent={<ArrowRight className="h-3.5 w-3.5" />}
                >
                  Lihat Semua
                </Button>
              </CardHeader>
              <CardBody className="p-5">
                {exceptions.length === 0 && pendingApprovals.length === 0 ? (
                  <EmptyState
                    title="Semua pesanan berjalan lancar"
                    description="Belum ada pesanan yang membutuhkan tindakan manual saat ini."
                  />
                ) : (
                  <div className="space-y-3">
                    {pendingApprovals.map((apr) => (
                      <Link
                        key={apr.id}
                        href="/approvals"
                        className="flex items-center justify-between gap-4 rounded-xl border border-amber-200 bg-amber-50/50 p-3.5 transition hover:bg-amber-50"
                      >
                        <div className="min-w-0 space-y-1">
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-semibold text-slate-900">
                              {apr.customer_name ?? "Pelanggan"}
                            </span>
                            <StatusBadge status="waiting_for_approval" label="Butuh Persetujuan" />
                          </div>
                          <p className="truncate text-xs text-slate-700">
                            {apr.reason}
                          </p>
                        </div>
                        <span className="shrink-0 text-xs font-medium text-[#0F4C81]">
                          Tinjau &rarr;
                        </span>
                      </Link>
                    ))}

                    {exceptions.map((item) => (
                      <Link
                        key={item.order_task_id}
                        href={`/orders/${item.order_task_id}`}
                        className="flex items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-3.5 transition hover:border-slate-300"
                      >
                        <div className="min-w-0 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-sm font-semibold text-slate-900">
                              {item.customer_name ?? "Pelanggan Baru (Belum Terdaftar)"}
                            </span>
                            <StatusBadge status={item.workflow_state} />
                          </div>
                          <p className="truncate text-xs text-slate-600">
                            {item.attention_reason || "Perlu tindak lanjut tim"}
                          </p>
                        </div>
                        <div className="shrink-0 text-right">
                          <p className="text-xs font-semibold text-slate-900">
                            {formatCurrency(item.total_amount)}
                          </p>
                          <p className="text-[11px] text-slate-400">
                            {formatRelativeTime(item.updated_at)}
                          </p>
                        </div>
                      </Link>
                    ))}
                  </div>
                )}
              </CardBody>
            </Card>

            {/* Automation Performance Panel */}
            <Card shadow="sm" className="border border-divider bg-content1">
              <CardHeader className="border-b border-divider px-5 py-4">
                <div>
                  <h2 className="text-sm font-semibold text-foreground">Efisiensi Otomatisasi</h2>
                  <p className="text-xs text-default-500">Proporsi pesanan diproses otomatis vs manual</p>
                </div>
              </CardHeader>
              <CardBody className="space-y-5 p-5">
                <div className="space-y-2">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-600">Diproses Otomatis Tanpa Kendala</span>
                    <span className="font-semibold text-slate-900">{stpRate}%</span>
                  </div>
                  <Progress value={stpRate} color="success" size="sm" aria-label="Tingkat Otomatisasi" />
                </div>

                <div className="space-y-2">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-600">Butuh Bantuan Admin</span>
                    <span className="font-semibold text-slate-900">{interventionRate}%</span>
                  </div>
                  <Progress
                    value={interventionRate}
                    color="warning"
                    size="sm"
                    aria-label="Tingkat Tinjauan Admin"
                  />
                </div>

                <div className="space-y-2 pt-2 border-t border-slate-100">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Ringkasan Status ({totalTasks} pesanan)
                  </p>
                  {totalTasks === 0 ? (
                    <p className="text-xs text-slate-500">Belum ada pesanan masuk.</p>
                  ) : (
                    <div className="space-y-2">
                      {Object.entries(summary?.state_counts ?? {}).map(([state, count]) => (
                        <div key={state} className="flex items-center justify-between text-xs">
                          <span className="text-slate-600">{formatHumanStatus(state)}</span>
                          <span className="font-mono font-semibold text-slate-900">{count}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </CardBody>
            </Card>
          </div>

          {/* Live Order Activity Feed */}
          <Card shadow="sm" className="border border-divider bg-content1">
            <CardHeader className="flex items-center justify-between border-b border-divider px-5 py-4">
              <div>
                <h2 className="text-sm font-semibold text-foreground">Aktivitas Terbaru</h2>
                <p className="text-xs text-default-500">
                  Catatan otomatis tindakan AI dan tim admin
                </p>
              </div>
              <Button
                as={Link}
                href="/activity"
                size="sm"
                variant="flat"
                color="primary"
                endContent={<ArrowRight className="h-3.5 w-3.5" />}
              >
                Semua Riwayat
              </Button>
            </CardHeader>
            <CardBody className="p-5">
              {activity.length === 0 ? (
                <EmptyState
                  title="Belum ada aktivitas terbaru"
                  description="Setiap pesan masuk dan pembaruan pesanan akan muncul di sini."
                />
              ) : (
                <div className="divide-y divide-slate-100">
                  {activity.map((ev) => (
                    <div
                      key={ev.id}
                      className="flex flex-wrap items-center justify-between gap-2 py-2.5 first:pt-0 last:pb-0"
                    >
                      <div className="flex flex-wrap items-center gap-2.5 min-w-0">
                        <StatusBadge status={ev.actor_type} />
                        <span className="text-sm font-medium text-slate-900">
                          {humanizeSnakeCase(ev.action)}
                        </span>
                      </div>
                      <div className="flex items-center gap-3">
                        {ev.order_task_id && (
                          <Link
                            href={`/orders/${ev.order_task_id}`}
                            className="text-xs font-medium text-[#0F4C81] hover:underline"
                          >
                            Buka Pesanan
                          </Link>
                        )}
                        <span className="font-mono text-[11px] text-slate-400">
                          {formatRelativeTime(ev.created_at)}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardBody>
          </Card>
        </div>
      )}

      <DemoBoothModal
        isOpen={demoModalOpen}
        onClose={() => setDemoModalOpen(false)}
        onCompleted={loadOverview}
      />
    </AppShell>
  );
}
