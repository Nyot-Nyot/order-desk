"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AlertTriangle, ExternalLink, Plus, RefreshCw, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatCurrency, formatDateTime } from "@/lib/format";
import { hasPermission } from "@/lib/rbac";
import type { CreateOrderDraftRequest, OrderTask } from "@/types/api";

const FILTER_TABS = [
  { key: "all", label: "Semua", state: "" },
  { key: "quotation_ready", label: "Siap Penawaran", state: "quotation_ready" },
  { key: "waiting_for_customer", label: "Menunggu Pelanggan", state: "waiting_for_customer" },
  { key: "waiting_for_approval", label: "Butuh Persetujuan", state: "waiting_for_approval" },
  { key: "human_required", label: "Perlu Admin", state: "human_required" },
  { key: "completed", label: "Selesai", state: "completed" },
  { key: "cancelled", label: "Dibatalkan", state: "cancelled" },
];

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

function OrdersListContent() {
  const searchParams = useSearchParams();
  const initialState = searchParams.get("state") || "all";
  const { token } = useAuth();

  const [selectedTab, setSelectedTab] = useState<string>(
    FILTER_TABS.some((t) => t.key === initialState) ? initialState : "all",
  );
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [orders, setOrders] = useState<OrderTask[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [liveRefresh, setLiveRefresh] = useState(true);

  const { user } = useAuth();
  const canCreateDraft = hasPermission(user?.role, "edit_order_draft");
  const [createOpen, setCreateOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [customerIdentifier, setCustomerIdentifier] = useState("");
  const [whatsappNumber, setWhatsappNumber] = useState("");
  const [deliveryAddress, setDeliveryAddress] = useState("");
  const [draftItems, setDraftItems] = useState<Array<{
    product_query: string;
    sku: string | null;
    quantity: number;
    unit: string;
  }>>([{ product_query: "", sku: null, quantity: 1, unit: "pcs" }]);

  const handleAddItem = () => {
    setDraftItems([...draftItems, { product_query: "", sku: null, quantity: 1, unit: "pcs" }]);
  };

  const handleRemoveItem = (idx: number) => {
    setDraftItems(draftItems.filter((_, i) => i !== idx));
  };

  const handleCreateDraft = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!token) return;
    setCreating(true);
    setCreateError(null);
    try {
      const body: CreateOrderDraftRequest = {
        customer_identifier: customerIdentifier.trim() || undefined,
        whatsapp_number: whatsappNumber.trim() || undefined,
        delivery_address: deliveryAddress.trim() || undefined,
        items: draftItems.map((it) => ({
          product_query: it.product_query,
          sku: it.sku || undefined,
          quantity: it.quantity,
          unit: it.unit,
        })),
      };
      await api.createOrderDraft(token, body);
      setCreateOpen(false);
      setDraftItems([{ product_query: "", sku: null, quantity: 1, unit: "pcs" }]);
      setCustomerIdentifier("");
      setWhatsappNumber("");
      setDeliveryAddress("");
      await loadOrders();
    } catch (err) {
      setCreateError(err instanceof ApiClientError ? err.message : "Gagal membuat draft pesanan");
    } finally {
      setCreating(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search.trim()), 250);
    return () => clearTimeout(timer);
  }, [search]);

  const loadOrders = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    const activeTab = FILTER_TABS.find((t) => t.key === selectedTab);
    try {
      const res = await api.listOrders(token, {
        workflow_state: activeTab?.state || undefined,
        search: debouncedSearch || undefined,
        limit: 100,
      });
      setOrders(res.items);
      setTotal(res.meta.total);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat pesanan");
    } finally {
      setLoading(false);
    }
  }, [token, selectedTab, debouncedSearch]);

  useEffect(() => {
    void loadOrders();
  }, [loadOrders]);

  useEffect(() => {
    if (!liveRefresh || !token) return;
    const interval = setInterval(() => {
      void loadOrders();
    }, 5000);
    return () => clearInterval(interval);
  }, [liveRefresh, token, loadOrders]);

  return (
    <AppShell
      title="Pesanan Masuk"
      subtitle={`${total} pesanan dipantau secara otomatis & real-time`}
      actions={
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-2 rounded-md border border-divider bg-content1 px-2.5 py-1.5 text-xs cursor-pointer select-none">
            <input
              type="checkbox"
              checked={liveRefresh}
              onChange={(e) => setLiveRefresh(e.target.checked)}
              className="focus:ring-2 focus:ring-primary rounded border-default-300 text-primary"
              aria-label="Refresh otomatis setiap 5 detik"
            />
            <span>Otomatis 5 detik</span>
          </label>
          {canCreateDraft && (
            <button
              type="button"
              className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
              onClick={() => setCreateOpen(true)}
            >
              <Plus className="h-4 w-4" />
              Buat Pesanan
            </button>
          )}
          <button
            type="button"
            className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors disabled:opacity-50 disabled:pointer-events-none"
            onClick={loadOrders}
            disabled={loading}
          >
            <RefreshCw className="h-4 w-4" />
            Muat Ulang
          </button>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap gap-1.5">
            {FILTER_TABS.map((tab) => (
              <FilterTab
                key={tab.key}
                label={tab.label}
                isActive={selectedTab === tab.key}
                onClick={() => setSelectedTab(tab.key)}
              />
            ))}
          </div>

          <div className="relative w-full lg:w-72">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-default-400" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Cari nama toko atau referensi pesanan…"
              className="focus-ring w-full rounded-md border border-divider bg-content1 pl-10 pr-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
              aria-label="Cari pesanan"
            />
          </div>
        </div>

        {loading && orders.length === 0 ? (
          <LoadingState message="Memuat pesanan…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadOrders} />
        ) : orders.length === 0 ? (
          <EmptyState
            title="Tidak ada pesanan yang cocok"
            description="Atur filter status alur kerja atau kueri pencarian untuk meninjau tugas pesanan lain."
          />
        ) : (
          <div className="rounded-md border border-divider bg-content1 overflow-hidden">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Pelanggan</th>
                  <th className="w-20">Referensi</th>
                  <th className="w-16 text-right">Item</th>
                  <th className="w-24 text-right">Total</th>
                  <th className="w-24">Waktu</th>
                  <th className="w-20">Status</th>
                  <th className="w-16 text-right">Aksi</th>
                </tr>
              </thead>
              <tbody>
                {orders.map((order) => (
                  <tr key={order.id} className="group">
                    <td className="min-w-0">
                      <div>
                        <Link
                          href={`/orders/${order.id}`}
                          className="text-sm font-semibold text-foreground hover:underline"
                        >
                          {order.customer_name ?? "Pelanggan baru (belum terdaftar)"}
                        </Link>
                        {order.requires_attention && (
                          <span className="ml-2 inline-flex items-center gap-1 rounded-sm border border-danger bg-danger-50 px-1.5 py-0.5 text-[10px] font-semibold text-danger-700" title="Perlu tindakan">
                            <AlertTriangle className="h-3 w-3" />
                            Perlu tindakan
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="font-mono text-xs text-default-500 whitespace-nowrap">
                      {order.task_number}
                    </td>
                    <td className="text-sm text-default-600 text-right tabular-nums">
                      {order.draft?.items.length ?? 0}
                    </td>
                    <td className="font-mono text-sm font-semibold text-foreground text-right tabular-nums">
                      {formatCurrency(order.draft?.total_amount, order.draft?.currency)}
                    </td>
                    <td className="text-xs text-default-500">
                      {formatDateTime(order.created_at)}
                    </td>
                    <td>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <StatusBadge status={order.workflow_state} />
                        {order.attention_reason && (
                          <span className="flex items-center gap-1 rounded-sm border border-warning bg-warning-50 px-1.5 py-0.5 text-[10px] font-semibold text-warning-700" title={order.attention_reason}>
                            <AlertTriangle className="h-3 w-3" />
                            {order.attention_reason.length > 20 ? order.attention_reason.slice(0, 20) + "…" : order.attention_reason}
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="text-right">
                      <Link
                        href={`/orders/${order.id}`}
                        className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-xs font-medium text-default-600 hover:bg-default-50 hover:text-primary transition-colors"
                      >
                        Detail <ExternalLink className="h-3 w-3" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {createError && (
          <div className="rounded-md border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
            {createError}
          </div>
        )}

        <div
          id="create-draft-modal"
          role="dialog"
          aria-modal="true"
          aria-labelledby="create-draft-title"
          className={`fixed inset-0 z-50 flex items-center justify-center ${createOpen ? "block" : "hidden"}`}
        >
          <div className="fixed inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setCreateOpen(false)} />
          <div className="relative mx-4 w-full max-w-lg">
            <div className="rounded-md border border-divider bg-content1 p-6 shadow-lg">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 id="create-draft-title" className="text-base font-semibold text-foreground">
                    Buat Draft Pesanan
                  </h3>
                  <p className="text-[11px] text-default-500">
                    Buat dan validasi secara deterministik draft pesanan baru.
                  </p>
                </div>
                <button
                  type="button"
                  className="focus-ring rounded-md border border-divider bg-content1 p-2 text-default-400 hover:bg-default-50 hover:text-default-600 transition-colors"
                  onClick={() => setCreateOpen(false)}
                  aria-label="Tutup modal"
                >
                  <span className="sr-only">Tutup</span>
                  <span className="block h-6 w-6" dangerouslySetInnerHTML={{ __html: '&times;' }} />
                </button>
              </div>
              <form id="create-draft-form" onSubmit={handleCreateDraft} className="space-y-4">
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                  <div className="col-span-3 sm:col-span-2 space-y-2">
                    <label className="field-label">Pelanggan (kode, nama, atau WhatsApp)</label>
                    <input
                      type="text"
                      value={customerIdentifier}
                      onChange={(e) => setCustomerIdentifier(e.target.value)}
                      placeholder="Contoh: CUST-001 atau +6281234567890"
                      className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                    />
                  </div>
                  <div className="col-span-3 sm:col-span-1 space-y-2">
                    <label className="field-label">Nomor WhatsApp</label>
                    <input
                      type="tel"
                      value={whatsappNumber}
                      onChange={(e) => setWhatsappNumber(e.target.value)}
                      placeholder="+62 812…"
                      className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                    />
                  </div>
                  <div className="col-span-3 space-y-2">
                    <label className="field-label">Alamat Pengiriman</label>
                    <input
                      type="text"
                      value={deliveryAddress}
                      onChange={(e) => setDeliveryAddress(e.target.value)}
                      placeholder="Jl. Raya No. 1, Jakarta"
                      className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                    />
                  </div>
                </div>

                <div className="border-t border-divider pt-4 space-y-3">
                  <div className="flex items-center justify-between mb-2">
                    <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                      Item draft ({draftItems.length})
                    </p>
                    <button
                      type="button"
                      className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                      onClick={handleAddItem}
                    >
                      <Plus className="h-3 w-3" />
                      Tambah Item
                    </button>
                  </div>
                  <div className="space-y-2">
                    {draftItems.map((item, idx) => (
                      <div key={idx} className="rounded-sm border border-divider p-3 space-y-2">
                        <div className="grid grid-cols-1 gap-2 sm:grid-cols-5 items-end">
                          <input
                            value={item.product_query}
                            onChange={(v) =>
                              setDraftItems(
                                draftItems.map((it, i) =>
                                  i === idx ? { ...it, product_query: v.target.value } : it
                                )
                              )
                            }
                            placeholder="Nama produk atau SKU…"
                            className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                          />
                          <input
                            value={item.sku ?? ""}
                            onChange={(v) =>
                              setDraftItems(
                                draftItems.map((it, i) =>
                                  i === idx ? { ...it, sku: v.target.value || null } : it
                                )
                              )
                            }
                            placeholder="SKU (opsional)"
                            className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                          />
                          <input
                            type="number"
                            value={String(item.quantity)}
                            onChange={(v) => {
                              const q = parseFloat(v.target.value);
                              setDraftItems(
                                draftItems.map((it, i) =>
                                  i === idx
                                    ? { ...it, quantity: isNaN(q) || q <= 0 ? 1 : q }
                                    : it
                                )
                              );
                            }}
                            placeholder="Qty"
                            className="focus-ring w-20 rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                          />
                          <input
                            value={item.unit}
                            onChange={(v) =>
                              setDraftItems(
                                draftItems.map((it, i) =>
                                  i === idx ? { ...it, unit: v.target.value || "pcs" } : it
                                )
                              )
                            }
                            placeholder="Unit"
                            className="focus-ring w-24 rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                          />
                          {draftItems.length > 1 && (
                            <button
                              type="button"
                              className="focus-ring rounded-sm border border-divider bg-content1 p-1.5 text-default-400 hover:bg-default-50 hover:text-danger-600 transition-colors"
                              onClick={() => handleRemoveItem(idx)}
                              aria-label="Hapus item"
                            >
                              <AlertTriangle className="h-3 w-3" />
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </form>
              <div className="mt-4 flex justify-end gap-2">
                <button
                  type="button"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                  onClick={() => setCreateOpen(false)}
                >
                  Batal
                </button>
                <button
                  type="submit"
                  form="create-draft-form"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                  disabled={creating}
                >
                  {creating ? "Memproses…" : "Buat &amp; Validasi Draft"}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}

export default function OrdersPage() {
  return (
    <Suspense fallback={<LoadingState message="Memuat pesanan…" />}>
      <OrdersListContent />
    </Suspense>
  );
}
