"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Bot, CheckCircle2, MessageSquarePlus, RotateCcw, Send } from "lucide-react";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { WhatsAppLivePanel } from "@/components/WhatsAppLivePanel";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { hasPermission } from "@/lib/rbac";
import type { SimulateDemoMessageOut } from "@/types/api";

const DEMO_CUSTOMERS = [
  { key: "6281234567890", label: "Toko Makmur (+6281234567890 · Pelanggan Tetap)" },
  { key: "6281234567892", label: "Toko Jaya (+6281234567892 · Uji Produk Ambigu)" },
  { key: "6281234567893", label: "Toko Sinar (+6281234567893 · Uji Stok Terbatas)" },
  { key: "6287776665554", label: "Nomor Baru (+6287776665554 · Belum Terdaftar)" },
];

const QUICK_PROMPTS = [
  { label: "Order Lancar", sender: "6281234567890", text: "Halo, pesan Beras Premium 5 kg 3 karung dan Minyak Goreng 1 L 2 dus" },
  { label: "Produk Ambigu", sender: "6281234567892", text: "Bang, pesan minyak kuning 2 dus" },
  { label: "Stok Terbatas", sender: "6281234567893", text: "Pesan gula pasir 10 sak" },
  { label: "Konfirmasi Setuju", sender: "6281234567890", text: "Setuju" },
];

