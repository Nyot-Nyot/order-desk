"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  Button,
  Card,
  CardBody,
  CardHeader,
  Chip,
  Divider,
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
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Edit3,
  FileText,
  MessageSquare,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { TimelineList } from "@/components/TimelineList";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatCurrency, formatDateTime, formatQuantity } from "@/lib/format";
import { hasPermission } from "@/lib/rbac";
import type { OrderTask, Quotation, SalesOrder, TimelineEntry } from "@/types/api";

interface EditableDraftItem {
  product_query: string;
  sku: string;
  quantity: string;
  unit: string;
}

export default function OrderDetailPage() {
  const params = useParams<{ id: string }>();
  const orderId = params.id;
  const { token, user } = useAuth();

  const [order, setOrder] = useState<OrderTask | null>(null);
  const [timeline, setTimeline] = useState<TimelineEntry[]>([]);
  const [quotations, setQuotations] = useState<Quotation[]>([]);
  const [salesOrder, setSalesOrder] = useState<SalesOrder | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionBanner, setActionBanner] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);

  const [confirmAction, setConfirmAction] = useState<
    null | "cancel" | "create_sales_order"
  >(null);

  const [editModalOpen, setEditModalOpen] = useState(false);
  const [draftAddress, setDraftAddress] = useState("");
  const [draftItems, setDraftItems] = useState<EditableDraftItem[]>([]);
  const [showTechnical, setShowTechnical] = useState(false);

  const canEditDraft = hasPermission(user?.role, "edit_order_draft");

  const loadOrderDetail = useCallback(async () => {
    if (!token || !orderId) return;
    setLoading(true);
    setError(null);
    try {
      const [orderData, timelineData, quotationList] = await Promise.all([
        api.getOrder(token, orderId),
        api.getOrderTimeline(token, orderId),
        api.getOrderQuotations(token, orderId),
      ]);
      setOrder(orderData);
      setTimeline(timelineData);
      setQuotations(quotationList);

      try {
        const so = await api.getOrderSalesOrder(token, orderId);
        setSalesOrder(so);
      } catch (soErr) {
        if (soErr instanceof ApiClientError && soErr.status === 404) {
          setSalesOrder(null);
        } else {
          throw soErr;
        }
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load order detail");
    } finally {
      setLoading(false);
    }
  }, [token, orderId]);

  useEffect(() => {
    void loadOrderDetail();
  }, [loadOrderDetail]);

  const runAction = async (
    name: string,
    fn: () => Promise<string>,
  ) => {
    setBusyAction(name);
    setActionBanner(null);
    try {
      const msg = await fn();
      setActionBanner({ type: "success", text: msg });
      await loadOrderDetail();
    } catch (err) {
      setActionBanner({
        type: "error",
        text: err instanceof ApiClientError ? err.message : "Action failed",
      });
    } finally {
      setBusyAction(null);
      setConfirmAction(null);
    }
  };

  const openEditModal = () => {
    if (!order?.draft) return;
    setDraftAddress(order.draft.delivery_address ?? "");
    setDraftItems(
      order.draft.items.map((item) => ({
        product_query: item.product_name || item.requested_name,
        sku: item.product_sku ?? "",
        quantity: String(Number(item.requested_quantity)),
        unit: item.requested_unit,
      })),
    );
    setEditModalOpen(true);
  };

  const saveDraftEdits = async () => {
    if (!token || !order) return;
    await runAction("save_draft", async () => {
      await api.updateOrderDraft(token, order.id, {
        delivery_address: draftAddress || null,
        items: draftItems.map((it) => ({
          product_query: it.product_query.trim(),
          sku: it.sku.trim() || null,
          quantity: Number(it.quantity),
          unit: it.unit.trim(),
        })),
      });
      setEditModalOpen(false);
      return "Order draft updated and re-validated deterministically.";
    });
  };

  const latestQuotation = quotations[0] ?? null;
  const isTerminal =
    order?.workflow_state === "completed" ||
    order?.workflow_state === "cancelled" ||
    order?.workflow_state === "expired";

  return (
    <AppShell
      title={order ? `Order ${order.task_number}` : "Order Detail"}
      subtitle={
        order
          ? `${order.customer_name ?? "Unidentified Customer"} · Created ${formatDateTime(order.created_at)}`
          : "Inspect draft validation, quotations, and audit timeline"
      }
      actions={
        <div className="flex items-center gap-2">
          <Button
            as={Link}
            href="/orders"
            size="sm"
            variant="light"
            startContent={<ArrowLeft className="h-3.5 w-3.5" />}
          >
            Back to Orders
          </Button>
          <Button
            size="sm"
            variant="bordered"
            startContent={<RefreshCw className="h-3.5 w-3.5" />}
            onPress={loadOrderDetail}
            isLoading={loading}
          >
            Refresh
          </Button>
        </div>
      }
    >
      {loading && !order ? (
        <LoadingState message="Loading order details…" />
      ) : error ? (
        <ErrorState message={error} onRetry={loadOrderDetail} />
      ) : order ? (
        <div className="space-y-6">
          {actionBanner && (
            <div
              className={`rounded-xl border px-4 py-3 text-sm ${
                actionBanner.type === "success"
                  ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                  : "border-red-200 bg-red-50 text-red-900"
              }`}
            >
              {actionBanner.text}
            </div>
          )}

          {order.requires_attention && (
            <Card shadow="sm" className="border border-warning-200 bg-warning-50/70">
              <CardBody className="flex flex-row items-start gap-3 p-4">
                <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
                <div className="space-y-1">
                  <p className="text-sm font-semibold text-amber-950">
                    Membutuhkan Tinjauan Admin
                  </p>
                  <p className="text-xs text-amber-900">
                    {order.attention_reason ||
                      "This workflow requires human review or clarification before proceeding."}
                  </p>
                </div>
              </CardBody>
            </Card>
          )}

          {/* Finalized Sales Order vs Order Draft separation (PRD FR-DASH-03) */}
          {salesOrder && (
            <Card shadow="sm" className="border-2 border-success/60 bg-success-50/40">
              <CardHeader className="flex flex-wrap items-center justify-between gap-3 border-b border-emerald-200/70 px-5 py-4">
                <div className="flex items-center gap-2.5">
                  <ShieldCheck className="h-5 w-5 text-emerald-700" />
                  <div>
                    <h2 className="text-sm font-semibold text-emerald-950">
                      Verified Sales Order: {salesOrder.order_number}
                    </h2>
                    <p className="font-mono text-[11px] text-emerald-800">
                      Idempotency Key: {salesOrder.idempotency_key}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={salesOrder.status} />
                  {salesOrder.status === "uncertain" && canEditDraft && (
                    <Button
                      size="sm"
                      color="warning"
                      isLoading={busyAction === "reconcile"}
                      onPress={() =>
                        runAction("reconcile", async () => {
                          await api.reconcileSalesOrder(token!, order.id);
                          return "Sales order reconciliation completed.";
                        })
                      }
                    >
                      Reconcile Timeout
                    </Button>
                  )}
                </div>
              </CardHeader>
              <CardBody className="space-y-3 p-5">
                <div className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-3">
                  <div>
                    <span className="text-slate-500">Created At</span>
                    <p className="font-medium text-slate-900">
                      {formatDateTime(salesOrder.created_at)}
                    </p>
                  </div>
                  <div>
                    <span className="text-slate-500">Delivery Address</span>
                    <p className="font-medium text-slate-900">
                      {salesOrder.delivery_address || "—"}
                    </p>
                  </div>
                  <div>
                    <span className="text-slate-500">Grand Total</span>
                    <p className="font-mono text-base font-semibold text-emerald-900">
                      {formatCurrency(salesOrder.total_amount, salesOrder.currency)}
                    </p>
                  </div>
                </div>
              </CardBody>
            </Card>
          )}

          {/* Top Metadata + Contextual Actions */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <Card shadow="sm" className="border border-divider bg-content1 lg:col-span-2">
              <CardHeader className="flex flex-wrap items-center justify-between gap-2 border-b border-divider px-5 py-4">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">Informasi Pesanan</h2>
                  <p className="text-xs text-slate-500">
                    Profil pelanggan, status pemrosesan, dan tujuan pengiriman
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={order.workflow_state} size="md" />
                </div>
              </CardHeader>
              <CardBody className="grid grid-cols-1 gap-4 p-5 sm:grid-cols-2">
                <div>
                  <p className="text-xs text-slate-500">Pelanggan</p>
                  <p className="text-sm font-semibold text-slate-900">
                    {order.customer_name ?? "Pelanggan Baru (Belum Terdaftar)"}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Referensi Pesanan</p>
                  <p className="font-mono text-sm text-slate-700">
                    {order.task_number}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Alamat Pengiriman</p>
                  <p className="text-sm text-slate-800">
                    {order.draft?.delivery_address || "Belum ditentukan"}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Percakapan WhatsApp</p>
                  {order.conversation_id ? (
                    <Link
                      href={`/conversations?id=${order.conversation_id}`}
                      className="inline-flex items-center gap-1.5 text-sm font-medium text-[#0F4C81] hover:underline"
                    >
                      <MessageSquare className="h-3.5 w-3.5" />
                      Buka Chat Pelanggan
                    </Link>
                  ) : (
                    <p className="text-sm text-slate-400">Dibuat langsung dari dashboard</p>
                  )}
                </div>
              </CardBody>
            </Card>

            {/* Workflow Actions Card */}
            <Card shadow="sm" className="border border-divider bg-content1">
              <CardHeader className="border-b border-divider px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-900">Workflow Actions</h2>
              </CardHeader>
              <CardBody className="space-y-2.5 p-5">
                {!canEditDraft && (
                  <p className="text-xs text-slate-500">
                    Your role has read-only access to order actions.
                  </p>
                )}

                {canEditDraft && !isTerminal && order.draft && (
                  <Button
                    size="sm"
                    variant="bordered"
                    className="w-full justify-start"
                    startContent={<Edit3 className="h-4 w-4" />}
                    onPress={openEditModal}
                  >
                    Edit Draft Items / Address
                  </Button>
                )}

                {canEditDraft &&
                  !isTerminal &&
                  order.draft?.validation_status === "valid" && (
                    <Button
                      size="sm"
                      color="primary"
                      variant="flat"
                      className="w-full justify-start"
                      startContent={<FileText className="h-4 w-4" />}
                      isLoading={busyAction === "gen_qt"}
                      onPress={() =>
                        runAction("gen_qt", async () => {
                          const qt = await api.generateQuotation(token!, order.id);
                          return `Generated quotation ${qt.quotation_number} (v${qt.version}).`;
                        })
                      }
                    >
                      Generate Quotation Version
                    </Button>
                  )}

                {canEditDraft &&
                  !isTerminal &&
                  latestQuotation &&
                  latestQuotation.status === "draft" && (
                    <Button
                      size="sm"
                      color="primary"
                      className="w-full justify-start"
                      startContent={<Send className="h-4 w-4" />}
                      isLoading={busyAction === "send_qt"}
                      onPress={() =>
                        runAction("send_qt", async () => {
                          const qt = await api.sendQuotation(token!, latestQuotation.id);
                          return `Quotation ${qt.quotation_number} queued for WhatsApp delivery.`;
                        })
                      }
                    >
                      Send Quotation to Customer
                    </Button>
                  )}

                {canEditDraft &&
                  !isTerminal &&
                  latestQuotation &&
                  latestQuotation.status === "confirmed" &&
                  !salesOrder && (
                    <Button
                      size="sm"
                      color="success"
                      className="w-full justify-start"
                      startContent={<CheckCircle2 className="h-4 w-4" />}
                      onPress={() => setConfirmAction("create_sales_order")}
                    >
                      Create Sales Order
                    </Button>
                  )}

                {canEditDraft && !isTerminal && (
                  <Button
                    size="sm"
                    color="danger"
                    variant="light"
                    className="w-full justify-start"
                    onPress={() => setConfirmAction("cancel")}
                  >
                    Cancel Order Task
                  </Button>
                )}

                {order.workflow_state === "waiting_for_approval" && (
                  <Button
                    as={Link}
                    href="/approvals"
                    size="sm"
                    color="warning"
                    variant="flat"
                    className="w-full justify-start"
                  >
                    Review Pending Approval &rarr;
                  </Button>
                )}
              </CardBody>
            </Card>
          </div>

          {/* Order Draft Items & Calculation */}
          <Card shadow="sm" className="border border-divider bg-content1">
            <CardHeader className="flex flex-wrap items-center justify-between gap-2 border-b border-divider px-5 py-4">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">
                  Rincian Barang Pesanan
                </h2>
                <p className="text-xs text-slate-500">
                  Daftar produk yang dipesan beserta harga dan status ketersediaan
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="light"
                  onPress={() => setShowTechnical((prev) => !prev)}
                >
                  {showTechnical ? "Sembunyikan Detail Teknis" : "Detail Teknis"}
                </Button>
                {order.draft && <StatusBadge status={order.draft.validation_status} />}
              </div>
            </CardHeader>
            <CardBody className="space-y-4 p-5">
              {!order.draft || order.draft.items.length === 0 ? (
                <p className="text-xs text-slate-500">Belum ada barang yang tercatat.</p>
              ) : (
                <>
                  <Table
                    aria-label="Daftar item pesanan"
                    removeWrapper
                    classNames={{
                      th: "bg-slate-50 text-slate-600 text-xs font-semibold",
                    }}
                  >
                    <TableHeader>
                      <TableColumn>#</TableColumn>
                      <TableColumn>NAMA PRODUK</TableColumn>
                      <TableColumn>JUMLAH</TableColumn>
                      <TableColumn>HARGA SATUAN</TableColumn>
                      <TableColumn>SUBTOTAL</TableColumn>
                      <TableColumn>STATUS</TableColumn>
                    </TableHeader>
                    <TableBody>
                      {order.draft.items.map((item) => (
                        <TableRow key={item.id}>
                          <TableCell className="font-mono text-xs text-slate-500">
                            {item.line_number}
                          </TableCell>
                          <TableCell>
                            <div>
                              <p className="text-sm font-medium text-slate-900">
                                {item.product_name || item.requested_name}
                              </p>
                              {showTechnical && (
                                <p className="text-xs text-slate-500">
                                  Permintaan chat: &ldquo;{item.requested_name}&rdquo;
                                  {item.product_sku && (
                                    <span className="ml-2 font-mono text-[#0F4C81]">
                                      SKU: {item.product_sku}
                                    </span>
                                  )}
                                </p>
                              )}
                            </div>
                          </TableCell>
                          <TableCell className="text-sm text-slate-800">
                            <span>
                              {formatQuantity(item.requested_quantity)} {item.requested_unit}
                            </span>
                            {showTechnical && item.normalized_quantity && item.normalized_unit && (
                              <span className="block font-mono text-[11px] text-slate-500">
                                &rarr; {formatQuantity(item.normalized_quantity)}{" "}
                                {item.normalized_unit}
                              </span>
                            )}
                          </TableCell>
                          <TableCell className="font-mono text-sm text-slate-800">
                            {formatCurrency(item.unit_price, order.draft?.currency)}
                          </TableCell>
                          <TableCell className="font-mono text-sm font-medium text-slate-900">
                            {formatCurrency(item.subtotal_amount, order.draft?.currency)}
                          </TableCell>
                          <TableCell>
                            <div className="space-y-1">
                              <StatusBadge status={item.validation_status} />
                              {showTechnical &&
                                item.validation_reasons.map((reason, rIdx) => (
                                  <p key={rIdx} className="text-[11px] text-slate-600">
                                    {reason}
                                  </p>
                                ))}
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>

                  <Divider />

                  <div className="flex justify-end">
                    <div className="w-full max-w-xs space-y-1.5 text-sm">
                      <div className="flex justify-between text-slate-600">
                        <span>Subtotal</span>
                        <span className="font-mono">
                          {formatCurrency(order.draft.subtotal_amount, order.draft.currency)}
                        </span>
                      </div>
                      <div className="flex justify-between text-slate-600">
                        <span>Discount</span>
                        <span className="font-mono">
                          -{formatCurrency(order.draft.discount_amount, order.draft.currency)}
                        </span>
                      </div>
                      <div className="flex justify-between text-slate-600">
                        <span>Tax</span>
                        <span className="font-mono">
                          {formatCurrency(order.draft.tax_amount, order.draft.currency)}
                        </span>
                      </div>
                      <Divider />
                      <div className="flex justify-between font-semibold text-slate-900">
                        <span>Grand Total</span>
                        <span className="font-mono text-base">
                          {formatCurrency(order.draft.total_amount, order.draft.currency)}
                        </span>
                      </div>
                    </div>
                  </div>
                </>
              )}
            </CardBody>
          </Card>

          {/* Quotations & Workflow Timeline */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card shadow="sm" className="border border-divider bg-content1">
              <CardHeader className="border-b border-divider px-5 py-4">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">
                    Quotation Versions ({quotations.length})
                  </h2>
                  <p className="text-xs text-slate-500">
                    Immutable version snapshots and customer confirmation decisions
                  </p>
                </div>
              </CardHeader>
              <CardBody className="space-y-3 p-5">
                {quotations.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    No quotations generated yet. Validate all draft items to generate a quotation.
                  </p>
                ) : (
                  quotations.map((qt) => (
                    <div
                      key={qt.id}
                      className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 space-y-2.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs font-semibold text-slate-900">
                            {qt.quotation_number}
                          </span>
                          <Chip size="sm" variant="flat">
                            v{qt.version}
                          </Chip>
                          <StatusBadge status={qt.status} />
                        </div>
                        <span className="font-mono text-sm font-semibold text-slate-900">
                          {formatCurrency(qt.total_amount, qt.currency)}
                        </span>
                      </div>

                      <div className="text-xs text-slate-500 flex flex-wrap gap-x-4 gap-y-1">
                        <span>Created: {formatDateTime(qt.created_at)}</span>
                        {qt.sent_at && <span>Sent: {formatDateTime(qt.sent_at)}</span>}
                        {qt.valid_until && <span>Valid until: {formatDateTime(qt.valid_until)}</span>}
                      </div>

                      {qt.confirmations.length > 0 && (
                        <div className="space-y-1 border-t border-slate-200 pt-2">
                          {qt.confirmations.map((conf) => (
                            <div
                              key={conf.id}
                              className="flex items-center justify-between text-xs"
                            >
                              <div className="flex items-center gap-2">
                                <StatusBadge status={conf.decision} />
                                {conf.raw_response && (
                                  <span className="text-slate-600">
                                    &ldquo;{conf.raw_response}&rdquo;
                                  </span>
                                )}
                              </div>
                              <span className="font-mono text-[11px] text-slate-400">
                                {formatDateTime(conf.confirmed_at)}
                              </span>
                            </div>
                          ))}
                        </div>
                      )}

                      {canEditDraft &&
                        !isTerminal &&
                        (qt.status === "sent" || qt.status === "draft") && (
                          <div className="flex flex-wrap gap-2 pt-1">
                            <Button
                              size="sm"
                              color="success"
                              variant="flat"
                              isLoading={busyAction === `confirm-${qt.id}`}
                              onPress={() =>
                                runAction(`confirm-${qt.id}`, async () => {
                                  await api.confirmQuotation(token!, qt.id, {
                                    decision: "confirmed",
                                    idempotency_key: `ui-confirm:${qt.id}:${Date.now()}`,
                                    raw_response: "Operator recorded explicit confirmation",
                                  });
                                  return `Recorded confirmation for ${qt.quotation_number}.`;
                                })
                              }
                            >
                              Record Customer Confirm
                            </Button>
                            <Button
                              size="sm"
                              color="danger"
                              variant="light"
                              isLoading={busyAction === `reject-${qt.id}`}
                              onPress={() =>
                                runAction(`reject-${qt.id}`, async () => {
                                  await api.confirmQuotation(token!, qt.id, {
                                    decision: "rejected",
                                    idempotency_key: `ui-reject:${qt.id}:${Date.now()}`,
                                    raw_response: "Customer rejected quotation",
                                  });
                                  return `Recorded rejection for ${qt.quotation_number}.`;
                                })
                              }
                            >
                              Record Reject
                            </Button>
                          </div>
                        )}
                    </div>
                  ))
                )}
              </CardBody>
            </Card>

            <Card shadow="sm" className="border border-divider bg-content1">
              <CardHeader className="border-b border-divider px-5 py-4">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">
                    Workflow &amp; Audit Timeline
                  </h2>
                  <p className="text-xs text-slate-500">
                    Chronological state transitions and tool executions
                  </p>
                </div>
              </CardHeader>
              <CardBody className="p-5">
                <TimelineList entries={timeline} />
              </CardBody>
            </Card>
          </div>
        </div>
      ) : null}

      <ConfirmDialog
        isOpen={confirmAction === "cancel"}
        onClose={() => setConfirmAction(null)}
        onConfirm={() =>
          runAction("cancel", async () => {
            await api.cancelOrder(token!, order!.id);
            return "Order task cancelled.";
          })
        }
        title="Cancel Order Task"
        description="Cancelling this order task marks the workflow as cancelled and prevents creating a sales order from its draft."
        confirmLabel="Cancel Order"
        confirmColor="danger"
        isLoading={busyAction === "cancel"}
      />

      <ConfirmDialog
        isOpen={confirmAction === "create_sales_order"}
        onClose={() => setConfirmAction(null)}
        onConfirm={() =>
          runAction("create_so", async () => {
            const res = await api.createSalesOrder(token!, order!.id);
            return `Sales order ${res.sales_order.order_number} created.`;
          })
        }
        title="Create Finalized Sales Order"
        description="This enforces all validation, confirmation, and approval preconditions idempotently and creates a permanent sales order record."
        confirmLabel="Create Sales Order"
        confirmColor="success"
        isLoading={busyAction === "create_so"}
      />

      <Modal isOpen={editModalOpen} onClose={() => setEditModalOpen(false)} size="2xl">
        <ModalContent>
          <ModalHeader className="text-base font-semibold text-slate-900">
            Edit Order Draft
          </ModalHeader>
          <ModalBody className="space-y-4">
            <Input
              label="Delivery Address"
              value={draftAddress}
              onValueChange={setDraftAddress}
              variant="bordered"
              size="sm"
            />
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Draft Line Items
                </p>
                <Button
                  size="sm"
                  variant="flat"
                  startContent={<Plus className="h-3.5 w-3.5" />}
                  onPress={() =>
                    setDraftItems((prev) => [
                      ...prev,
                      { product_query: "", sku: "", quantity: "1", unit: "pcs" },
                    ])
                  }
                >
                  Add Item
                </Button>
              </div>
              {draftItems.map((it, idx) => (
                <div
                  key={idx}
                  className="grid grid-cols-1 gap-2 rounded-lg border border-slate-200 p-3 sm:grid-cols-12"
                >
                  <Input
                    label="Product Name"
                    value={it.product_query}
                    onValueChange={(v) =>
                      setDraftItems((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, product_query: v } : row)),
                      )
                    }
                    size="sm"
                    variant="bordered"
                    className="sm:col-span-4"
                  />
                  <Input
                    label="SKU (optional)"
                    value={it.sku}
                    onValueChange={(v) =>
                      setDraftItems((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, sku: v } : row)),
                      )
                    }
                    size="sm"
                    variant="bordered"
                    className="sm:col-span-3"
                  />
                  <Input
                    label="Qty"
                    type="number"
                    value={it.quantity}
                    onValueChange={(v) =>
                      setDraftItems((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, quantity: v } : row)),
                      )
                    }
                    size="sm"
                    variant="bordered"
                    className="sm:col-span-2"
                  />
                  <Input
                    label="Unit"
                    value={it.unit}
                    onValueChange={(v) =>
                      setDraftItems((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, unit: v } : row)),
                      )
                    }
                    size="sm"
                    variant="bordered"
                    className="sm:col-span-2"
                  />
                  <div className="flex items-center justify-end sm:col-span-1">
                    <Button
                      isIconOnly
                      size="sm"
                      variant="light"
                      color="danger"
                      aria-label="Remove item"
                      isDisabled={draftItems.length <= 1}
                      onPress={() =>
                        setDraftItems((prev) => prev.filter((_, i) => i !== idx))
                      }
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </ModalBody>
          <ModalFooter>
            <Button variant="light" onPress={() => setEditModalOpen(false)}>
              Cancel
            </Button>
            <Button
              color="primary"
              isLoading={busyAction === "save_draft"}
              onPress={saveDraftEdits}
            >
              Save &amp; Re-validate
            </Button>
          </ModalFooter>
        </ModalContent>
      </Modal>
    </AppShell>
  );
}
