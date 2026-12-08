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
import { AlertTriangle, RefreshCw, Search, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDateTime } from "@/lib/format";
import { hasPermission } from "@/lib/rbac";
import type { CustomerImportResult, CustomerRecord, OrderTask } from "@/types/api";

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
      title="Customers"
      subtitle="B2B distributor accounts, normalized WhatsApp numbers, and conflict flags"
      actions={
        <div className="flex items-center gap-2">
          {canManage && (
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
              Import CSV
            </Button>
          )}
          <Button
            size="sm"
            variant="bordered"
            startContent={<RefreshCw className="h-3.5 w-3.5" />}
            onPress={loadCustomers}
            isLoading={loading}
          >
            Refresh
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        <Input
          value={search}
          onValueChange={setSearch}
          placeholder="Search customer name, code, or WhatsApp number…"
          variant="bordered"
          size="sm"
          className="max-w-sm"
          startContent={<Search className="h-4 w-4 text-slate-400" />}
          isClearable
          onClear={() => setSearch("")}
        />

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
                    <Button size="sm" variant="light" color="primary" onPress={() => openDetail(cust)}>
                      Inspect
                    </Button>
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
    </AppShell>
  );
}