export function DemoBoothModal({
  isOpen,
  onClose,
  onCompleted,
}: {
  isOpen: boolean;
  onClose: () => void;
  onCompleted?: (result: SimulateDemoMessageOut) => void | Promise<void>;
}) {
  const { token, user } = useAuth();
  const canReset = hasPermission(user?.role, "manage_automation_policies");

  const [senderNumber, setSenderNumber] = useState("6281234567890");
  const [messageText, setMessageText] = useState(
    "Halo, pesan Beras Premium 5 kg 3 karung dan Minyak Goreng 1 L 2 dus",
  );
  const [sending, setSending] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [result, setResult] = useState<SimulateDemoMessageOut | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"simulasi" | "whatsapp_nyata">("simulasi");

  const handleSimulate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !messageText.trim()) return;
    setSending(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.simulateDemoMessage(token, {
        sender_number: senderNumber,
        text: messageText.trim(),
      });
      setResult(res);
      if (onCompleted) {
        await onCompleted(res);
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal menjalankan simulasi WhatsApp.");
    } finally {
      setSending(false);
    }
  };

  const handleReset = async () => {
    if (!token) return;
    setResetting(true);
    setError(null);
    try {
      const res = await api.resetDemoData(token);
      setResult(null);
      setNotice(
        `Data demo direset rapi (${res.products} produk, ${res.customers} pelanggan, ${res.order_tasks} sampel pesanan).`,
      );
      setResetOpen(false);
      if (onCompleted) {
        await onCompleted({
          processed_messages: 0,
          order_task_ids: [],
          conversation_id: null,
          reply_texts: [],
        });
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal mereset data demo.");
    } finally {
      setResetting(false);
    }
  };

  return (
    <>
      <div
        id="demo-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="demo-modal-title"
        className={`fixed inset-0 z-50 flex items-center justify-center ${isOpen ? "block" : "hidden"}`}
      >
        <div className="fixed inset-0 bg-black/40 backdrop-blur-sm" onClick={onClose} />
        <div className="relative mx-4 w-full max-w-2xl">
          <div className="rounded-md border border-divider bg-content1 shadow-lg flex flex-col h-[85vh]">
            <div className="flex items-center justify-between gap-2 border-b border-divider px-4 py-3">
              <div className="flex items-center gap-2">
                <div className="flex h-8 w-8 items-center justify-center rounded-sm bg-primary text-sm font-bold text-primary-foreground">
                  <MessageSquarePlus className="h-4 w-4" />
                </div>
                <div>
                  <h3 id="demo-modal-title" className="text-base font-semibold text-foreground">
                    Mode Demo Booth
                  </h3>
                  <p className="text-[11px] text-default-500">
                    Simulasikan chat WhatsApp pelanggan tanpa perlu HP atau Meta Cloud API
                  </p>
                </div>
              </div>
              <span
                className="inline-flex items-center justify-center rounded-xs border border-primary bg-primary-50 px-1.5 py-0.5 text-[10px] font-semibold text-primary-700"
              >
                Siap Presentasi
              </span>
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-4">
              <div className="flex items-center gap-2">
                <select
                  value={activeTab}
                  onChange={(e) => setActiveTab(e.target.value as "simulasi" | "whatsapp_nyata")}
                  className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-1.5 text-xs text-foreground focus:border-primary transition-colors"
                >
                  <option value="simulasi">Simulasi Cepat</option>
                  <option value="whatsapp_nyata">WhatsApp Nyata (HP)</option>
                </select>
              </div>

              {activeTab === "whatsapp_nyata" ? (
                <WhatsAppLivePanel compact />
              ) : (
                <>
                  <div className="space-y-1.5">
                    <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                      Skenario Cepat
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {QUICK_PROMPTS.map((preset) => (
                        <button
                          key={preset.label}
                          type="button"
                          className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2.5 py-1.5 text-xs font-medium text-default-600 hover:bg-default-50 hover:text-primary transition-colors"
                          onClick={() => {
                            setSenderNumber(preset.sender);
                            setMessageText(preset.text);
                            setError(null);
                          }}
                        >
                          {preset.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <form id="demo-booth-form" onSubmit={handleSimulate} className="space-y-3">
                    <div className="space-y-2">
                      <label className="field-label">Pengirim WhatsApp</label>
                      <select
                        value={senderNumber}
                        onChange={(e) => setSenderNumber(e.target.value)}
                        className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-2 text-sm text-foreground focus:border-primary transition-colors"
                      >
                        {DEMO_CUSTOMERS.map((cust) => (
                          <option key={cust.key} value={cust.key}>
                            {cust.label}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="space-y-2">
                      <label className="field-label">Pesan WhatsApp Pelanggan</label>
                      <textarea
                        placeholder="Ketik pesan order seperti pelanggan di WhatsApp…"
                        value={messageText}
                        onChange={(e) => setMessageText(e.target.value)}
                        rows={3}
                        className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                      />
                    </div>
                    {error && (
                      <div className="rounded-sm border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
                        {error}
                      </div>
                    )}
                    {notice && (
                      <div className="callout callout-success">
                        <div className="callout-icon">
                          <CheckCircle2 className="h-3.5 w-3.5 text-success-700" />
                        </div>
                        <div className="callout-content">
                          <p className="callout-title">{notice}</p>
                        </div>
                      </div>
                    )}
                    {result && result.reply_texts.length > 0 && (
                      <div className="space-y-2 rounded-sm border border-primary bg-primary-50/40 p-4">
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-1.5 text-xs font-semibold text-primary-700">
                            <Bot className="h-4 w-4" />
                            <span>Balasan Asisten OrderDesk ke Pelanggan</span>
                          </div>
                          {result.conversation_id && (
                            <Link
                              href={`/conversations?id=${result.conversation_id}`}
                              className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-[11px] font-medium text-default-600 hover:bg-default-50 transition-colors"
                              onClick={onClose}
                            >
                              Buka di Percakapan <span className="text-[10px]">&rarr;</span>
                            </Link>
                          )}
                        </div>
                        <div className="mt-2 space-y-1">
                          {result.reply_texts.map((reply, idx) => (
                            <p key={idx} className="whitespace-pre-wrap text-xs text-foreground">
                              {reply}
                            </p>
                          ))}
                        </div>
                      </div>
                    )}
                  </form>
                </>
              )}
            </div>

            <div className="border-t border-divider px-4 py-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                {canReset && (
                  <button
                    type="button"
                    className="focus-ring inline-flex items-center gap-2 rounded-sm border border-warning bg-warning-50 px-3 py-2 text-xs font-semibold text-warning-700 hover:bg-warning-100 transition-colors"
                    onClick={() => setResetOpen(true)}
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Reset Data Demo
                  </button>
                )}
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  className="focus-ring inline-flex items-center justify-center rounded-sm border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                  onClick={onClose}
                >
                  Tutup
                </button>
                {activeTab === "simulasi" && (
                  <button
                    type="submit"
                    form="demo-booth-form"
                    className="focus-ring inline-flex items-center justify-center rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                    disabled={!messageText.trim() || sending}
                  >
                    <Send className="h-3.5 w-3.5" />
                    Kirim Simulasi WhatsApp
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>

      <ConfirmDialog
        isOpen={resetOpen}
        onClose={() => setResetOpen(false)}
        onConfirm={handleReset}
        title="Reset Data Demo"
        description="Semua pesanan, penawaran, dan percakapan simulasi sebelumnya akan dibersihkan lalu dikembalikan ke kondisi awal demo."
        confirmLabel="Ya, Reset Sekarang"
        confirmColor="warning"
        isLoading={resetting}
      />
    </>
  );
}
