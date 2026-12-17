"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  AlertTriangle,
  Bot,
  Hand,
  MessageSquarePlus,
  RefreshCw,
  Send,
  UserPlus,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ChatBubble } from "@/components/ChatBubble";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { DemoBoothModal } from "@/components/DemoBoothModal";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatCurrency, formatQuantity, formatRelativeTime } from "@/lib/format";
import { hasPermission } from "@/lib/rbac";
import type { ConversationDetail, ConversationSummary, OrderTask } from "@/types/api";

function ActionButton({
  children,
  className,
  onPress,
  disabled,
  variant = "primary",
  icon,
}: {
  children: React.ReactNode;
  className?: string;
  onPress: () => void;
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
    <button
      type="button"
      className={`${base} ${variants[variant]} ${className ?? ""}`}
      
      onClick={onPress}
      disabled={disabled}
    >
      {icon && <span className="shrink-0">{icon}</span>}
      {children}
    </button>
  );
}

function ConversationsContent() {
  const searchParams = useSearchParams();
  const initialId = searchParams.get("id");
  const { token, user } = useAuth();
  const canQuickRegister = hasPermission(user?.role, "manage_customers");

  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(initialId);
  const [activeConv, setActiveConv] = useState<ConversationDetail | null>(null);
  const [activeOrder, setActiveOrder] = useState<OrderTask | null>(null);

  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [replyText, setReplyText] = useState("");
  const [sending, setSending] = useState(false);
  const [takeoverOpen, setTakeoverOpen] = useState(false);
  const [takingOver, setTakingOver] = useState(false);
  const [releaseOpen, setReleaseOpen] = useState(false);
  const [releasing, setReleasing] = useState(false);
  const [liveRefresh, setLiveRefresh] = useState(true);
  const [demoModalOpen, setDemoModalOpen] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [registerOpen, setRegisterOpen] = useState(false);
  const [registerName, setRegisterName] = useState("");
  const [registerAddress, setRegisterAddress] = useState("");
  const [registering, setRegistering] = useState(false);

  const loadList = useCallback(async () => {
    if (!token) return;
    setLoadingList(true);
    setError(null);
    try {
      const res = await api.listConversations(token, {
        status: statusFilter === "all" ? undefined : statusFilter,
        limit: 50,
      });
      setConversations(res.items);
      setSelectedId((prev) => {
        if (prev && res.items.some((c) => c.id === prev)) return prev;
        return res.items[0]?.id ?? null;
      });
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat percakapan");
    } finally {
      setLoadingList(false);
    }
  }, [token, statusFilter]);

  const loadDetail = useCallback(async (convId: string) => {
    if (!token) return;
    setLoadingDetail(true);
    try {
      const detail = await api.getConversation(token, convId);
      setActiveConv(detail);

      const linkedTaskId =
        detail.active_order_task_id ||
        [...detail.messages].reverse().find((m) => m.order_task_id)?.order_task_id ||
        null;

      if (linkedTaskId) {
        try {
          const order = await api.getOrder(token, linkedTaskId);
          setActiveOrder(order);
        } catch {
          setActiveOrder(null);
        }
      } else {
        setActiveOrder(null);
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat percakapan");
    } finally {
      setLoadingDetail(false);
    }
  }, [token]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    if (selectedId) {
      void loadDetail(selectedId);
    } else {
      setActiveConv(null);
      setActiveOrder(null);
    }
  }, [selectedId, loadDetail]);

  useEffect(() => {
    if (!liveRefresh || !token) return;
    const interval = setInterval(() => {
      void loadList();
      if (selectedId) {
        void loadDetail(selectedId);
      }
    }, 5000);
    return () => clearInterval(interval);
  }, [liveRefresh, token, selectedId, loadList, loadDetail]);

  const handleTakeover = async () => {
    if (!token || !activeConv) return;
    setTakingOver(true);
    setActionMsg(null);
    try {
      const updated = await api.takeoverConversation(token, activeConv.id);
      setActiveConv(updated);
      setActionMsg("Asisten AI dijeda sementara. Admin akan menanggapi pesan berikutnya.");
      await loadList();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal mengambilalih percakapan");
    } finally {
      setTakingOver(false);
      setTakeoverOpen(false);
    }
  };

  const handleRelease = async () => {
    if (!token || !activeConv) return;
    setReleasing(true);
    setActionMsg(null);
    try {
      const updated = await api.releaseConversation(token, activeConv.id);
      setActiveConv(updated);
      setActionMsg("Asisten AI aktif kembali. Balasan otomatis akan dilanjutkan.");
      await loadList();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal mengembalikan ke AI");
    } finally {
      setReleasing(false);
      setReleaseOpen(false);
    }
  };

  const handleSendReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !activeConv || !replyText.trim()) return;
    setSending(true);
    setActionMsg(null);
    try {
      await api.sendOperatorMessage(token, activeConv.id, {
        text: replyText.trim(),
        order_task_id: activeOrder?.id ?? null,
      });
      setReplyText("");
      await Promise.all([loadDetail(activeConv.id), loadList()]);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal mengirim balasan");
    } finally {
      setSending(false);
    }
  };

  return (
    <AppShell
      title="Percakapan WhatsApp"
      subtitle="Pantau chat pelanggan secara langsung, ambil alih bila perlu, dan lihat ringkasan pesanannya"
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
          {liveRefresh ? (
            <button
              type="button"
              className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors"
              
              onClick={() => setDemoModalOpen(true)}
            >
              <MessageSquarePlus className="h-4 w-4" />
              Simulasi Chat WA
            </button>
          ) : null}
          <button
            type="button"
            className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors disabled:opacity-50 disabled:pointer-events-none"
            
            onClick={() => {
              void loadList();
              if (selectedId) void loadDetail(selectedId);
            }}
            disabled={loadingList || loadingDetail}
          >
            <RefreshCw className="h-4 w-4" />
            Muat Ulang
          </button>
        </div>
      }
    >
      {error && <ErrorState message={error} onRetry={loadList} />}

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Left Panel: Conversation List */}
        <div className="rounded-md border border-divider bg-content1 lg:col-span-3 flex flex-col h-full">
          <div className="flex flex-col items-stretch gap-2 border-b border-divider p-3.5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-foreground">Daftar Chat</h2>
              <span
                className="inline-flex items-center justify-center rounded-xs border border-divider bg-content1 px-1.5 py-0.5 text-[10px] font-semibold text-default-600"
              >
                {conversations.length}
              </span>
            </div>
            <div className="relative mt-1.5">
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as string)}
                className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-1.5 text-xs text-foreground placeholder-default-400 focus:border-primary transition-colors"
                aria-label="Filter status percakapan"
              >
                <option value="all">Semua Percakapan</option>
                <option value="open">Ditangani AI</option>
                <option value="human_takeover">Ditangani Admin</option>
                <option value="closed">Selesai</option>
              </select>
            </div>
          </div>
          <div className="flex-1 overflow-y-auto p-2.5 space-y-1.5">
            {loadingList && conversations.length === 0 ? (
              <LoadingState message="Memuat percakapan…" />
            ) : conversations.length === 0 ? (
              <EmptyState
                title="Tidak ada percakapan"
                description="Pesan WhatsApp masuk akan muncul di sini otomatis."
              />
            ) : (
              <>
                {conversations.map((conv) => {
                  const selected = conv.id === selectedId;
                  return (
                    <button
                      key={conv.id}
                      type="button"
                      onClick={() => setSelectedId(conv.id)}
                      className={`focus-ring w-full rounded-sm border p-3 text-left transition-colors ${
                        selected
                          ? "border-primary bg-primary-50"
                          : "border-transparent text-default-600 hover:bg-default-50 hover:border-divider"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-sm font-semibold text-foreground">
                          {conv.customer_name || conv.external_thread_id}
                        </span>
                        {conv.unread_count > 0 && (
                          <span
                            className="inline-flex items-center justify-center rounded-xs border border-primary bg-primary-50 px-1.5 py-0.5 text-[10px] font-semibold text-primary-700"
                          >
                            {conv.unread_count}
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 truncate font-mono text-[11px] text-default-500">
                        {conv.external_thread_id}
                      </p>
                      {conv.last_message_preview && (
                        <p className="mt-1 line-clamp-2 text-xs text-default-600">
                          {conv.last_message_preview}
                        </p>
                      )}
                      <div className="mt-2 flex items-center justify-between gap-2">
                        <StatusBadge status={conv.status} />
                        <span className="text-[10px] text-default-400">
                          {formatRelativeTime(conv.last_message_at)}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </>
            )}
          </div>
        </div>

        {/* Center Panel: Chat View */}
        <div className="rounded-md border border-divider bg-content1 lg:col-span-5 flex flex-col h-full">
          {!activeConv ? (
            <div className="flex-1 flex items-center justify-center p-6">
              <EmptyState
                title="Pilih percakapan"
                description="Pilih salah satu chat WhatsApp di sebelah kiri untuk membaca isi pesan dan membalas."
              />
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-divider p-3.5">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <h2 className="truncate text-sm font-semibold text-foreground">
                      {activeConv.customer_name || "Pelanggan Baru"}
                    </h2>
                    <StatusBadge status={activeConv.status} />
                  </div>
                  <p className="font-mono text-[11px] text-default-500">
                    WhatsApp · {activeConv.external_thread_id}
                  </p>
                </div>
                {activeConv.status !== "human_takeover" ? (
                  <ActionButton
                    variant="warning"
                    icon={<Hand className="h-3.5 w-3.5" />}
                    onPress={() => setTakeoverOpen(true)}
                  >
                    Ambil Alih Admin
                  </ActionButton>
                ) : (
                  <ActionButton
                    variant="primary"
                    icon={<Bot className="h-3.5 w-3.5" />}
                    onPress={() => setReleaseOpen(true)}
                  >
                    Kembalikan ke AI
                  </ActionButton>
                )}
              </div>

              {actionMsg && (
                <div className="callout callout-warning px-4 py-2 mb-3">
                  <div className="callout-icon">
                    <AlertTriangle className="h-3.5 w-3.5 text-warning-700" />
                  </div>
                  <div className="callout-content">
                    <p className="callout-title">{actionMsg}</p>
                  </div>
                </div>
              )}

              <div className="flex-1 overflow-y-auto flex-col gap-3 p-4 bg-default-50/50">
                {activeConv.messages.length === 0 ? (
                  <EmptyState
                    title="Belum ada pesan"
                    description="Pesan WhatsApp masuk dan balasan akan muncul berurutan di sini."
                  />
                ) : (
                  <div className="flex flex-col gap-3">
                    {activeConv.messages.map((msg) => (
                      <ChatBubble key={msg.id} message={msg} />
                    ))}
                  </div>
                )}
              </div>

              <form onSubmit={handleSendReply} className="space-y-2 p-3 bg-content1 border-t border-divider">
                <div className="relative">
                  <textarea
                    aria-label="Balasan manual admin"
                    placeholder="Tulis balasan WhatsApp langsung ke pelanggan…"
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                    rows={2}
                    className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                </div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] text-default-500">
                    Pesan terkirim sebagai <strong className="text-default-700">Admin Toko</strong>
                  </span>
                  <button
                    type="submit"
                    className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                    disabled={!replyText.trim() || sending}
                  >
                    <Send className="h-3.5 w-3.5" />
                    Kirim Balasan
                  </button>
                </div>
              </form>
            </>
          )}
        </div>

        {/* Right Panel: Order Context */}
        <div className="rounded-md border border-divider bg-content1 lg:col-span-4 flex flex-col h-full">
          <div className="border-b border-divider px-4 py-3.5">
            <h2 className="text-sm font-semibold text-foreground">Ringkasan Pesanan</h2>
            <p className="text-[11px] text-default-500">
              Profil pelanggan, daftar barang, dan status verifikasi
            </p>
          </div>
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {!activeConv ? (
              <p className="text-xs text-default-500 text-center">
                Pilih salah satu percakapan di sebelah kiri.
              </p>
            ) : (
              <>
                <div className="rounded-sm border border-divider bg-default-50 p-3 space-y-1">
                  <p className="text-[11px] font-semibold text-default-400 uppercase tracking-wider">
                    Pelanggan
                  </p>
                  <p className="text-sm font-semibold text-foreground">
                    {activeConv.customer_name ?? "Pelanggan Baru (Belum Terdaftar)"}
                  </p>
                  <p className="font-mono text-xs text-default-500">
                    {activeConv.external_thread_id}
                  </p>
                  {!activeConv.customer_id && canQuickRegister && (
                    <div className="pt-2">
                      <button
                        type="button"
                        className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors"
                        onClick={() => {
                          setRegisterName("");
                          setRegisterAddress("");
                          setRegisterOpen(true);
                        }}
                      >
                        <UserPlus className="h-3.5 w-3.5" />
                        Daftarkan &amp; Proses Order
                      </button>
                    </div>
                  )}
                </div>

                {activeOrder ? (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-[11px] font-semibold text-primary-700 uppercase tracking-wider">
                          Pesanan Aktif
                        </p>
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          <StatusBadge status={activeOrder.workflow_state} />
                        </div>
                      </div>
                      <Link
                        href={`/orders/${activeOrder.id}`}
                        className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-[11px] font-medium text-default-600 hover:bg-default-50 transition-colors"
                      >
                        Buka Detail <span className="text-[10px]">&rarr;</span>
                      </Link>
                    </div>

                    {activeOrder.attention_reason && (
                      <div className="callout callout-warning">
                        <div className="callout-icon">
                          <AlertTriangle className="h-3.5 w-3.5 text-warning-700" />
                        </div>
                        <div className="callout-content">
                          <p className="callout-title">{activeOrder.attention_reason}</p>
                        </div>
                      </div>
                    )}

                    <div className="space-y-2">
                      <p className="text-[11px] font-semibold text-default-400 uppercase tracking-wider">
                        Daftar Barang ({activeOrder.draft?.items.length ?? 0})
                      </p>
                      {(activeOrder.draft?.items ?? []).map((item) => (
                        <div key={item.id} className="rounded-sm border border-divider p-2 text-xs space-y-1">
                          <div className="flex items-start justify-between gap-2">
                            <span className="font-medium text-foreground">
                              {item.product_name || item.requested_name}
                            </span>
                            <StatusBadge status={item.validation_status} />
                          </div>
                          <div className="flex justify-between text-default-600">
                            <span>
                              {formatQuantity(item.requested_quantity)} {item.requested_unit}
                            </span>
                            <span className="font-mono font-semibold text-foreground">
                              {formatCurrency(item.subtotal_amount, activeOrder.draft?.currency)}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>

                    {activeOrder.draft && (
                      <div className="flex items-center justify-between rounded-sm border border-divider bg-default-50 p-2 text-sm font-semibold text-foreground tabular-nums">
                        <span>Total Sementara</span>
                        <span className="font-mono">
                          {formatCurrency(
                            activeOrder.draft.total_amount,
                            activeOrder.draft.currency,
                          )}
                        </span>
                      </div>
                    )}
                  </div>
                ) : (
                  <EmptyState
                    title="Belum ada pesanan aktif"
                    description="Pesanan baru dari percakapan ini akan muncul di sini setelah pelanggan mengirim daftar barang."
                  />
                )}
              </>
            )}
          </div>
        </div>
      </div>

      <ConfirmDialog
        isOpen={takeoverOpen}
        onClose={() => setTakeoverOpen(false)}
        onConfirm={handleTakeover}
        title="Ambil Alih Percakapan"
        description="Asisten AI otomatis akan dijeda sementara pada percakapan ini agar admin dapat membalas pelanggan secara langsung."
        confirmLabel="Ya, Ambil Alih"
        confirmColor="warning"
        isLoading={takingOver}
      />

      <ConfirmDialog
        isOpen={releaseOpen}
        onClose={() => setReleaseOpen(false)}
        onConfirm={handleRelease}
        title="Kembalikan ke Asisten AI"
        description="Asisten AI akan kembali aktif menjawab pesan baru pelanggan pada percakapan ini."
        confirmLabel="Aktifkan Kembali AI"
        confirmColor="primary"
        isLoading={releasing}
      />

      <DemoBoothModal
        isOpen={demoModalOpen}
        onClose={() => setDemoModalOpen(false)}
        onCompleted={async (res) => {
          await loadList();
          if (res.conversation_id) {
            setSelectedId(res.conversation_id);
            await loadDetail(res.conversation_id);
          }
        }}
      />

      <div
        id="register-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="register-modal-title"
        className={`fixed inset-0 z-50 flex items-center justify-center ${registerOpen ? "block" : "hidden"}`}
      >
        <div className="fixed inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setRegisterOpen(false)} />
        <div className="relative mx-4 w-full max-w-md">
          <div className="rounded-md border border-divider bg-content1 p-6 shadow-lg">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 id="register-modal-title" className="text-base font-semibold text-foreground">
                  Daftarkan Pelanggan &amp; Proses Order
                </h3>
                <p className="text-[11px] text-default-500">
                  Nomor {activeConv?.external_thread_id} akan disimpan lalu pesanan terakhir diproses ke penawaran harga.
                </p>
              </div>
              <button
                type="button"
                className="focus-ring rounded-md border border-divider bg-content1 p-2 text-default-400 hover:bg-default-50 hover:text-default-600 transition-colors"
                
                onClick={() => setRegisterOpen(false)}
                aria-label="Tutup modal"
              >
                <span className="sr-only">Tutup</span>
                <span className="block h-6 w-6" dangerouslySetInnerHTML={{ __html: '&times;' }} />
              </button>
            </div>
            <form onSubmit={(e) => {
              e.preventDefault();
              if (!token || !activeConv || registerName.trim().length < 2) return;
              setRegistering(true);
              setActionMsg(null);
              void api.quickRegisterConversationCustomer(token, activeConv.id, {
                name: registerName.trim(),
                delivery_address: registerAddress.trim() || null,
                reprocess_last_order: true,
              }).then((updated) => {
                setActiveConv(updated);
                setRegisterOpen(false);
                setActionMsg(`Pelanggan "${registerName.trim()}" didaftarkan dan pesanan diproses ulang.`);
                void loadList();
                void loadDetail(updated.id);
              }).catch((err) => {
                setActionMsg(err instanceof ApiClientError ? err.message : "Gagal mendaftarkan pelanggan.");
              }).finally(() => {
                setRegistering(false);
              });
            }} className="space-y-4">
              <div className="space-y-2">
                <label className="field-label">Nama Toko / Pelanggan</label>
                <input
                  type="text"
                  value={registerName}
                  onChange={(e) => setRegisterName(e.target.value)}
                  placeholder="Contoh: Toko Sumber Baru"
                  className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                />
              </div>
              <div className="space-y-2">
                <label className="field-label">Alamat Pengiriman (opsional)</label>
                <input
                  type="text"
                  value={registerAddress}
                  onChange={(e) => setRegisterAddress(e.target.value)}
                  placeholder="Contoh: Jl. Sudirman No. 12"
                  className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                />
              </div>
              {registering && (
                <p className="text-xs text-default-500">Menyimpan…</p>
              )}
            </form>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                className="focus-ring inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                
                onClick={() => setRegisterOpen(false)}
              >
                Batal
              </button>
              <button
                type="submit"
                form="register-form"
                className="focus-ring inline-flex items-center justify-center rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                disabled={registering || registerName.trim().length < 2}
              >
                {registering ? "Memproses…" : "Simpan &amp; Kirim Penawaran"}
              </button>
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}

export default function ConversationsPage() {
  return (
    <Suspense fallback={<LoadingState message="Memuat percakapan…" />}>
      <ConversationsContent />
    </Suspense>
  );
}
