"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  Button,
  Chip,
  Input,
  Modal,
  ModalBody,
  ModalContent,
  ModalFooter,
  ModalHeader,
  Switch,
  Tab,
  Tabs,
  Table,
  TableBody,
  TableCell,
  TableColumn,
  TableHeader,
  TableRow,
} from "@heroui/react";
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
        <div className="flex items-center gap-3">
          <Switch
            size="sm"
            isSelected={liveRefresh}
            onValueChange={setLiveRefresh}
            color="primary"
          >
            <span className="text-xs font-medium text-default-500">Otomatis 5 detik</span>
          </Switch>
          {canCreateDraft && (
            <Button
              size="sm"
              color="primary"
              variant="flat"
              startContent={<Plus className="h-4 w-4" />}
              onPress={() => setCreateOpen(true)}
            >
              Buat Pesanan
            </Button>
          )}
          <Button
            size="sm"
            variant="bordered"
            startContent={<RefreshCw className="h-4 w-4" />}
            onPress={loadOrders}
            isLoading={loading}
          >
            Muat Ulang
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <Tabs
            aria-label="Filter status alur kerja pesanan"
            selectedKey={selectedTab}
            onSelectionChange={(k) => setSelectedTab(String(k))}
            variant="underlined"
            classNames={{ tabList: "flex-wrap" }}
          >
            {FILTER_TABS.map((tab) => (
              <Tab key={tab.key} title={tab.label} />
            ))}
          </Tabs>

          <Input
            value={search}
            onValueChange={setSearch}
            placeholder="Cari nama toko atau referensi pesanan…"
            variant="bordered"
            size="sm"
            className="w-full lg:w-72"
            startContent={<Search className="h-4 w-4 text-default-400" />}
            isClearable
            onClear={() => setSearch("")}
          />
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
          <Table
            aria-label="Tabel pesanan masuk"
            isStriped
            classNames={{
              wrapper: "border border-divider bg-content1 rounded-md",
              th: "bg-default-50 text-default-500 text-xs font-semibold",
            }}
          >
            <TableHeader>
              <TableColumn>Pelanggan</TableColumn>
              <TableColumn>Referensi</TableColumn>
              <TableColumn>Item</TableColumn>
              <TableColumn>Total</TableColumn>
              <TableColumn>Waktu</TableColumn>
              <TableColumn>Status</TableColumn>
              <TableColumn align="end">Aksi</TableColumn>
            </TableHeader>
            <TableBody>
              {orders.map((order) => (
                <TableRow key={order.id}>
                  <TableCell>
                    <div>
                      <Link
                        href={`/orders/${order.id}`}
                        className="text-sm font-semibold text-foreground hover:underline"
                      >
                        {order.customer_name ?? "Pelanggan baru (belum terdaftar)"}
                      </Link>
                      {order.requires_attention && (
                        <Chip
                          size="sm"
                          color="danger"
                          variant="dot"
                          className="ml-2 border-none text-[11px]"
                        >
                          Perlu tindakan
                        </Chip>
                      )}
                    </div>
                  </TableCell>
                  <TableCell>
                    <span className="font-mono text-xs text-default-500 whitespace-nowrap">
                      {order.task_number}
                    </span>
                  </TableCell>
                  <TableCell className="text-sm text-default-600">
                    {order.draft?.items.length ?? 0} item
                  </TableCell>
                  <TableCell className="font-mono text-sm font-semibold text-foreground">
                    {formatCurrency(order.draft?.total_amount, order.draft?.currency)}
                  </TableCell>
                  <TableCell className="text-xs text-default-500">
                    {formatDateTime(order.created_at)}
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <StatusBadge status={order.workflow_state} />
                      {order.attention_reason && (
                        <span
                          title={order.attention_reason}
                          className="flex items-center gap-1 rounded-md bg-warning-50 px-2 py-1 text-xs text-warning-900"
                        >
                          <AlertTriangle className="h-3 w-3" />
                          {order.attention_reason.length > 20
                            ? order.attention_reason.slice(0, 20) + "..."
                            : order.attention_reason}
                        </span>
                      )}
                    </div>
                  </TableCell>
                  <TableCell>
                    <Button
                      as={Link}
                      href={`/orders/${order.id}`}
                      size="sm"
                      variant="flat"
                      color="primary"
                      endContent={<ExternalLink className="h-4 w-4" />}
                    >
                      Detail
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </div>

      {createError && (
        <div className="mb-3 rounded-lg border border-divider bg-content1 p-3 text-xs text-default-500">
          {createError}
        </div>
      )}

      <Modal isOpen={createOpen} onClose={() => setCreateOpen(false)} size="lg">
        <ModalContent>
          <ModalHeader className="flex items-center justify-between">
            <div>
              <p className="text-base font-semibold text-foreground">Buat Draft Pesanan</p>
              <p className="text-xs text-default-500">
                Buat dan validasi secara deterministik draft pesanan baru.
              </p>
            </div>
          </ModalHeader>
          <ModalBody className="space-y-4 p-4">
            <form onSubmit={handleCreateDraft} className="space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <div className="col-span-3 sm:col-span-2">
                  <label className="text-xs font-semibold text-default-500 block mb-1.5">
                    Pelanggan (kode, nama, atau WhatsApp)
                  </label>
                  <Input
                    value={customerIdentifier}
                    onValueChange={setCustomerIdentifier}
                    placeholder="Contoh: CUST-001 atau +6281234567890"
                    size="sm"
                    variant="bordered"
                  />
                </div>
                <div className="col-span-3 sm:col-span-1">
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-default-400 block mb-1.5">
                    Nomor WhatsApp
                  </label>
                  <Input
                    value={whatsappNumber}
                    onValueChange={setWhatsappNumber}
                    placeholder="+62 812…"
                    size="sm"
                    variant="bordered"
                  />
                </div>
                <div className="col-span-3">
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-default-400 block mb-1.5">
                    Alamat Pengiriman
                  </label>
                  <Input
                    value={deliveryAddress}
                    onValueChange={setDeliveryAddress}
                    placeholder="Jl. Raya No. 1, Jakarta"
                    size="sm"
                    variant="bordered"
                  />
                </div>
              </div>

              <div className="border-t border-divider pt-3">
                <div className="flex items-center justify-between mb-2">
                  <p className="text-xs font-semibold text-default-500">
                    Item draft ({draftItems.length})
                  </p>
                  <Button
                    type="button"
                    size="sm"
                    variant="light"
                    color="primary"
                    onPress={handleAddItem}
                    startContent={<Plus className="h-3 w-3" />}
                  >
                    Tambah Item
                  </Button>
                </div>
                <div className="space-y-2">
                  {draftItems.map((item, idx) => (
                    <div key={idx} className="rounded-lg border border-divider p-3 space-y-2">
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-5 items-end">
                        <Input
                          value={item.product_query}
                          onValueChange={(v) =>
                            setDraftItems(
                              draftItems.map((it, i) =>
                                i === idx ? { ...it, product_query: v } : it
                              )
                            )
                          }
                          placeholder="Nama produk atau SKU…"
                          size="sm"
                          variant="bordered"
                        />
                        <Input
                          value={item.sku ?? ""}
                          onValueChange={(v) =>
                            setDraftItems(
                              draftItems.map((it, i) =>
                                i === idx ? { ...it, sku: v || null } : it
                              )
                            )
                          }
                          placeholder="SKU (opsional)"
                          size="sm"
                          variant="bordered"
                        />
                        <Input
                          type="number"
                          value={String(item.quantity)}
                          onValueChange={(v) => {
                            const q = parseFloat(v);
                            setDraftItems(
                              draftItems.map((it, i) =>
                                i === idx
                                  ? { ...it, quantity: isNaN(q) || q <= 0 ? 1 : q }
                                  : it
                              )
                            );
                          }}
                          placeholder="Qty"
                          size="sm"
                          variant="bordered"
                          className="w-20"
                        />
                        <Input
                          value={item.unit}
                          onValueChange={(v) =>
                            setDraftItems(
                              draftItems.map((it, i) =>
                                i === idx ? { ...it, unit: v || "pcs" } : it
                              )
                            )}
                          placeholder="Unit"
                          size="sm"
                          variant="bordered"
                          className="w-24"
                        />
                        {draftItems.length > 1 && (
                          <Button
                            type="button"
                            size="sm"
                            variant="flat"
                            color="danger"
                            onPress={() => handleRemoveItem(idx)}
                            isIconOnly
                          >
                            <AlertTriangle className="h-3 w-3" />
                          </Button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </form>
          </ModalBody>
          <ModalFooter className="pt-4">
            <Button variant="light" onPress={() => setCreateOpen(false)}>
              Batal
            </Button>
            <Button
              type="submit"
              color="primary"
              isLoading={creating}
              isDisabled={creating}
              onPress={() => void handleCreateDraft()}
            >
              Buat &amp; Validasi Draft
            </Button>
          </ModalFooter>
        </ModalContent>
      </Modal>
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
