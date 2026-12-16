"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Button,
  Chip,
  Input,
  Modal,
  ModalBody,
  ModalContent,
  ModalFooter,
  ModalHeader,
  Table,
  TableBody,
  TableCell,
  TableColumn,
  TableHeader,
  TableRow,
} from "@heroui/react";
import { AlertTriangle, Plus, RefreshCw, Search, Trash2, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDateTime } from "@/lib/format";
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
      setCustomerError(err instanceof ApiClientError ? err.message : "Failed to save customer");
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
        // Demo cleanup path: offer the explicit force-delete confirmation.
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
      setError(err instanceof ApiClientError ? err.message : "Failed to load customers");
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
      setImportError(err instanceof ApiClientError ? err.message : "CSV import failed");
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
              <Button
                size="sm"
                color="primary"
                variant="flat"
                startContent={<Plus className="h-3.5 w-3.5" />}
                onPress={openCreateCustomer}
              >
                Tambah Pelanggan
              </Button>
              <Button
                size="sm"
                color="primary"
                variant="flat"
                startContent={<Upload className="h-3.5 w-3.5" />}
                onPress={() => {
                  setImportResult(null);
                  setImportError(null);
                  setCsvFile(null);
                  setImportOpen(true);
                }}
              >
                Impor CSV
              </Button>
            </>
          )}
          <Button
            size="sm"
            variant="bordered"
            startContent={<RefreshCw className="h-3.5 w-3.5" />}
            onPress={loadCustomers}
            isLoading={loading}
          >
            Muat Ulang
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        <Input
          value={search}
          onValueChange={setSearch}
          placeholder="Cari nama toko, kode, atau nomor WhatsApp…"
          variant="bordered"
          size="sm"
          className="max-w-sm"
          startContent={<Search className="h-4 w-4 text-slate-400" />}
          isClearable
          onClear={() => setSearch("")}
        />

        {actionMessage && (
          <div className="rounded-xl border border-success-200 bg-success-50 px-3.5 py-2.5 text-xs text-success-800">
            {actionMessage}
          </div>
        )}
        {actionError && (
          <div className="rounded-xl border border-danger-200 bg-danger-50 px-3.5 py-2.5 text-xs text-danger-700">
            {actionError}
          </div>
        )}

        {loading && customers.length === 0 ? (
          <LoadingState message="Loading customers…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadCustomers} />
        ) : customers.length === 0 ? (
          <EmptyState
            title="No customers found"
            description="Import customer master data via CSV or adjust your search query."
          />
        ) : (
          <Table
            aria-label="Customers table"
            isStriped
            classNames={{
              wrapper: "border border-divider shadow-sm bg-content1 rounded-2xl",
              th: "bg-default-100/80 text-default-600 text-xs font-semibold",
            }}
          >
            <TableHeader>
              <TableColumn>CODE</TableColumn>
              <TableColumn>CUSTOMER NAME</TableColumn>
              <TableColumn>WHATSAPP</TableColumn>
              <TableColumn>DELIVERY ADDRESS</TableColumn>
              <TableColumn>STATUS</TableColumn>
              <TableColumn align="end">ACTION</TableColumn>
            </TableHeader>
            <TableBody>
              {customers.map((cust) => (
                <TableRow key={cust.id}>
                  <TableCell className="font-mono text-xs font-semibold text-slate-900">
                    {cust.customer_code}
                  </TableCell>
                  <TableCell className="text-sm font-medium text-slate-900">{cust.name}</TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs text-slate-700">
                        {cust.whatsapp_number}
                      </span>
                      {cust.whatsapp_conflict && (
                        <Chip
                          size="sm"
                          color="warning"
                          variant="flat"
                          startContent={<AlertTriangle className="h-3 w-3" />}
                        >
                          Conflict
                        </Chip>
                      )}
                    </div>
                  </TableCell>
                  <TableCell className="max-w-xs truncate text-xs text-slate-600">
                    {cust.default_delivery_address || "—"}
                  </TableCell>
                  <TableCell>
                    <StatusBadge status={cust.status} />
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-1">
                      <Button size="sm" variant="light" color="primary" onPress={() => openDetail(cust)}>
                        Inspect
                      </Button>
                      {canManage && (
                        <>
                          <Button size="sm" variant="light" color="primary" onPress={() => openEditCustomer(cust)}>
                            Edit
                          </Button>
                          <Button
                            size="sm"
                            variant="light"
                            color="danger"
                            startContent={<Trash2 className="h-3.5 w-3.5" />}
                            onPress={() => {
                              setActionError(null);
                              setActionMessage(null);
                              setDeleteTarget(cust);
                            }}
                          >
                            Hapus
                          </Button>
                        </>
                      )}
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </div>

      {/* Customer Detail Modal */}
      <Modal isOpen={selected !== null} onClose={() => setSelected(null)} size="lg">
        <ModalContent>
          {selected && (
            <>
              <ModalHeader className="flex items-center justify-between">
                <div>
                  <p className="text-base font-semibold text-slate-900">{selected.name}</p>
                  <p className="font-mono text-xs text-slate-500">
                    {selected.customer_code} &middot; {selected.whatsapp_number}
                  </p>
                </div>
                <StatusBadge status={selected.status} />
              </ModalHeader>
              <ModalBody className="space-y-4">
                <div className="text-xs text-slate-600 space-y-1">
                  <p>
                    <strong className="text-slate-800">Default Delivery Address:</strong>{" "}
                    {selected.default_delivery_address || "Not configured"}
                  </p>
                  <p>
                    <strong className="text-slate-800">WhatsApp Conflict Flag:</strong>{" "}
                    {selected.whatsapp_conflict ? "Yes (requires human review)" : "No"}
                  </p>
                </div>

                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Recent Order Tasks ({customerOrders.length})
                  </p>
                  {customerOrders.length === 0 ? (
                    <p className="text-xs text-slate-500">No orders recorded for this customer.</p>
                  ) : (
                    <div className="space-y-2">
                      {customerOrders.map((o) => (
                        <Link
                          key={o.id}
                          href={`/orders/${o.id}`}
                          className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 text-xs hover:bg-slate-50"
                        >
                          <span className="font-mono font-semibold text-[#0F4C81]">
                            {o.task_number}
                          </span>
                          <div className="flex items-center gap-2">
                            <StatusBadge status={o.workflow_state} />
                            <span className="text-slate-400">{formatDateTime(o.created_at)}</span>
                          </div>
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              </ModalBody>
              <ModalFooter>
                <Button variant="light" onPress={() => setSelected(null)}>
                  Close
                </Button>
              </ModalFooter>
            </>
          )}
        </ModalContent>
      </Modal>

      {/* CSV Import Modal */}
      <Modal isOpen={importOpen} onClose={() => setImportOpen(false)} size="md">
        <ModalContent>
          <ModalHeader className="text-base font-semibold text-slate-900">
            Import Customers CSV
          </ModalHeader>
          <ModalBody className="space-y-3">
            <p className="text-xs text-slate-600">
              Required columns: <code>customer_code</code>, <code>name</code>,{" "}
              <code>whatsapp_number</code>, optional <code>status</code> and{" "}
              <code>default_delivery_address</code>.
            </p>
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] ?? null)}
              className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-1.5 file:text-xs file:font-medium"
            />
            {importError && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-700">
                {importError}
              </div>
            )}
            {importResult && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1">
                <p>Created: {importResult.created}</p>
                <p>Rejected: {importResult.rejected}</p>
                <p>WhatsApp conflicts detected: {importResult.conflicts}</p>
              </div>
            )}
          </ModalBody>
          <ModalFooter>
            <Button variant="light" onPress={() => setImportOpen(false)}>
              Close
            </Button>
            <Button
              color="primary"
              isDisabled={!csvFile}
              isLoading={importing}
              onPress={handleImport}
            >
              Upload &amp; Import
            </Button>
          </ModalFooter>
        </ModalContent>
      </Modal>

          {customerError && (
            <div className="mb-3 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              {customerError}
            </div>
          )}

          <Modal isOpen={customerModalOpen} onClose={() => setCustomerModalOpen(false)} size="md">
            <ModalContent>
              <ModalHeader className="flex items-center justify-between">
                <div>
                  <p className="text-base font-semibold text-slate-900">
                    {customerMode === "create" ? "Create Customer" : "Edit Customer"}
                  </p>
                  <p className="text-xs text-slate-500">
                    {customerMode === "create"
                      ? "Add a new B2B customer account manually."
                      : "Update customer account details."}
                  </p>
                </div>
              </ModalHeader>
              <ModalBody className="space-y-4 p-5">
                <form onSubmit={handleSaveCustomer} className="space-y-4">
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="col-span-2 sm:col-span-1">
                      <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                        Customer Code
                      </label>
                      <Input
                        value={ccCode}
                        onValueChange={setCcCode}
                        placeholder="e.g. CUST-001"
                        size="sm"
                        variant="bordered"
                        disabled={customerMode === "edit"}
                      />
                    </div>
                    <div className="col-span-2 sm:col-span-1">
                      <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                        Status
                      </label>
                      <Input
                        value={ccStatus}
                        onValueChange={setCcStatus}
                        placeholder="active"
                        size="sm"
                        variant="bordered"
                      />
                    </div>
                  </div>
                  <div className="space-y-2">
                    <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                      Customer Name
                    </label>
                    <Input
                      value={ccName}
                      onValueChange={setCcName}
                      placeholder="e.g. PT Mitra Abadi"
                      size="sm"
                      variant="bordered"
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                      WhatsApp Number
                    </label>
                    <Input
                      value={ccWhatsapp}
                      onValueChange={setCcWhatsapp}
                      placeholder="+62 81234567890"
                      size="sm"
                      variant="bordered"
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                      Default Delivery Address
                    </label>
                    <Input
                      value={ccAddress}
                      onValueChange={setCcAddress}
                      placeholder="Jl. Raya No. 1, Jakarta"
                      size="sm"
                      variant="bordered"
                    />
                  </div>
                </form>
              </ModalBody>
              <ModalFooter className="pt-4">
                <Button variant="light" onPress={() => setCustomerModalOpen(false)}>
                  Cancel
                </Button>
                <Button
                  type="submit"
                  color="primary"
                  isLoading={savingCustomer}
                  isDisabled={savingCustomer}
                  onPress={handleSaveCustomerSubmit}
                >
                  {customerMode === "create" ? "Create Customer" : "Save Changes"}
                </Button>
              </ModalFooter>
            </ModalContent>
          </Modal>

      <ConfirmDialog
        isOpen={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => void handleDeleteCustomer(false)}
        title="Hapus Pelanggan"
        description={
          deleteTarget
            ? `Hapus permanen pelanggan ${deleteTarget.name} (${deleteTarget.customer_code}, ${deleteTarget.whatsapp_number})? Tindakan ini tidak bisa dibatalkan. Pelanggan yang sudah memiliki riwayat order/penawaran tidak akan bisa dihapus dan harus dinonaktifkan lewat Edit.`
            : ""
        }
        confirmLabel="Ya, Hapus Permanen"
        confirmColor="danger"
        isLoading={deletingCustomer}
      />

      <ConfirmDialog
        isOpen={forceTarget !== null}
        onClose={() => {
          setForceTarget(null);
          setForceReason(null);
        }}
        onConfirm={() => void handleDeleteCustomer(true)}
        title="Hapus Paksa Sekaligus Riwayatnya (Mode Demo)"
        description={
          forceTarget
            ? `${forceReason ?? "Pelanggan ini memiliki riwayat transaksi."} Hapus paksa akan ikut menghapus seluruh order, penawaran, dan chat milik ${forceTarget.name} (${forceTarget.customer_code}) secara permanen. Tindakan ini tidak bisa dibatalkan.`
            : ""
        }
        confirmLabel="Ya, Hapus Paksa"
        confirmColor="danger"
        isLoading={deletingCustomer}
      />
    </AppShell>
  );
}
