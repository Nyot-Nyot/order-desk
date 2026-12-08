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
  Table,
  TableBody,
  TableCell,
  TableColumn,
  TableHeader,
  TableRow,
  Tabs,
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
  { key: "all", label: "All Orders", state: "" },
  { key: "quotation_ready", label: "Quotation Ready", state: "quotation_ready" },
  { key: "waiting_for_customer", label: "Awaiting Customer", state: "waiting_for_customer" },
  { key: "waiting_for_approval", label: "Awaiting Approval", state: "waiting_for_approval" },
  { key: "human_required", label: "Attention Required", state: "human_required" },
  { key: "completed", label: "Completed", state: "completed" },
  { key: "cancelled", label: "Cancelled", state: "cancelled" },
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

  const handleCreateDraft = async (e: React.FormEvent) => {
    e.preventDefault();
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
      setCreateError(err instanceof ApiClientError ? err.message : "Failed to create order draft");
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
      setError(err instanceof ApiClientError ? err.message : "Failed to load orders");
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
      title="Live Orders"
      subtitle={`${total} order tasks tracked across workflow states`}
      actions={
        <div className="flex items-center gap-3">
          <Switch
            size="sm"
            isSelected={liveRefresh}
            onValueChange={setLiveRefresh}
            color="primary"
          >
            <span className="text-xs font-medium text-default-600">Live 5s</span>
          </Switch>
          {canCreateDraft && (
            <Button
              size="sm"
              color="primary"
              variant="flat"
              startContent={<Plus className="h-3.5 w-3.5" />}
              onPress={() => setCreateOpen(true)}
            >
              Create Draft
            </Button>
          )}
          <Button
            size="sm"
            variant="bordered"
            startContent={<RefreshCw className="h-3.5 w-3.5" />}
            onPress={loadOrders}
            isLoading={loading}
          >
            Refresh
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <Tabs
            aria-label="Order workflow status filter"
            selectedKey={selectedTab}
            onSelectionChange={(k) => setSelectedTab(String(k))}
            variant="underlined"
            color="primary"
            classNames={{ tabList: "flex-wrap" }}
          >
            {FILTER_TABS.map((tab) => (
              <Tab key={tab.key} title={tab.label} />
            ))}
          </Tabs>

          <Input
            value={search}
            onValueChange={setSearch}
            placeholder="Search order ID or customer…"
            variant="bordered"
            size="sm"
            className="w-full lg:w-72"
            startContent={<Search className="h-4 w-4 text-slate-400" />}
            isClearable
            onClear={() => setSearch("")}
          />
        </div>

        {loading && orders.length === 0 ? (
          <LoadingState message="Loading live orders…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadOrders} />
        ) : orders.length === 0 ? (
          <EmptyState
            title="No orders match this filter"
            description="Adjust the workflow status filter or search query to inspect other order tasks."
          />
        ) : (
          <Table
            aria-label="Live orders table"
            isStriped
            classNames={{
              wrapper: "border border-divider shadow-sm bg-content1 rounded-2xl",
              th: "bg-default-100/80 text-default-600 font-semibold text-xs",
            }}
          >
            <TableHeader>
              <TableColumn>ORDER ID</TableColumn>
              <TableColumn>CUSTOMER</TableColumn>
              <TableColumn>ITEMS</TableColumn>
              <TableColumn>TOTAL</TableColumn>
              <TableColumn>CREATED AT</TableColumn>
              <TableColumn>STATUS</TableColumn>
              <TableColumn align="end">ACTION</TableColumn>
            </TableHeader>
            <TableBody>
              {orders.map((order) => (
                <TableRow key={order.id} className="hover:bg-slate-50/70">
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <Link
                        href={`/orders/${order.id}`}
                        className="font-mono text-xs font-semibold text-[#0F4C81] hover:underline"
                      >
                        {order.task_number}
                      </Link>
                      {order.requires_attention && (
                        <Chip
                          size="sm"
                          color="danger"
                          variant="dot"
                          className="border-none text-[11px]"
                        >
                          Attention
                        </Chip>
                      )}
                    </div>
                  </TableCell>
                  <TableCell>
                    <div>
                      <p className="text-sm font-medium text-slate-900">
                        {order.customer_name ?? "Unidentified Customer"}
                      </p>
                      {order.customer_code && (
                        <p className="font-mono text-[11px] text-slate-500">
                          {order.customer_code}
                        </p>
                      )}
                    </div>
                  </TableCell>
                  <TableCell className="text-sm text-slate-700">
                    {order.draft?.items.length ?? 0} items
                  </TableCell>
                  <TableCell className="font-mono text-sm font-medium text-slate-900">
                    {formatCurrency(order.draft?.total_amount, order.draft?.currency)}
                  </TableCell>
                  <TableCell className="text-xs text-slate-500">
                    {formatDateTime(order.created_at)}
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <StatusBadge status={order.workflow_state} />
                      {order.attention_reason && (
                        <span
                          title={order.attention_reason}
                          className="inline-flex items-center text-amber-600"
                        >
                          <AlertTriangle className="h-3.5 w-3.5" />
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
                      endContent={<ExternalLink className="h-3.5 w-3.5" />}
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
        <div className="mb-3 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
          {createError}
        </div>
      )}

      <Modal isOpen={createOpen} onClose={() => setCreateOpen(false)} size="lg">
        <ModalContent>
          <ModalHeader className="flex items-center justify-between">
            <div>
              <p className="text-base font-semibold text-slate-900">Create Order Draft</p>
              <p className="text-xs text-slate-500">
                Manually create and deterministically validate a new order draft.
              </p>
            </div>
          </ModalHeader>
          <ModalBody className="space-y-4 p-5">
            <form onSubmit={handleCreateDraft} className="space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <div className="col-span-3 sm:col-span-2">
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                    Customer (code, name, or WhatsApp)
                  </label>
                  <Input
                    value={customerIdentifier}
                    onValueChange={setCustomerIdentifier}
                    placeholder="e.g. CUST-001 or +6281234567890"
                    size="sm"
                    variant="bordered"
                  />
                </div>
                <div className="col-span-3 sm:col-span-1">
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                    WhatsApp Number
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
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                    Delivery Address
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

              <div className="border-t border-slate-100 pt-3">
                <div className="flex items-center justify-between mb-2">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Draft Items ({draftItems.length})
                  </p>
                  <Button
                    type="button"
                    size="sm"
                    variant="light"
                    color="primary"
                    onPress={handleAddItem}
                    startContent={<Plus className="h-3 w-3" />}
                  >
                    Add Item
                  </Button>
                </div>
                <div className="space-y-2">
                  {draftItems.map((item, idx) => (
                    <div key={idx} className="rounded-lg border border-slate-200 p-2.5 space-y-2">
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
                          placeholder="Product name or SKU…"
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
                          placeholder="SKU (optional)"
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
                            )
                          }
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
                            <AlertTriangle className="h-3.5 w-3.5" />
                          </Button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <ModalFooter className="pt-4">
                <Button variant="light" onPress={() => setCreateOpen(false)}>
                  Cancel
                </Button>
                <Button
                  type="submit"
                  color="primary"
                  isLoading={creating}
                  isDisabled={creating}
                >
                  Create &amp; Validate Draft
                </Button>
              </ModalFooter>
            </form>
          </ModalBody>
        </ModalContent>
      </Modal>
    </AppShell>
  );
}

export default function OrdersPage() {
  return (
    <Suspense fallback={<LoadingState message="Loading orders…" />}>
      <OrdersListContent />
    </Suspense>
  );
}
