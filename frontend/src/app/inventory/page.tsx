"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Boxes,
  CheckCircle2,
  Clock,
  PackageCheck,
  PackagePlus,
  PackageX,
  RefreshCw,
  Search,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDateTime, formatQuantity } from "@/lib/format";
import { hasPermission } from "@/lib/rbac";
import type {
  InventoryItem,
  InventoryStockStatus,
  InventorySummary,
} from "@/types/api";

const STATUS_OPTIONS: Array<{ value: "" | InventoryStockStatus; label: string }> = [
  { value: "", label: "Semua status" },
  { value: "available", label: "Tersedia" },
  { value: "out_of_stock", label: "Stok Habis" },
  { value: "stale", label: "Data Usang" },
  { value: "unrecorded", label: "Belum Tercatat" },
];

function formatStock(value: string | null, unit: string | null): string {
  if (value === null) return "—";
  return `${formatQuantity(value)}${unit ? ` ${unit}` : ""}`;
}

function SummaryCard({
  label,
  value,
  hint,
  icon,
  iconClassName = "bg-default-100 text-default-600",
  active = false,
  onClick,
}: {
  label: string;
  value: number;
  hint: string;
  icon: React.ReactNode;
  iconClassName?: string;
  active?: boolean;
  onClick?: () => void;
}) {
  const className = `rounded-md border p-4 text-left transition-colors ${
    active
      ? "border-primary bg-primary-50"
      : "border-divider bg-content1 hover:bg-default-50"
  }`;
  const content = (
    <>
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-medium uppercase tracking-wider text-default-500">
          {label}
        </span>
        <span
          className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-sm ${iconClassName}`}
        >
          {icon}
        </span>
      </div>
      <p className="mt-3 text-xl font-semibold tracking-tight text-foreground tabular-nums">
        {value}
      </p>
      <p className="mt-1 text-[11px] text-default-500">{hint}</p>
    </>
  );
  if (!onClick) {
    return <div className={className}>{content}</div>;
  }
  return (
    <button
      type="button"
      className={`focus-ring ${className}`}
      aria-pressed={active}
      onClick={onClick}
    >
      {content}
    </button>
  );
}

export default function InventoryPage() {
  const { token, user } = useAuth();
  const canManage = hasPermission(user?.role, "manage_products");

  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"" | InventoryStockStatus>("");
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [summary, setSummary] = useState<InventorySummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingItem, setEditingItem] = useState<InventoryItem | null>(null);
  const [modalMode, setModalMode] = useState<"set" | "adjust">("set");
  const [quantityInput, setQuantityInput] = useState("");
  const [unitInput, setUnitInput] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search.trim()), 250);
    return () => clearTimeout(timer);
  }, [search]);

  const loadInventory = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.listInventory(token, {
        search: debouncedSearch || undefined,
        status: statusFilter || undefined,
        limit: 200,
      });
      setItems(res.items);
      setSummary(res.summary);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat data stok");
    } finally {
      setLoading(false);
    }
  }, [token, debouncedSearch, statusFilter]);

  useEffect(() => {
    void loadInventory();
  }, [loadInventory]);

  const openStockModal = (item: InventoryItem, mode: "set" | "adjust" = "set") => {
    setEditingItem(item);
    setModalMode(mode);
    setQuantityInput(mode === "set" ? item.available_quantity ?? "0" : "");
    setUnitInput(item.unit ?? item.selling_unit);
    setFormError(null);
    setNotice(null);
    setModalOpen(true);
  };

  const closeStockModal = () => {
    if (submitting) return;
    setModalOpen(false);
    setFormError(null);
  };

  const switchModalMode = (mode: "set" | "adjust") => {
    if (!editingItem || mode === modalMode) return;
    setModalMode(mode);
    setFormError(null);
    setQuantityInput(mode === "set" ? editingItem.available_quantity ?? "0" : "");
  };

  const submitStock = async () => {
    if (!token || !editingItem) return;
    const trimmed = quantityInput.trim();
    const parsed = Number(trimmed);
    if (!trimmed || !Number.isFinite(parsed)) {
      setFormError("Masukkan angka jumlah stok yang valid.");
      return;
    }
    if (modalMode === "set" && parsed < 0) {
      setFormError("Jumlah stok tersedia tidak boleh negatif.");
      return;
    }
    if (modalMode === "adjust" && parsed === 0) {
      setFormError("Jumlah penyesuaian tidak boleh 0. Contoh: 10 atau -5.");
      return;
    }

    setSubmitting(true);
    setFormError(null);
    try {
      const unit = unitInput.trim() || undefined;
      const warehouseId = editingItem.warehouse_id || "MAIN";
      if (modalMode === "set") {
        await api.setInventoryStock(token, editingItem.product_id, {
          available_quantity: parsed,
          unit,
          warehouse_id: warehouseId,
        });
      } else {
        await api.adjustInventoryStock(token, editingItem.product_id, {
          delta: parsed,
          unit,
          warehouse_id: warehouseId,
        });
      }
      setModalOpen(false);
      setNotice(
        `Stok ${editingItem.sku} (${editingItem.product_name}) berhasil diperbarui.`,
      );
      await loadInventory();
    } catch (err) {
      setFormError(
        err instanceof ApiClientError ? err.message : "Gagal memperbarui stok barang",
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void submitStock();
  };

  const filterActive = Boolean(debouncedSearch || statusFilter);
  const activeUnit = editingItem?.unit ?? editingItem?.selling_unit ?? null;

  return (
    <AppShell
      title="Manajemen Stok"
      subtitle="Pantau ketersediaan barang dan perbarui jumlah stok gudang utama"
      actions={
        <button
          type="button"
          className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
          onClick={() => void loadInventory()}
          disabled={loading}
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Muat Ulang
        </button>
      }
    >
      <div className="space-y-4">
        {notice && (
          <div
            className="flex items-start justify-between gap-3 rounded-md border border-success bg-success-50 px-3 py-2 text-xs text-success-800"
            role="status"
          >
            <span className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              {notice}
            </span>
            <button
              type="button"
              className="focus-ring rounded-sm p-0.5 text-success-700 hover:bg-success-100 transition-colors"
              onClick={() => setNotice(null)}
              aria-label="Tutup pemberitahuan"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {summary && (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
            <SummaryCard
              label="Total Produk"
              value={summary.total_products}
              hint="Produk dalam katalog toko"
              icon={<Boxes className="h-4 w-4" />}
            />
            <SummaryCard
              label="Tersedia"
              value={summary.available_count}
              hint="Stok cukup untuk dijual"
              icon={<PackageCheck className="h-4 w-4" />}
              iconClassName="bg-success-50 text-success-700"
              active={statusFilter === "available"}
              onClick={() =>
                setStatusFilter(statusFilter === "available" ? "" : "available")
              }
            />
            <SummaryCard
              label="Stok Habis"
              value={summary.out_of_stock_count}
              hint="Tidak ada sisa yang bisa dijual"
              icon={<PackageX className="h-4 w-4" />}
              iconClassName="bg-danger-50 text-danger-700"
              active={statusFilter === "out_of_stock"}
              onClick={() =>
                setStatusFilter(statusFilter === "out_of_stock" ? "" : "out_of_stock")
              }
            />
            <SummaryCard
              label="Data Usang"
              value={summary.stale_count}
              hint="Perlu diperbarui stoknya"
              icon={<Clock className="h-4 w-4" />}
              iconClassName="bg-warning-50 text-warning-700"
              active={statusFilter === "stale"}
              onClick={() => setStatusFilter(statusFilter === "stale" ? "" : "stale")}
            />
            <SummaryCard
              label="Belum Tercatat"
              value={summary.unrecorded_count}
              hint="Belum ada catatan stok"
              icon={<AlertTriangle className="h-4 w-4" />}
              iconClassName="bg-default-100 text-default-600"
              active={statusFilter === "unrecorded"}
              onClick={() =>
                setStatusFilter(statusFilter === "unrecorded" ? "" : "unrecorded")
              }
            />
          </div>
        )}

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative w-full max-w-sm">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-default-400" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Cari nama produk, SKU, atau merek…"
              className="focus-ring w-full rounded-md border border-divider bg-content1 py-2 pl-10 pr-3 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
              aria-label="Cari produk"
            />
          </div>
          <div className="flex items-center gap-2">
            <label htmlFor="inventory-status-filter" className="sr-only">
              Filter status stok
            </label>
            <select
              id="inventory-status-filter"
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(e.target.value as "" | InventoryStockStatus)
              }
              className="focus-ring w-full rounded-md border border-divider bg-content1 px-3 py-2 text-sm text-foreground focus:border-primary transition-colors sm:w-48"
            >
              {STATUS_OPTIONS.map((option) => (
                <option key={option.value || "all"} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {!canManage && (
          <p className="rounded-md border border-divider bg-content1 px-3 py-2 text-xs text-default-500">
            Anda dapat melihat data stok. Perubahan stok hanya dapat dilakukan oleh Owner
            atau Manager.
          </p>
        )}

        {loading && items.length === 0 ? (
          <LoadingState message="Memuat data stok barang…" />
        ) : error ? (
          <ErrorState message={error} onRetry={() => void loadInventory()} />
        ) : items.length === 0 ? (
          <EmptyState
            title={filterActive ? "Tidak ada stok yang cocok" : "Belum ada produk"}
            description={
              filterActive
                ? "Coba ubah kata kunci pencarian atau filter status stok."
                : "Tambahkan produk ke katalog terlebih dahulu untuk mulai mencatat stok."
            }
            action={
              filterActive ? (
                <button
                  type="button"
                  className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                  onClick={() => {
                    setSearch("");
                    setStatusFilter("");
                  }}
                >
                  Reset Filter
                </button>
              ) : (
                <Link
                  href="/products"
                  className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors"
                >
                  Kelola Produk
                </Link>
              )
            }
          />
        ) : (
          <div className="overflow-x-auto rounded-md border border-divider bg-content1">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Produk</th>
                  <th className="text-right">Tersedia</th>
                  <th className="text-right">Dipesan</th>
                  <th className="text-right">Bisa Dijual</th>
                  <th>Status</th>
                  <th>Terakhir Diperbarui</th>
                  <th className="text-right">Aksi</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.product_id} className="group">
                    <td className="min-w-[200px]">
                      <div>
                        <span className="text-sm font-semibold text-foreground">
                          {item.product_name}
                        </span>
                        <span className="block font-mono text-[11px] text-default-500">
                          {item.sku} · Gudang {item.warehouse_id}
                        </span>
                        {item.product_status !== "active" && (
                          <span className="mt-1 inline-flex">
                            <StatusBadge status={item.product_status} />
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="text-right text-sm tabular-nums text-foreground">
                      {formatStock(item.available_quantity, item.unit)}
                    </td>
                    <td className="text-right text-sm tabular-nums text-default-600">
                      {formatStock(item.reserved_quantity, item.unit)}
                    </td>
                    <td className="text-right text-sm font-semibold tabular-nums text-foreground">
                      {formatStock(item.sellable_quantity, item.unit)}
                    </td>
                    <td>
                      <div className="flex flex-col items-start gap-1">
                        <StatusBadge status={item.stock_status} />
                        {!item.has_inventory_record && (
                          <span className="text-[10px] text-default-400">
                            Perlu stok opname
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="whitespace-nowrap text-xs text-default-600">
                      {item.recorded_at ? (
                        <span title={item.recorded_at}>
                          {formatDateTime(item.recorded_at)}
                        </span>
                      ) : (
                        <span className="text-default-400">Belum ada data</span>
                      )}
                    </td>
                    <td className="text-right">
                      {canManage ? (
                        <button
                          type="button"
                          className="focus-ring inline-flex items-center gap-1.5 rounded-sm border border-divider bg-content1 px-2 py-1 text-[11px] font-medium text-default-600 hover:bg-default-50 hover:text-primary transition-colors"
                          onClick={() => openStockModal(item, "set")}
                          aria-label={`Atur stok ${item.product_name}`}
                        >
                          <SlidersHorizontal className="h-3 w-3" />
                          Atur Stok
                        </button>
                      ) : (
                        <span className="text-[11px] text-default-400">Hanya baca</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {modalOpen && editingItem && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="stock-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center"
        >
          <div
            className="fixed inset-0 bg-black/40 backdrop-blur-sm"
            onClick={closeStockModal}
          />
          <div className="relative mx-4 w-full max-w-lg max-h-[90vh] overflow-y-auto">
            <div className="rounded-md border border-divider bg-content1 p-6 shadow-lg">
              <div className="mb-4 flex items-start justify-between gap-3">
                <div>
                  <h3
                    id="stock-modal-title"
                    className="text-base font-semibold text-foreground"
                  >
                    Atur Stok Barang
                  </h3>
                  <p className="mt-0.5 text-[11px] text-default-500">
                    {editingItem.product_name} ·{" "}
                    <span className="font-mono">{editingItem.sku}</span>
                  </p>
                </div>
                <button
                  type="button"
                  className="focus-ring rounded-md border border-divider bg-content1 p-2 text-default-400 hover:bg-default-50 hover:text-default-600 transition-colors"
                  onClick={closeStockModal}
                  aria-label="Tutup modal"
                  disabled={submitting}
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <div className="mb-4 grid grid-cols-3 gap-2 rounded-md border border-divider bg-default-50 p-3 text-center">
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-default-500">
                    Tersedia
                  </p>
                  <p className="mt-1 text-sm font-semibold tabular-nums text-foreground">
                    {formatStock(editingItem.available_quantity, activeUnit)}
                  </p>
                </div>
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-default-500">
                    Dipesan
                  </p>
                  <p className="mt-1 text-sm font-semibold tabular-nums text-default-600">
                    {formatStock(editingItem.reserved_quantity, activeUnit)}
                  </p>
                </div>
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-default-500">
                    Bisa Dijual
                  </p>
                  <p className="mt-1 text-sm font-semibold tabular-nums text-foreground">
                    {formatStock(editingItem.sellable_quantity, activeUnit)}
                  </p>
                </div>
              </div>

              <div
                className="mb-4 grid grid-cols-2 gap-2"
                role="group"
                aria-label="Jenis pembaruan stok"
              >
                <button
                  type="button"
                  aria-pressed={modalMode === "set"}
                  className={`focus-ring flex items-center gap-2 rounded-md border px-3 py-2 text-left text-xs font-semibold transition-colors ${
                    modalMode === "set"
                      ? "border-primary bg-primary-50 text-primary"
                      : "border-divider bg-content1 text-default-600 hover:bg-default-50"
                  }`}
                  onClick={() => switchModalMode("set")}
                  disabled={submitting}
                >
                  <PackageCheck className="h-4 w-4 shrink-0" />
                  Set Jumlah
                </button>
                <button
                  type="button"
                  aria-pressed={modalMode === "adjust"}
                  className={`focus-ring flex items-center gap-2 rounded-md border px-3 py-2 text-left text-xs font-semibold transition-colors ${
                    modalMode === "adjust"
                      ? "border-primary bg-primary-50 text-primary"
                      : "border-divider bg-content1 text-default-600 hover:bg-default-50"
                  }`}
                  onClick={() => switchModalMode("adjust")}
                  disabled={submitting}
                >
                  <PackagePlus className="h-4 w-4 shrink-0" />
                  Sesuaikan (+/−)
                </button>
              </div>

              <p className="mb-3 text-xs text-default-500">
                {modalMode === "set"
                  ? "Catat jumlah fisik stok saat ini (stok opname). Nilai baru akan menggantikan jumlah tersedia."
                  : "Tambah atau kurangi stok berjalan. Gunakan angka negatif untuk barang keluar, contoh -5."}
              </p>

              <form id="stock-form" onSubmit={handleSubmit} className="space-y-3">
                <div className="space-y-1">
                  <label htmlFor="stock-quantity" className="field-label">
                    {modalMode === "set"
                      ? "Jumlah tersedia"
                      : "Perubahan stok (+/−)"}
                  </label>
                  <input
                    id="stock-quantity"
                    type="number"
                    step="any"
                    min={modalMode === "set" ? 0 : undefined}
                    value={quantityInput}
                    onChange={(e) => setQuantityInput(e.target.value)}
                    placeholder={modalMode === "set" ? "Contoh: 24" : "Contoh: 10 atau -5"}
                    className="focus-ring w-full rounded-md border border-divider bg-content1 px-3 py-2 text-sm tabular-nums text-foreground placeholder-default-400 focus:border-primary transition-colors"
                    required
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="stock-unit" className="field-label">
                    Satuan
                  </label>
                  <input
                    id="stock-unit"
                    type="text"
                    value={unitInput}
                    onChange={(e) => setUnitInput(e.target.value)}
                    placeholder={editingItem.selling_unit}
                    className="focus-ring w-full rounded-md border border-divider bg-content1 px-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                  <p className="field-hint">
                    Gunakan satuan yang sama atau satuan lain yang konversinya sudah diatur
                    pada produk.
                  </p>
                </div>
                {formError && (
                  <div
                    className="rounded-sm border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700"
                    role="alert"
                  >
                    {formError}
                  </div>
                )}
              </form>

              <div className="mt-4 flex justify-end gap-2">
                <button
                  type="button"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                  onClick={closeStockModal}
                  disabled={submitting}
                >
                  Batal
                </button>
                <button
                  type="submit"
                  form="stock-form"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                  disabled={submitting || !quantityInput.trim()}
                >
                  {submitting
                    ? "Menyimpan…"
                    : modalMode === "set"
                      ? "Simpan Stok"
                      : "Terapkan Penyesuaian"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
