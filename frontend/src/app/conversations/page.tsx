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
  Select,
  SelectItem,
  Switch,
  Textarea,
} from "@heroui/react";
import { Bot, ExternalLink, Hand, RefreshCw, Send } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ChatBubble } from "@/components/ChatBubble";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatCurrency, formatQuantity, formatRelativeTime } from "@/lib/format";
import type { ConversationDetail, ConversationSummary, OrderTask } from "@/types/api";

function ConversationsContent() {
  const searchParams = useSearchParams();
  const initialId = searchParams.get("id");
  const { token } = useAuth();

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
  const [actionMsg, setActionMsg] = useState<string | null>(null);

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
      title="Conversations"
      subtitle="Three-panel WhatsApp thread monitor, manual operator messaging, and live order context"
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
            Refresh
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
              <h2 className="text-sm font-semibold text-slate-900">Threads</h2>
              <Chip size="sm" variant="flat">
                {conversations.length}
              </Chip>
            </div>
            <Select
              aria-label="Filter conversation status"
              selectedKeys={[statusFilter]}
              onSelectionChange={(keys) => {
                const first = Array.from(keys)[0];
                if (first) setStatusFilter(String(first));
              }}
              size="sm"
              variant="bordered"
            >
              <SelectItem key="all">All Threads</SelectItem>
              <SelectItem key="open">AI Active (Open)</SelectItem>
              <SelectItem key="human_takeover">Human Takeover</SelectItem>
              <SelectItem key="closed">Closed</SelectItem>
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
                title="Select a conversation"
                description="Choose a WhatsApp thread from the left panel to inspect messages and reply."
              />
            </CardBody>
          ) : (
            <>
              <CardHeader className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3.5">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <h2 className="truncate text-sm font-semibold text-slate-900">
                      {activeConv.customer_name || activeConv.external_thread_id}
                    </h2>
                    <StatusBadge status={activeConv.status} />
                  </div>
                  <p className="font-mono text-[11px] text-slate-500">
                    {activeConv.channel.toUpperCase()} &middot; {activeConv.external_thread_id}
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
                    Take Over
                  </Button>
                ) : (
                  <Button
                    size="sm"
                    color="primary"
                    variant="flat"
                    startContent={<Bot className="h-3.5 w-3.5" />}
                    onPress={() => setReleaseOpen(true)}
                  >
                    Return to AI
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
                    title="No messages yet"
                    description="Messages exchanged in this thread will appear chronologically."
                  />
                ) : (
                  activeConv.messages.map((msg) => <ChatBubble key={msg.id} message={msg} />)
                )}
              </CardBody>

              <Divider />

              <form onSubmit={handleSendReply} className="space-y-2 p-3.5 bg-white">
                <Textarea
                  aria-label="Manual operator reply"
                  placeholder="Write a manual operator reply via WhatsApp…"
                  value={replyText}
                  onValueChange={setReplyText}
                  minRows={2}
                  maxRows={4}
                  variant="bordered"
                  size="sm"
                />
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] text-slate-500">
                    Sent messages are tagged as <strong className="text-slate-700">Human Operator</strong>
                  </span>
                  <Button
                    type="submit"
                    size="sm"
                    color="primary"
                    isDisabled={!replyText.trim()}
                    isLoading={sending}
                    endContent={<Send className="h-3.5 w-3.5" />}
                  >
                    Send Reply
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
              <h2 className="text-sm font-semibold text-slate-900">Order Context</h2>
              <p className="text-xs text-slate-500">
                Customer profile, current draft, and validation status
              </p>
            </div>
          </CardHeader>
          <CardBody className="space-y-4 p-4">
            {!activeConv ? (
              <p className="text-xs text-slate-500">No thread selected.</p>
            ) : (
              <>
                <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-1">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Customer
                  </p>
                  <p className="text-sm font-semibold text-slate-900">
                    {activeConv.customer_name ?? "Unidentified Customer"}
                  </p>
                  <p className="font-mono text-xs text-slate-500">
                    {activeConv.customer_code || activeConv.external_thread_id}
                  </p>
                </div>

                {activeOrder ? (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-mono text-xs font-semibold text-[#0F4C81]">
                          {activeOrder.task_number}
                        </p>
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          <StatusBadge status={activeOrder.workflow_state} />
                          <StatusBadge status={activeOrder.validation_status} />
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
                        Open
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
                        Draft Items ({activeOrder.draft?.items.length ?? 0})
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
                          {item.validation_reasons.length > 0 && (
                            <p className="text-[11px] text-amber-800">
                              {item.validation_reasons.join("; ")}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>

                    {activeOrder.draft && (
                      <div className="flex items-center justify-between rounded-lg bg-slate-100 px-3 py-2 text-sm font-semibold text-slate-900">
                        <span>Draft Total</span>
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
                    title="No linked active order"
                    description="No order draft has been created from this conversation yet."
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
        title="Take Over Conversation"
        description="Taking over pauses automated AI replies for this WhatsApp thread so human operators handle subsequent messages directly."
        confirmLabel="Confirm Takeover"
        confirmColor="warning"
        isLoading={takingOver}
      />

      <ConfirmDialog
        isOpen={releaseOpen}
        onClose={() => setReleaseOpen(false)}
        onConfirm={handleRelease}
        title="Return Conversation to AI"
        description="Automated AI order interpretation and replies will resume for incoming customer messages on this thread."
        confirmLabel="Resume AI Assistant"
        confirmColor="primary"
        isLoading={releasing}
      />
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
