"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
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

function SectionHead({ title, desc }: { title: string; desc?: string }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-divider px-4 py-3">
      <div>
        <h2 className="text-sm font-semibold text-foreground">{title}</h2>
        {desc && <p className="text-[11px] text-default-500">{desc}</p>}
      </div>
    </div>
  );
}

function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`rounded-md border border-divider bg-content1 overflow-hidden ${className}`}>
      {children}
    </div>
  );
}

function ActionButton({
  children,
  className,
  onClick,
  disabled,
  variant = "primary",
  icon,
}: {
  children: React.ReactNode;
  className?: string;
  onClick: () => void;
  disabled?: boolean;
  variant?: "primary" | "success" | "danger" | "warning" | "flat";
  icon?: React.ReactNode;
}) {
  const base =
    "focus-ring inline-flex items-center gap-2 rounded-md border px-3 py-2 text-xs font-medium transition-colors disabled:opacity-50 disabled:pointer-events-none";
  const variants: Record<string, string> = {
    primary: "border-primary bg-primary text-primary-foreground hover:bg-primary-800",
    success: "border-success bg-success-50 text-success-700 hover:bg-success-100",
    danger: "border-danger bg-danger-50 text-danger-700 hover:bg-danger-100",
    warning: "border-warning bg-warning-50 text-warning-700 hover:bg-warning-100",
    flat: "border-divider bg-content1 text-default-600 hover:bg-default-50",
  };
  return (
    <button type="button" className={`${base} ${variants[variant]} ${className ?? ""}`} onClick={onClick} disabled={disabled}>
      {icon && <span className="shrink-0">{icon}</span>}
      {children}
    </button>
  );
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
  const [actionBanner, setActionBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [confirmAction, setConfirmAction] = useState<null | "cancel" | "create_sales_order">(null);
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
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat detail pesanan");
    } finally {
      setLoading(false);
    }
  }, [token, orderId]);

  useEffect(() => {
    void loadOrderDetail();
  }, [loadOrderDetail]);

  const runAction = async (name: string, fn: () => Promise<string>) => {
    setBusyAction(name);
    setActionBanner(null);
    try {
      const msg = await fn();
      setActionBanner({ type: "success", text: msg });
      await loadOrderDetail();
    } catch (err) {
      setActionBanner({ type: "error", text: err instanceof ApiClientError ? err.message : "Tindakan gagal" });
    } finally {
      setBusyAction(null);
      setConfirmAction(null);
    }
  };

  const openEditModal = () => {
    if (!order?.draft) return;
    setDraftAddress(order.draft.delivery_address ?? "");
    setDraftItems(order.draft.items.map((item) => ({
      product_query: item.product_name || item.requested_name,
      sku: item.product_sku ?? "",
      quantity: String(Number(item.requested_quantity)),
      unit: item.requested_unit,
    })));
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
      return "Draft pesanan diperbarui dan divalidasi kembali.";
    });
  };

  const latestQuotation = quotations[0] ?? null;
  const isTerminal =
    order?.workflow_state === "completed" ||
    order?.workflow_state === "cancelled" ||
    order?.workflow_state === "expired";

  return (
    <AppShell
      title={order ? `Pesanan ${order.task_number}` : "Detail Pesanan"}
      subtitle={order
        ? `${order.customer_name ?? "Pelanggan baru (belum terdaftar)"} · Dibuat ${formatDateTime(order.created_at)}`
        : "Periksa validasi draft, penawaran, dan Timeline audit"}
    >
      {order ? (
        <div>
          <div className="flex items-center gap-2">
            <Link href="/orders" className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors">
              <ArrowLeft className="h-4 w-4" />
              Kembali ke Pesanan
            </Link>
            <button type="button" className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors" onClick={loadOrderDetail} disabled={loading}>
              <RefreshCw className="h-4 w-4" />
              Muat Ulang
            </button>
          </div>

          {loading && !order ? (
            <LoadingState message="Memuat detail pesanan…" />
          ) : error ? (
            <ErrorState message={error} onRetry={loadOrderDetail} />
          ) : order ? (
            <div className="space-y-6">
              {actionBanner && (
                <div className="rounded-md border border-divider bg-content1 px-3 py-2 text-xs text-default-600">{actionBanner.text}</div>
              )}
              {order.requires_attention && (
                <Card>
                  <div className="flex items-start gap-3 p-4">
                    <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-default-500" />
                    <div className="space-y-1 min-w-0">
                      <p className="text-sm font-semibold text-foreground">Membutuhkan Tinjauan Admin</p>
                      <p className="text-xs text-default-600">{order.attention_reason || "Workflow ini memerlukan tinjauan atau klarifikasi dari admin sebelum melanjutkan."}</p>
                    </div>
                  </div>
                </Card>
              )}
              {salesOrder && (
                <Card>
                  <SectionHead title="Pesanan Penjualan" />
                  <div className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-3 p-4">
                    <div>
                      <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">Nomor Pesanan Penjualan</p>
                      <p className="font-mono text-sm text-foreground">{salesOrder.order_number}</p>
                    </div>
                    <div>
                      <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">Alamat Pengiriman</p>
                      <p className="text-sm text-default-600">{salesOrder.delivery_address || "Belum ditentukan"}</p>
                    </div>
                    <div>
                      <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">Total Keseluruhan</p>
                      <p className="font-mono text-base font-semibold text-foreground tabular-nums">{formatCurrency(salesOrder.total_amount, salesOrder.currency)}</p>
                    </div>
                  </div>
                </Card>
              )}
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
                <Card className="lg:col-span-2">
                  <SectionHead title="Informasi Pesanan" desc="Profil pelanggan, status pemrosesan, dan tujuan pengiriman" />
                  <div className="grid grid-cols-1 gap-4 p-4 sm:grid-cols-2">
                    <div>
                      <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">Pelanggan</p>
                      <p className="text-sm font-semibold text-foreground">{order.customer_name ?? "Pelanggan baru (belum terdaftar)"}</p>
                    </div>
                    <div>
                      <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">Referensi Pesanan</p>
                      <p className="font-mono text-sm text-default-600">{order.task_number}</p>
                    </div>
                    <div>
                      <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">Alamat Pengiriman</p>
                      <p className="text-sm text-default-600">{order.draft?.delivery_address || "Belum ditentukan"}</p>
                    </div>
                    <div>
                      <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">Percakapan WhatsApp</p>
                      {order.conversation_id ? (
                        <Link href={`/conversations?id=${order.conversation_id}`} className="inline-flex items-center gap-1.5 text-xs font-medium text-default-600 hover:underline">
                          <MessageSquare className="h-4 w-4" /> Buka Chat Pelanggan
                        </Link>
                      ) : (
                        <p className="text-xs text-default-400">Dibuat langsung dari dashboard</p>
                      )}
                    </div>
                  </div>
                </Card>
                <Card className="lg:col-span-1">
                  <SectionHead title="Tindakan Workflow" />
                  <div className="space-y-3 p-4">
                    {!canEditDraft && (
                      <p className="text-xs text-default-500">Peran Anda memiliki akses hanya-baca untuk tindakan pesanan.</p>
                    )}
                    {canEditDraft && !isTerminal && order.draft && (
                      <ActionButton variant="flat" icon={<Edit3 className="h-4 w-4" />} onClick={openEditModal}>
                        Edit Item Draft / Alamat
                      </ActionButton>
                    )}
                    {canEditDraft && !isTerminal && order.draft?.validation_status === "valid" && (
                      <ActionButton variant="primary" icon={<FileText className="h-4 w-4" />} onClick={() => runAction("gen_qt", async () => {
                        const qt = await api.generateQuotation(token!, order.id);
                        return `Penawaran ${qt.quotation_number} (v${qt.version}) dibuat.`;
                      })} disabled={busyAction === "gen_qt"}>
                        Buat Versi Penawaran
                      </ActionButton>
                    )}
                    {canEditDraft && !isTerminal && latestQuotation && latestQuotation.status === "draft" && (
                      <ActionButton variant="primary" icon={<Send className="h-4 w-4" />} onClick={() => runAction("send_qt", async () => {
                        const qt = await api.sendQuotation(token!, latestQuotation.id);
                        return `Penawaran ${qt.quotation_number} dikirimkan untuk pengiriman WhatsApp.`;
                      })} disabled={busyAction === "send_qt"}>
                        Kirim Penawaran ke Pelanggan
                      </ActionButton>
                    )}
                    {canEditDraft && !isTerminal && latestQuotation && latestQuotation.status === "confirmed" && !salesOrder && (
                      <ActionButton variant="success" icon={<CheckCircle2 className="h-4 w-4" />} onClick={() => setConfirmAction("create_sales_order")}>
                        Buat Pesanan Penjualan
                      </ActionButton>
                    )}
                    {canEditDraft && !isTerminal && (
                      <ActionButton variant="danger" onClick={() => setConfirmAction("cancel")}>
                        Batalkan Tugas Pesanan
                      </ActionButton>
                    )}
                    {order.workflow_state === "waiting_for_approval" && (
                      <Link href="/approvals" className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors">
                        Tinjau Persetujuan Tertanda <span className="text-[10px]">&rarr;</span>
                      </Link>
                    )}
                  </div>
                </Card>
              </div>
              <Card>
                <div className="flex items-center justify-between gap-2 border-b border-divider px-4 py-3">
                  <div>
                    <h2 className="text-sm font-semibold text-foreground">Rincian Barang Pesanan</h2>
                    <p className="text-[11px] text-default-500">Daftar produk yang dipesan beserta harga dan status ketersediaan</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button type="button" className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors" onClick={() => setShowTechnical((prev) => !prev)}>
                      {showTechnical ? "Sembunyikan Detail Teknis" : "Detail Teknis"}
                    </button>
                    {order.draft && <StatusBadge status={order.draft.validation_status} />}
                  </div>
                </div>
                <div className="p-4 space-y-4">
                  {!order.draft || order.draft.items.length === 0 ? (
                    <p className="text-xs text-default-500">Belum ada barang yang tercatat.</p>
                  ) : (
                    <>
                      <table className="data-table w-full">
                        <thead>
                          <tr>
                            <th className="w-8">#</th>
                            <th>Nama Produk</th>
                            <th className="w-20 text-right">Jumlah</th>
                            <th className="w-24 text-right">Harga Satuan</th>
                            <th className="w-24 text-right">Subtotal</th>
                            <th className="w-20">Status</th>
                          </tr>
                        </thead>
                        <tbody>
                          {order.draft.items.map((item) => (
                            <tr key={item.id} className="group">
                              <td className="font-mono text-xs text-default-500">{item.line_number}</td>
                              <td className="min-w-0">
                                <div>
                                  <p className="text-sm font-medium text-foreground">{item.product_name || item.requested_name}</p>
                                  {showTechnical && (
                                    <p className="text-xs text-default-500">Permintaan chat: &quot;{item.requested_name}&quot;{item.product_sku && <span className="ml-2 font-mono text-default-600">SKU: {item.product_sku}</span>}</p>
                                  )}
                                </div>
                              </td>
                              <td className="text-sm text-default-600 text-right tabular-nums">{formatQuantity(item.requested_quantity)} {item.requested_unit}{showTechnical && item.normalized_quantity && item.normalized_unit && <p className="block font-mono text-[11px] text-default-500 mt-0.5">&rarr; {formatQuantity(item.normalized_quantity)} {item.normalized_unit}</p>}</td>
                              <td className="font-mono text-sm text-default-600 text-right tabular-nums">{formatCurrency(item.unit_price, order.draft?.currency)}</td>
                              <td className="font-mono text-sm font-semibold text-foreground text-right tabular-nums">{formatCurrency(item.subtotal_amount, order.draft?.currency)}</td>
                              <td><div className="space-y-1"><StatusBadge status={item.validation_status} />{showTechnical && item.validation_reasons.map((reason, rIdx) => (<p key={rIdx} className="text-[11px] text-default-600">{reason}</p>))}</div></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                      <div className="mt-4 border-t border-divider pt-3">
                        <div className="flex justify-end">
                          <div className="w-full max-w-xs space-y-1.5 text-sm">
                            <div className="flex justify-between text-default-600"><span>Subtotal</span><span className="font-mono text-sm text-foreground tabular-nums">{formatCurrency(order.draft.subtotal_amount, order.draft.currency)}</span></div>
                            <div className="flex justify-between text-default-600"><span>Diskon</span><span className="font-mono text-sm text-foreground tabular-nums">-{formatCurrency(order.draft.discount_amount, order.draft.currency)}</span></div>
                            <div className="flex justify-between text-default-600"><span>Pajak</span><span className="font-mono text-sm text-foreground tabular-nums">{formatCurrency(order.draft.tax_amount, order.draft.currency)}</span></div>
                            <div className="border-t border-divider pt-2 flex justify-between font-semibold text-foreground tabular-nums"><span>Grand Total</span><span className="font-mono text-base">{formatCurrency(order.draft.total_amount, order.draft.currency)}</span></div>
                          </div>
                        </div>
                      </div>
                    </>
                  )}
                </div>
              </Card>
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <Card>
                  <SectionHead title="Versi Penawaran" desc={`Salinan versi yang tidak dapat diubah dan keputusan konfirmasi pelanggan (${quotations.length})`} />
                  <div className="space-y-3 p-4">
                    {quotations.length === 0 ? (
                      <p className="text-xs text-default-500">Belum ada penawaran yang dibuat. Validasi semua item draft untuk membuat penawaran.</p>
                    ) : (
                      quotations.map((qt) => (
                        <div key={qt.id} className="rounded-sm border border-divider p-3 space-y-2">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-2"><span className="font-mono text-xs font-semibold text-foreground">{qt.quotation_number}</span><span className="inline-flex items-center justify-center rounded-xs border border-divider bg-content1 px-1.5 py-0.5 text-[10px] font-semibold text-default-600">v{qt.version}</span><StatusBadge status={qt.status} /></div>
                            <span className="font-mono text-sm font-semibold text-foreground tabular-nums">{formatCurrency(qt.total_amount, qt.currency)}</span>
                          </div>
                          <div className="text-xs text-default-500 flex flex-wrap gap-x-4 gap-y-1"><span>Dibuat: {formatDateTime(qt.created_at)}</span>{qt.sent_at && <span>Dikirim: {formatDateTime(qt.sent_at)}</span>}{qt.valid_until && <span>Berlaku hingga: {formatDateTime(qt.valid_until)}</span>}</div>
                          {qt.confirmations.length > 0 && (
                            <div className="space-y-1 border-t border-divider pt-2 mt-2">{qt.confirmations.map((conf) => (
                              <div key={conf.id} className="flex items-center justify-between text-xs"><div className="flex items-center gap-2"><StatusBadge status={conf.decision} />{conf.raw_response && <span className="text-default-600 truncate max-w-xs">&quot;{conf.raw_response}&quot;</span>}</div><span className="font-mono text-[11px] text-default-400">{formatDateTime(conf.confirmed_at)}</span></div>
                            ))}</div>
                          )}
                          {canEditDraft && !isTerminal && (qt.status === "sent" || qt.status === "draft") && (
                            <div className="flex flex-wrap gap-2 pt-1">
                              <ActionButton variant="success" onClick={() => runAction(`confirm-${qt.id}`, async () => {
                                await api.confirmQuotation(token!, qt.id, { decision: "confirmed", idempotency_key: `ui-confirm:${qt.id}:${Date.now()}`, raw_response: "Operator mencatat konfirmasi eksplisit" });
                                return `Mencatat konfirmasi untuk ${qt.quotation_number}.`;
                              }) } disabled={busyAction === `confirm-${qt.id}`}>Catat Konfirmasi Pelanggan</ActionButton>
                              <ActionButton variant="danger" onClick={() => runAction(`reject-${qt.id}`, async () => {
                                await api.confirmQuotation(token!, qt.id, { decision: "rejected", idempotency_key: `ui-reject:${qt.id}:${Date.now()}`, raw_response: "Pelanggan menolak penawaran" });
                                return `Mencatat penolakan untuk ${qt.quotation_number}.`;
                              }) } disabled={busyAction === `reject-${qt.id}`}>Catat Tolak</ActionButton>
                            </div>
                          )}
                        </div>
                      )))}
                    </div>
                  </Card>
                  <Card>
                    <SectionHead title="Timeline Alur Kerja &amp; Audit" desc="Transisi status dan eksekusi alat secara berurutan" />
                    <div className="p-4"><TimelineList entries={timeline} /></div>
                  </Card>
                </div>
              </div>
            ) : null}
          </div>
        ) : null}

      <ConfirmDialog isOpen={confirmAction === "cancel"} onClose={() => setConfirmAction(null)} onConfirm={() => runAction("cancel", async () => { await api.cancelOrder(token!, order!.id); return "Tugas pesanan dibatalkan."; })} title="Batalkan Tugas Pesanan" description="Membatalkan tugas pesanan ini menandai workflow sebagai dibatalkan dan mencegah pembuatan pesanan penjualan dari draftnya." confirmLabel="Batalkan Pesanan" confirmColor="danger" isLoading={busyAction === "cancel"} />
      <ConfirmDialog isOpen={confirmAction === "create_sales_order"} onClose={() => setConfirmAction(null)} onConfirm={() => runAction("create_so", async () => { const res = await api.createSalesOrder(token!, order!.id); return `Pesanan penjualan ${res.sales_order.order_number} dibuat.`; })} title="Buat Pesanan Penjualan Akhir" description="Ini memaksa semua prasyarat validasi, konfirmasi, dan persetujuan secara idempoten dan membuat catatan pesanan penjualan permanen." confirmLabel="Buat Pesanan Penjualan" confirmColor="success" isLoading={busyAction === "create_so"} />

      <div id="edit-draft-modal" role="dialog" aria-modal="true" aria-labelledby="edit-draft-title" className={`fixed inset-0 z-50 flex items-center justify-center ${editModalOpen ? "block" : "hidden"}`}>
        <div className="fixed inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setEditModalOpen(false)} />
        <div className="relative mx-4 w-full max-w-lg">
          <div className="rounded-md border border-divider bg-content1 p-6 shadow-lg">
            <div className="flex items-center justify-between mb-4">
              <div><h3 id="edit-draft-title" className="text-base font-semibold text-foreground">Edit Draft Pesanan</h3></div>
              <button type="button" className="focus-ring rounded-md border border-divider bg-content1 p-2 text-default-400 hover:bg-default-50 hover:text-default-600 transition-colors" onClick={() => setEditModalOpen(false)} aria-label="Tutup modal"><span className="sr-only">Tutup</span><span className="block h-6 w-6" dangerouslySetInnerHTML={{ __html: "&times;" }} /></button>
            </div>
            <div className="space-y-4">
              <div className="space-y-2">
                <label className="field-label">Alamat Pengiriman</label>
                <input type="text" value={draftAddress} onChange={(e) => setDraftAddress(e.target.value)} className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors" />
              </div>
              <div className="space-y-2">
                <div className="flex items-center justify-between"><p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">Item Draft</p><button type="button" className="focus-ring inline-flex items-center gap-1 rounded-sm border border-primary bg-primary px-2 py-1 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors" onClick={() => setDraftItems((prev) => [...prev, { product_query: "", sku: "", quantity: "1", unit: "pcs" }])}><Plus className="h-3 w-3" /> Tambah Item</button></div>
                <div className="space-y-2">{draftItems.map((it, idx) => (
                  <div key={idx} className="rounded-sm border border-divider p-3 space-y-2">
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-4 items-end">
                      <input type="text" value={it.product_query} onChange={(e) => setDraftItems((prev) => prev.map((row, i) => (i === idx ? { ...row, product_query: e.target.value } : row)))} placeholder="Nama Produk" className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors" />
                      <input type="text" value={it.sku} onChange={(e) => setDraftItems((prev) => prev.map((row, i) => (i === idx ? { ...row, sku: e.target.value } : row)))} placeholder="SKU (opsional)" className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors" />
                      <input type="number" value={it.quantity} onChange={(e) => setDraftItems((prev) => prev.map((row, i) => (i === idx ? { ...row, quantity: e.target.value } : row)))} placeholder="Qty" className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors" />
                      <input type="text" value={it.unit} onChange={(e) => setDraftItems((prev) => prev.map((row, i) => (i === idx ? { ...row, unit: e.target.value } : row)))} placeholder="Unit" className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors" />
                      {draftItems.length > 1 && (
                        <button type="button" className="focus-ring rounded-sm border border-divider bg-content1 p-1.5 text-default-400 hover:bg-default-50 hover:text-danger-600 transition-colors" disabled={draftItems.length <= 1} onClick={() => setDraftItems((prev) => prev.filter((_, i) => i !== idx))} aria-label="Hapus item"><Trash2 className="h-3 w-3" /></button>
                      )}
                    </div>
                  </div>
                ))}</div>
              </div>
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <button type="button" className="focus-ring inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors" onClick={() => setEditModalOpen(false)}>Batal</button>
              <button type="button" className="focus-ring inline-flex items-center justify-center rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none" onClick={saveDraftEdits} disabled={busyAction === "save_draft"}>{busyAction === "save_draft" ? "Memproses…" : "Simpan &amp; Validasi Ulang"}</button>
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
