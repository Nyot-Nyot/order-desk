"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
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
  Select,
  SelectItem,
  Switch,
  Textarea,
} from "@heroui/react";
import { Bot, ExternalLink, Hand, MessageSquarePlus, RefreshCw, Send, UserPlus } from "lucide-react";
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
      setError(err instanceof ApiClientError ? err.message : "Failed to load conversations");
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
      setError(err instanceof ApiClientError ? err.message : "Failed to load conversation");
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
      setActionMsg("Human takeover active. AI auto-replies are paused for this thread.");
      await loadList();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to take over conversation");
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
      setActionMsg("Returned to AI assistant. Automated replies are enabled for this thread.");
      await loadList();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to return conversation to AI");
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
      setError(err instanceof ApiClientError ? err.message : "Failed to send message");
    } finally {
      setSending(false);
    }
  };

  return (
    <AppShell
      title="Percakapan WhatsApp"
      subtitle="Pantau chat pelanggan secara langsung, ambil alih bila perlu, dan lihat ringkasan pesanannya"
      actions={
        <div className="flex items-center gap-3">
          <Switch
            size="sm"
            isSelected={liveRefresh}
            onValueChange={setLiveRefresh}
            color="primary"
          >
            <span className="text-xs font-medium text-default-600">Otomatis 5 dtk</span>
          </Switch>
          <Button
            size="sm"
            color="primary"
            variant="flat"
            startContent={<MessageSquarePlus className="h-3.5 w-3.5" />}
            onPress={() => setDemoModalOpen(true)}
          >
            Simulasi Chat WA
          </Button>
          <Button
            size="sm"
            variant="bordered"
            startContent={<RefreshCw className="h-3.5 w-3.5" />}
            onPress={() => {
              void loadList();
              if (selectedId) void loadDetail(selectedId);
            }}
            isLoading={loadingList || loadingDetail}
          >
            Muat Ulang
          </Button>
        </div>
      }
    >
      {error && <ErrorState message={error} onRetry={loadList} />}

      <div className="mt-2 grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Left Panel: Conversation List */}
        <Card shadow="sm" className="border border-divider bg-content1 lg:col-span-3">
          <CardHeader className="flex flex-col items-stretch gap-2 border-b border-divider p-3.5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900">Daftar Chat</h2>
              <Chip size="sm" variant="flat">
                {conversations.length}
              </Chip>
            </div>
            <Select
              aria-label="Filter status percakapan"
              selectedKeys={[statusFilter]}
              onSelectionChange={(keys) => {
                const first = Array.from(keys)[0];
                if (first) setStatusFilter(String(first));
              }}
              size="sm"
              variant="bordered"
            >
              <SelectItem key="all">Semua Percakapan</SelectItem>
              <SelectItem key="open">Ditangani AI</SelectItem>
              <SelectItem key="human_takeover">Ditangani Admin</SelectItem>
              <SelectItem key="closed">Selesai</SelectItem>
            </Select>
          </CardHeader>
          <CardBody className="max-h-[65vh] space-y-1.5 overflow-y-auto p-2.5">
            {loadingList && conversations.length === 0 ? (
              <LoadingState message="Loading threads…" />
            ) : conversations.length === 0 ? (
              <EmptyState
                title="No conversations"
                description="Incoming WhatsApp messages will create threads here automatically."
              />
            ) : (
              conversations.map((conv) => {
                const selected = conv.id === selectedId;
                return (
                  <button
                    key={conv.id}
                    type="button"
                    onClick={() => setSelectedId(conv.id)}
                    className={`w-full rounded-xl border p-3 text-left transition ${
                      selected
                        ? "border-primary bg-primary-50/50 shadow-sm"
                        : "border-transparent hover:border-divider hover:bg-content2"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-semibold text-slate-900">
                        {conv.customer_name || conv.external_thread_id}
                      </span>
                      {conv.unread_count > 0 && (
                        <Chip size="sm" color="primary" className="h-5 min-w-5 px-1 text-[11px]">
                          {conv.unread_count}
                        </Chip>
                      )}
                    </div>
                    <p className="mt-0.5 truncate font-mono text-[11px] text-slate-500">
                      {conv.external_thread_id}
                    </p>
                    {conv.last_message_preview && (
                      <p className="mt-1 line-clamp-2 text-xs text-slate-600">
                        {conv.last_message_preview}
                      </p>
                    )}
                    <div className="mt-2 flex items-center justify-between gap-2">
                      <StatusBadge status={conv.status} />
                      <span className="text-[11px] text-slate-400">
                        {formatRelativeTime(conv.last_message_at)}
                      </span>
                    </div>
                  </button>
                );
              })
            )}
          </CardBody>
        </Card>

        {/* Center Panel: Chat View */}
        <Card shadow="sm" className="border border-divider bg-content1 lg:col-span-5">
          {!activeConv ? (
            <CardBody className="p-6">
              <EmptyState
                title="Pilih percakapan"
                description="Pilih salah satu chat WhatsApp di sebelah kiri untuk membaca isi pesan dan membalas."
              />
            </CardBody>
          ) : (
            <>
              <CardHeader className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3.5">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <h2 className="truncate text-sm font-semibold text-slate-900">
                      {activeConv.customer_name || "Pelanggan Baru"}
                    </h2>
                    <StatusBadge status={activeConv.status} />
                  </div>
                  <p className="font-mono text-[11px] text-slate-500">
                    WhatsApp &middot; {activeConv.external_thread_id}
                  </p>
                </div>
                {activeConv.status !== "human_takeover" ? (
                  <Button
                    size="sm"
                    color="warning"
                    variant="flat"
                    startContent={<Hand className="h-3.5 w-3.5" />}
                    onPress={() => setTakeoverOpen(true)}
                  >
                    Ambil Alih Admin
                  </Button>
                ) : (
                  <Button
                    size="sm"
                    color="primary"
                    variant="flat"
                    startContent={<Bot className="h-3.5 w-3.5" />}
                    onPress={() => setReleaseOpen(true)}
                  >
                    Kembalikan ke AI
                  </Button>
                )}
              </CardHeader>

              {actionMsg && (
                <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-900">
                  {actionMsg}
                </div>
              )}

              <CardBody className="flex h-[52vh] flex-col gap-3 overflow-y-auto bg-slate-50/50 p-4">
                {activeConv.messages.length === 0 ? (
                  <EmptyState
                    title="Belum ada pesan"
                    description="Pesan masuk dan balasan WhatsApp akan tampil berurutan di sini."
                  />
                ) : (
                  activeConv.messages.map((msg) => <ChatBubble key={msg.id} message={msg} />)
                )}
              </CardBody>

              <Divider />

              <form onSubmit={handleSendReply} className="space-y-2 p-3.5 bg-white">
                <Textarea
                  aria-label="Balasan manual admin"
                  placeholder="Tulis balasan WhatsApp langsung ke pelanggan…"
                  value={replyText}
                  onValueChange={setReplyText}
                  minRows={2}
                  maxRows={4}
                  variant="bordered"
                  size="sm"
                />
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] text-slate-500">
                    Pesan terkirim sebagai <strong className="text-slate-700">Admin Toko</strong>
                  </span>
                  <Button
                    type="submit"
                    size="sm"
                    color="primary"
                    isDisabled={!replyText.trim()}
                    isLoading={sending}
                    endContent={<Send className="h-3.5 w-3.5" />}
                  >
                    Kirim Balasan
                  </Button>
                </div>
              </form>
            </>
          )}
        </Card>

        {/* Right Panel: Order Context */}
        <Card shadow="sm" className="border border-divider bg-content1 lg:col-span-4">
          <CardHeader className="border-b border-divider px-4 py-3.5">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Ringkasan Pesanan</h2>
              <p className="text-xs text-slate-500">
                Profil pelanggan, daftar barang, dan status verifikasi
              </p>
            </div>
          </CardHeader>
          <CardBody className="space-y-4 p-4">
            {!activeConv ? (
              <p className="text-xs text-slate-500">Belum ada percakapan dipilih.</p>
            ) : (
              <>
                <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-1">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Pelanggan
                  </p>
                  <p className="text-sm font-semibold text-slate-900">
                    {activeConv.customer_name ?? "Pelanggan Baru (Belum Terdaftar)"}
                  </p>
                  <p className="font-mono text-xs text-slate-500">
                    {activeConv.external_thread_id}
                  </p>
                  {!activeConv.customer_id && canQuickRegister && (
                    <div className="pt-2">
                      <Button
                        size="sm"
                        color="primary"
                        variant="flat"
                        startContent={<UserPlus className="h-3.5 w-3.5" />}
                        onPress={() => {
                          setRegisterName("");
                          setRegisterAddress("");
                          setRegisterOpen(true);
                        }}
                      >
                        Daftarkan &amp; Proses Order
                      </Button>
                    </div>
                  )}
                </div>

                {activeOrder ? (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-xs font-semibold text-[#0F4C81]">
                          Pesanan Aktif
                        </p>
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          <StatusBadge status={activeOrder.workflow_state} />
                        </div>
                      </div>
                      <Button
                        as={Link}
                        href={`/orders/${activeOrder.id}`}
                        size="sm"
                        variant="flat"
                        color="primary"
                        endContent={<ExternalLink className="h-3.5 w-3.5" />}
                      >
                        Buka Detail
                      </Button>
                    </div>

                    {activeOrder.attention_reason && (
                      <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                        {activeOrder.attention_reason}
                      </div>
                    )}

                    <Divider />

                    <div className="space-y-2">
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                        Daftar Barang ({activeOrder.draft?.items.length ?? 0})
                      </p>
                      {(activeOrder.draft?.items ?? []).map((item) => (
                        <div
                          key={item.id}
                          className="rounded-lg border border-slate-200 p-2.5 text-xs space-y-1"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <span className="font-medium text-slate-900">
                              {item.product_name || item.requested_name}
                            </span>
                            <StatusBadge status={item.validation_status} />
                          </div>
                          <div className="flex justify-between text-slate-600">
                            <span>
                              {formatQuantity(item.requested_quantity)} {item.requested_unit}
                            </span>
                            <span className="font-mono font-semibold text-slate-900">
                              {formatCurrency(item.subtotal_amount, activeOrder.draft?.currency)}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>

                    {activeOrder.draft && (
                      <div className="flex items-center justify-between rounded-lg bg-slate-100 px-3 py-2 text-sm font-semibold text-slate-900">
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
                    description="Pesanan baru dari chat ini akan muncul otomatis setelah pelanggan mengirim daftar barang."
                  />
                )}
              </>
            )}
          </CardBody>
        </Card>
      </div>

      <ConfirmDialog
        isOpen={takeoverOpen}
        onClose={() => setTakeoverOpen(false)}
        onConfirm={handleTakeover}
        title="Ambil Alih Percakapan"
        description="Balasan AI otomatis akan dijeda sementara pada chat ini agar admin dapat membalas pelanggan secara langsung."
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

      <Modal isOpen={registerOpen} onClose={() => setRegisterOpen(false)} size="md">
        <ModalContent>
          <ModalHeader className="border-b border-divider">
            <div>
              <h3 className="text-base font-semibold text-foreground">
                Daftarkan Pelanggan &amp; Proses Order
              </h3>
              <p className="text-xs font-normal text-default-500">
                Nomor {activeConv?.external_thread_id} akan disimpan lalu pesanan terakhir langsung diproses ke penawaran harga.
              </p>
            </div>
          </ModalHeader>
          <ModalBody className="space-y-3 py-4">
            <Input
              label="Nama Toko / Pelanggan"
              labelPlacement="outside"
              placeholder="Contoh: Toko Sumber Baru"
              value={registerName}
              onValueChange={setRegisterName}
              size="sm"
              variant="bordered"
              isRequired
            />
            <Input
              label="Alamat Pengiriman (opsional)"
              labelPlacement="outside"
              placeholder="Contoh: Jl. Sudirman No. 12"
              value={registerAddress}
              onValueChange={setRegisterAddress}
              size="sm"
              variant="bordered"
            />
          </ModalBody>
          <ModalFooter className="border-t border-divider">
            <Button size="sm" variant="light" onPress={() => setRegisterOpen(false)}>
              Batal
            </Button>
            <Button
              size="sm"
              color="primary"
              isDisabled={registerName.trim().length < 2}
              isLoading={registering}
              onPress={async () => {
                if (!token || !activeConv || registerName.trim().length < 2) return;
                setRegistering(true);
                setActionMsg(null);
                try {
                  const updated = await api.quickRegisterConversationCustomer(token, activeConv.id, {
                    name: registerName.trim(),
                    delivery_address: registerAddress.trim() || null,
                    reprocess_last_order: true,
                  });
                  setActiveConv(updated);
                  setRegisterOpen(false);
                  setActionMsg(`Pelanggan "${registerName.trim()}" didaftarkan dan pesanan diproses ulang.`);
                  await loadList();
                  await loadDetail(updated.id);
                } catch (err) {
                  setActionMsg(
                    err instanceof ApiClientError ? err.message : "Gagal mendaftarkan pelanggan.",
                  );
                } finally {
                  setRegistering(false);
                }
              }}
            >
              Simpan &amp; Kirim Penawaran
            </Button>
          </ModalFooter>
        </ModalContent>
      </Modal>
    </AppShell>
  );
}

export default function ConversationsPage() {
  return (
    <Suspense fallback={<LoadingState message="Loading conversations…" />}>
      <ConversationsContent />
    </Suspense>
  );
}
