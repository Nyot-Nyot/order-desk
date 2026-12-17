"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Pencil, Plus, RefreshCw, Search, Trash2, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatCurrency, formatDateTime } from "@/lib/format";
import { hasPermission } from "@/lib/rbac";
import type {
  CustomerImportResult,
  CustomerRecord,
  OrderTask,
} from "@/types/api";

export default function CustomersPage() {
  const { token, user } = useAuth();
  const canManage = hasPermission(user?.role, "manage_customers");

  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [customers, setCustomers] = useState<CustomerRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selected, setSelected] = useState<CustomerRecord | null>(null);
  const [customerOrders, setCustomerOrders] = useState<OrderTask[]>([]);

  const [importOpen, setImportOpen] = useState(false);
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<CustomerImportResult | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  const [customerModalOpen, setCustomerModalOpen] = useState(false);
  const [customerMode, setCustomerMode] = useState<"create" | "edit">("create");
  const [editingCustomer, setEditingCustomer] = useState<CustomerRecord | null>(null);
  const [savingCustomer, setSavingCustomer] = useState(false);
  const [customerError, setCustomerError] = useState<string | null>(null);
  const [ccCode, setCcCode] = useState("");
  const [ccName, setCcName] = useState("");
  const [ccWhatsapp, setCcWhatsapp] = useState("");
  const [ccStatus, setCcStatus] = useState("active");
  const [ccAddress, setCcAddress] = useState("");

  const [deleteTarget, setDeleteTarget] = useState<CustomerRecord | null>(null);
  const [forceTarget, setForceTarget] = useState<CustomerRecord | null>(null);
  const [forceReason, setForceReason] = useState<string | null>(null);
  const [deletingCustomer, setDeletingCustomer] = useState(false);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const openCreateCustomer = () => {
    setCustomerMode("create");
    setEditingCustomer(null);
    setCustomerError(null);
    setCcCode("");
    setCcName("");
    setCcWhatsapp("");
    setCcStatus("active");
    setCcAddress("");
    setCustomerModalOpen(true);
  };

  const openEditCustomer = (cust: CustomerRecord) => {
    setCustomerMode("edit");
    setEditingCustomer(cust);
    setCustomerError(null);
    setCcCode(cust.customer_code);
    setCcName(cust.name);
    setCcWhatsapp(cust.whatsapp_number);
    setCcStatus(cust.status);
    setCcAddress(cust.default_delivery_address ?? "");
    setCustomerModalOpen(true);
  };

  const handleSaveCustomerSubmit = async () => {
    if (!token) return;
    setSavingCustomer(true);
    setCustomerError(null);
    try {
      if (customerMode === "create") {
        await api.createCustomer(token, {
          customer_code: ccCode.trim(),
          name: ccName.trim(),
          whatsapp_number: ccWhatsapp.trim(),
          status: ccStatus,
          default_delivery_address: ccAddress.trim() || undefined,
        });
      } else if (editingCustomer) {
        await api.updateCustomer(token, editingCustomer.id, {
          name: ccName.trim() || undefined,
          whatsapp_number: ccWhatsapp.trim() || undefined,
          status: ccStatus,
          default_delivery_address: ccAddress.trim() || undefined,
        });
      }
      setCustomerModalOpen(false);
      await loadCustomers();
    } catch (err) {
      setCustomerError(err instanceof ApiClientError ? err.message : "Gagal menyimpan pelanggan");
    } finally {
      setSavingCustomer(false);
    }
  };

  const handleSaveCustomer = (e: React.FormEvent) => {
    e.preventDefault();
    void handleSaveCustomerSubmit();
  };

  const handleDeleteCustomer = async (force = false) => {
    const target = force ? forceTarget : deleteTarget;
    if (!token || !target) return;
    setDeletingCustomer(true);
    setActionError(null);
    setActionMessage(null);
    try {
      const res = await api.deleteCustomer(token, target.id, force);
      setActionMessage(
        force
          ? `Pelanggan ${res.customer_code} beserta riwayatnya berhasil dihapus permanen (mode demo).`
          : `Pelanggan ${res.customer_code} berhasil dihapus permanen.`,
      );
      if (selected?.id === target.id) {
        setSelected(null);
        setCustomerOrders([]);
      }
      setDeleteTarget(null);
      setForceTarget(null);
      setForceReason(null);
      await loadCustomers();
    } catch (err) {
      if (!force && err instanceof ApiClientError && err.code === "CUSTOMER_HAS_HISTORY") {
        setForceTarget(target);
        setForceReason(err.message);
      } else {
        setActionError(
          err instanceof ApiClientError
            ? err.message
            : "Gagal menghapus pelanggan. Coba lagi sebentar.",
        );
      }
      setDeleteTarget(null);
    } finally {
      setDeletingCustomer(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search.trim()), 250);
    return () => clearTimeout(t);
  }, [search]);

  const loadCustomers = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.listCustomers(token, {
        search: debouncedSearch || undefined,
        limit: 200,
      });
      setCustomers(res.items);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat daftar pelanggan");
    } finally {
      setLoading(false);
    }
  }, [token, debouncedSearch]);

  useEffect(() => {
    void loadCustomers();
  }, [loadCustomers]);

  const openDetail = async (cust: CustomerRecord) => {
    setSelected(cust);
    if (!token) return;
    try {
      const ordersRes = await api.listOrders(token, { search: cust.customer_code, limit: 20 });
      setCustomerOrders(ordersRes.items);
    } catch {
      setCustomerOrders([]);
    }
  };

  const handleImport = async () => {
    if (!token || !csvFile) return;
    setImporting(true);
    setImportError(null);
    try {
      const res = await api.importCustomersCsv(token, csvFile);
      setImportResult(res);
      await loadCustomers();
    } catch (err) {
      setImportError(err instanceof ApiClientError ? err.message : "Impor CSV gagal");
    } finally {
      setImporting(false);
    }
  };

  return (
    <AppShell
      title="Daftar Pelanggan"
      subtitle="Akun pelanggan toko & distributor yang terhubung ke WhatsApp"
      actions={
        <div className="flex items-center gap-2">
          {canManage && (
            <>
              <button
                type="button"
                className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors"
                
                onClick={openCreateCustomer}
              >
                <Plus className="h-3.5 w-3.5" />
                Tambah Pelanggan
              </button>
              <button
                type="button"
                className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors"
                
                onClick={() => {
                  setImportResult(null);
                  setImportError(null);
                  setCsvFile(null);
                  setImportOpen(true);
                }}
              >
                <Upload className="h-3.5 w-3.5" />
                Impor CSV
              </button>
            </>
          )}
          <button
            type="button"
            className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
            
            onClick={loadCustomers}
            disabled={loading}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Muat Ulang
          </button>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="relative w-full max-w-sm">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-default-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Cari nama toko, kode, atau nomor WhatsApp…"
            className="focus-ring w-full rounded-md border border-divider bg-content1 pl-10 pr-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
            aria-label="Cari pelanggan"
          />
        </div>

        {actionMessage && (
          <div className="callout callout-success">
            <div className="callout-icon">
              <CheckCircle2 className="h-3.5 w-3.5 text-success-700" />
            </div>
            <div className="callout-content">
              <p className="callout-title">{actionMessage}</p>
            </div>
          </div>
        )}
        {actionError && (
          <div className="rounded-sm border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
            {actionError}
          </div>
        )}

        {loading && customers.length === 0 ? (
          <LoadingState message="Memuat daftar pelanggan…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadCustomers} />
        ) : customers.length === 0 ? (
          <EmptyState
            title="Belum ada pelanggan"
            description="Pelanggan baru akan muncul di sini setelah mengirim pesan WhatsApp pertama kali."
          />
        ) : (
          <div className="rounded-md border border-divider bg-content1 overflow-hidden">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Nama / Kode</th>
                  <th className="w-32">WhatsApp</th>
                  <th className="w-20">Status</th>
                  <th className="w-24">Gabung</th>
                  <th className="w-24 text-right">Pesanan</th>
                  <th className="w-32 text-right">Aksi</th>
                </tr>
              </thead>
              <tbody>
                {customers.map((cust) => (
                  <tr key={cust.id} className="group">
                    <td className="min-w-0">
                      <div>
                        <Link
                          href={`/customers/${cust.id}`}
                          onClick={(e) => {
                            e.preventDefault();
                            void openDetail(cust);
                          }}
                          className="text-sm font-semibold text-foreground hover:underline"
                        >
                          {cust.name}
                        </Link>
                        <span className="font-mono text-[11px] text-default-500 block">
                          {cust.customer_code}
                        </span>
                      </div>
                    </td>
                    <td className="font-mono text-xs text-default-500 whitespace-nowrap">
                      {cust.whatsapp_number}
                    </td>
                    <td>
                      <StatusBadge status={cust.status} />
                    </td>
                    <td className="text-xs text-default-500">
                      {formatDateTime(cust.created_at)}
                    </td>
                    <td className="text-right tabular-nums">
                      <span className="font-semibold text-foreground">
                        {customerOrders.length}
                      </span>
                    </td>
                    <td className="text-right">
                      {canManage && (
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            type="button"
                            className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-[11px] font-medium text-default-600 hover:bg-default-50 hover:text-primary transition-colors"
                            onClick={() => openEditCustomer(cust)}
                            aria-label="Edit pelanggan"
                          >
                            <Pencil className="h-3 w-3" />
                            Edit
                          </button>
                          <button
                            type="button"
                            className="focus-ring rounded-sm border border-divider bg-content1 p-1.5 text-default-400 hover:bg-default-50 hover:text-danger-600 transition-colors"
                            onClick={() => setDeleteTarget(cust)}
                            aria-label="Hapus pelanggan"
                          >
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {selected && (
          <div className="rounded-md border border-divider bg-content1 p-4">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold text-foreground">
                Detail Pelanggan: {selected.name}
              </h2>
              <button
                type="button"
                className="focus-ring rounded-sm border border-divider bg-content1 p-1.5 text-default-400 hover:bg-default-50 transition-colors"
                onClick={() => setSelected(null)}
                aria-label="Tutup detail"
              >
                <span className="sr-only">Tutup</span>
                <span className="block h-6 w-6" dangerouslySetInnerHTML={{ __html: '&times;' }} />
              </button>
            </div>
            <div className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
              <div>
                <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                  Nama
                </p>
                <p className="text-sm text-foreground">{selected.name}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                  Kode Pelanggan
                </p>
                <p className="font-mono text-sm text-foreground">{selected.customer_code}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                  WhatsApp
                </p>
                <p className="font-mono text-sm text-foreground">{selected.whatsapp_number}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                  Status
                </p>
                <StatusBadge status={selected.status} />
              </div>
              {selected.default_delivery_address && (
                <div className="col-span-2">
                  <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                    Alamat Pengiriman
                  </p>
                  <p className="text-sm text-default-600 break-words">
                    {selected.default_delivery_address}
                  </p>
                </div>
              )}
            </div>

            {customerOrders.length > 0 && (
              <div className="mt-4 border-t border-divider pt-4">
                <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                  Pesanan ({customerOrders.length})
                </p>
                <table className="data-table mt-2">
                  <thead>
                    <tr>
                      <th className="text-left">Referensi</th>
                      <th className="text-right">Total</th>
                      <th className="text-left">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {customerOrders.map((order) => (
                      <tr key={order.id}>
                        <td className="font-mono text-xs text-default-500">
                          {order.task_number}
                        </td>
                        <td className="text-right font-mono text-xs text-foreground tabular-nums">
                          {formatCurrency(order.draft?.total_amount, order.draft?.currency)}
                        </td>
                        <td>
                          <StatusBadge status={order.workflow_state} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {customerError && (
          <div className="rounded-md border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
            {customerError}
          </div>
        )}

        {/* Create/Edit Customer Modal */}
        <div
          id="customer-modal"
          role="dialog"
          aria-modal="true"
          aria-labelledby="customer-modal-title"
          className={`fixed inset-0 z-50 flex items-center justify-center ${customerModalOpen ? "block" : "hidden"}`}
        >
          <div className="fixed inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setCustomerModalOpen(false)} />
          <div className="relative mx-4 w-full max-w-md">
            <div className="rounded-md border border-divider bg-content1 p-6 shadow-lg">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 id="customer-modal-title" className="text-base font-semibold text-foreground">
                    {customerMode === "create" ? "Tambah Pelanggan" : "Edit Pelanggan"}
                  </h3>
                  <p className="text-[11px] text-default-500">
                    {customerMode === "create"
                      ? "Daftarkan pelanggan baru ke sistem OrderDesk."
                      : "Perbarui data pelanggan yang ada."}
                  </p>
                </div>
                <button
                  type="button"
                  className="focus-ring rounded-md border border-divider bg-content1 p-2 text-default-400 hover:bg-default-50 hover:text-default-600 transition-colors"
                  
                  onClick={() => setCustomerModalOpen(false)}
                  aria-label="Tutup modal"
                >
                  <span className="sr-only">Tutup</span>
                  <span className="block h-6 w-6" dangerouslySetInnerHTML={{ __html: '&times;' }} />
                </button>
              </div>
              <form onSubmit={handleSaveCustomer} className="space-y-4">
                <div className="space-y-2">
                  <label className="field-label">Kode Pelanggan</label>
                  <input
                    type="text"
                    value={ccCode}
                    onChange={(e) => setCcCode(e.target.value)}
                    placeholder="Contoh: CUST-001"
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                </div>
                <div className="space-y-2">
                  <label className="field-label">Nama Toko / Pelanggan</label>
                  <input
                    type="text"
                    value={ccName}
                    onChange={(e) => setCcName(e.target.value)}
                    placeholder="Contoh: Toko Makmur"
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                </div>
                <div className="space-y-2">
                  <label className="field-label">Nomor WhatsApp</label>
                  <input
                    type="tel"
                    value={ccWhatsapp}
                    onChange={(e) => setCcWhatsapp(e.target.value)}
                    placeholder="+62 81234567890"
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                </div>
                <div className="space-y-2">
                  <label className="field-label">Status</label>
                  <select
                    value={ccStatus}
                    onChange={(e) => setCcStatus(e.target.value as "active" | "inactive")}
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground focus:border-primary transition-colors"
                  >
                    <option value="active">Aktif</option>
                    <option value="inactive">Nonaktif</option>
                  </select>
                </div>
                <div className="space-y-2">
                  <label className="field-label">Alamat Pengiriman (opsional)</label>
                  <input
                    type="text"
                    value={ccAddress}
                    onChange={(e) => setCcAddress(e.target.value)}
                    placeholder="Jl. Raya No. 1, Jakarta"
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                </div>
                {customerError && (
                  <div className="rounded-md border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
                    {customerError}
                  </div>
                )}
              </form>
              <div className="mt-4 flex justify-end gap-2">
                <button
                  type="button"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                  
                  onClick={() => setCustomerModalOpen(false)}
                >
                  Batal
                </button>
                <button
                  type="submit"
                  form="customer-form"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                  disabled={savingCustomer}
                >
                  {savingCustomer ? "Memproses…" : "Simpan Pelanggan"}
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Import CSV Modal */}
        <div
          id="import-modal"
          role="dialog"
          aria-modal="true"
          aria-labelledby="import-modal-title"
          className={`fixed inset-0 z-50 flex items-center justify-center ${importOpen ? "block" : "hidden"}`}
        >
          <div className="fixed inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setImportOpen(false)} />
          <div className="relative mx-4 w-full max-w-md">
            <div className="rounded-md border border-divider bg-content1 p-6 shadow-lg">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 id="import-modal-title" className="text-base font-semibold text-foreground">
                    Impor Pelanggan dari CSV
                  </h3>
                  <p className="text-[11px] text-default-500">
                    Unggah file CSV dengan kolom: kode, nama, whatsapp, status, alamat.
                  </p>
                </div>
                <button
                  type="button"
                  className="focus-ring rounded-md border border-divider bg-content1 p-2 text-default-400 hover:bg-default-50 hover:text-default-600 transition-colors"
                  
                  onClick={() => setImportOpen(false)}
                  aria-label="Tutup modal"
                >
                  <span className="sr-only">Tutup</span>
                  <span className="block h-6 w-6" dangerouslySetInnerHTML={{ __html: '&times;' }} />
                </button>
              </div>
              <div className="space-y-4">
                <div className="relative">
                  <label className="field-label">File CSV</label>
                  <input
                    type="file"
                    accept=".csv"
                    onChange={(e) => {
                      if (e.target.files?.[0]) setCsvFile(e.target.files[0]);
                    }}
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground focus:border-primary transition-colors"
                  />
                </div>
                {importError && (
                  <div className="rounded-md border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
                    {importError}
                  </div>
                )}
                {importResult && (
                  <div className="callout callout-success">
                    <div className="callout-icon">
                      <CheckCircle2 className="h-3.5 w-3.5 text-success-700" />
                    </div>
                    <div className="callout-content">
                      <p className="callout-title">
                        Impor selesai: {importResult.created} berhasil, {importResult.rejected} ditolak.
                      </p>
                    </div>
                  </div>
                )}
              </div>
              <div className="mt-4 flex justify-end gap-2">
                <button
                  type="button"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                  
                  onClick={() => setImportOpen(false)}
                >
                  Batal
                </button>
                <button
                  type="button"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                  
                  onClick={handleImport}
                  disabled={importing || !csvFile}
                >
                  {importing ? "Memproses…" : "Impor CSV"}
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Delete Confirm Dialog */}
        <ConfirmDialog
          isOpen={!!deleteTarget || !!forceTarget}
          onClose={() => {
            setDeleteTarget(null);
            setForceTarget(null);
            setForceReason(null);
          }}
          onConfirm={() => void handleDeleteCustomer(!!forceTarget)}
          title={forceTarget ? "Hapus Paksa Pelanggan (Demo)" : "Hapus Pelanggan"}
          description={
            forceTarget
              ? `Mode demo: ini akan menghapus ${forceTarget.name} beserta seluruh riwayat pesanan, penawaran, dan percakapannya. Tindakan tidak dapat dibatalkan.`
              : `Menghapus ${deleteTarget?.name} akan menghapus akun pelanggan ini dari sistem.`
          }
          confirmLabel="Hapus"
          confirmColor="danger"
          isLoading={deletingCustomer}
        />

        {/* Force Delete Reason Dialog */}
        {forceTarget && forceReason && (
          <ConfirmDialog
            isOpen={!!deleteTarget || !!forceTarget}
            onClose={() => {
              setForceTarget(null);
              setForceReason(null);
            }}
            onConfirm={() => void handleDeleteCustomer(true)}
            title="Konfirmasi Hapus Paksa"
            description={
              `${forceTarget.name} memiliki riwayat transaksi. ${forceReason} Pilih "Hapus" untuk melanjutkan menghapus pelanggan dan seluruh riwayatnya (hanya mode demo).`
            }
            confirmLabel="Hapus Paksa"
            confirmColor="danger"
            isLoading={deletingCustomer}
          />
        )}
      </div>
    </AppShell>
  );
}
