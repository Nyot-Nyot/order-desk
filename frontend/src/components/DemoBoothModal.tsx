"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  Button,
  Chip,
  Divider,
  Modal,
  ModalBody,
  ModalContent,
  ModalFooter,
  ModalHeader,
  Select,
  SelectItem,
  Tab,
  Tabs,
  Textarea,
} from "@heroui/react";
import { Bot, ExternalLink, MessageSquarePlus, RotateCcw, Send, Sparkles } from "lucide-react";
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
  {
    label: "Order Lancar",
    sender: "6281234567890",
    text: "Halo, pesan Beras Premium 5 kg 3 karung dan Minyak Goreng 1 L 2 dus",
  },
  {
    label: "Produk Ambigu",
    sender: "6281234567892",
    text: "Bang, pesan minyak kuning 2 dus",
  },
  {
    label: "Stok Terbatas",
    sender: "6281234567893",
    text: "Pesan gula pasir 10 sak",
  },
  {
    label: "Konfirmasi Setuju",
    sender: "6281234567890",
    text: "Setuju",
  },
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
      setError(
        err instanceof ApiClientError ? err.message : "Gagal menjalankan simulasi WhatsApp.",
      );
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
      <Modal isOpen={isOpen} onClose={onClose} size="xl" scrollBehavior="inside">
        <ModalContent>
          <ModalHeader className="flex items-center justify-between gap-2 border-b border-divider">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary-50 text-primary">
                <MessageSquarePlus className="h-4 w-4" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-foreground">Mode Demo Booth</h3>
                <p className="text-xs font-normal text-default-500">
                  Simulasikan chat WhatsApp pelanggan tanpa perlu HP atau Meta Cloud API
                </p>
              </div>
            </div>
            <Chip size="sm" color="primary" variant="flat" startContent={<Sparkles className="h-3 w-3" />}>
              Siap Presentasi
            </Chip>
          </ModalHeader>

          <ModalBody className="space-y-4 py-4">
            <Tabs
              selectedKey={activeTab}
              onSelectionChange={(k) => setActiveTab(k === "whatsapp_nyata" ? "whatsapp_nyata" : "simulasi")}
              size="sm"
              color="primary"
              variant="underlined"
            >
              <Tab key="simulasi" title="Simulasi Cepat" />
              <Tab key="whatsapp_nyata" title="WhatsApp Nyata (HP)" />
            </Tabs>

            {activeTab === "whatsapp_nyata" ? (
              <WhatsAppLivePanel compact />
            ) : (
              <>
            <div className="space-y-1.5">
              <p className="text-xs font-semibold text-default-600">Skenario Cepat</p>
              <div className="flex flex-wrap gap-2">
                {QUICK_PROMPTS.map((preset) => (
                  <Button
                    key={preset.label}
                    size="sm"
                    variant="flat"
                    color="primary"
                    onPress={() => {
                      setSenderNumber(preset.sender);
                      setMessageText(preset.text);
                      setError(null);
                    }}
                  >
                    {preset.label}
                  </Button>
                ))}
              </div>
            </div>

            <form id="demo-booth-form" onSubmit={handleSimulate} className="space-y-3">
              <Select
                label="Pengirim WhatsApp"
                labelPlacement="outside"
                selectedKeys={[senderNumber]}
                onSelectionChange={(keys) => {
                  const first = Array.from(keys)[0];
                  if (first) setSenderNumber(String(first));
                }}
                variant="bordered"
                size="sm"
              >
                {DEMO_CUSTOMERS.map((cust) => (
                  <SelectItem key={cust.key}>{cust.label}</SelectItem>
                ))}
              </Select>

              <Textarea
                label="Pesan WhatsApp Pelanggan"
                labelPlacement="outside"
                placeholder="Ketik pesan order seperti pelanggan di WhatsApp…"
                value={messageText}
                onValueChange={setMessageText}
                minRows={3}
                variant="bordered"
              />
            </form>

            {error && (
              <div className="rounded-xl border border-danger-200 bg-danger-50 px-3.5 py-2.5 text-xs text-danger-700">
                {error}
              </div>
            )}

            {notice && (
              <div className="rounded-xl border border-success-200 bg-success-50 px-3.5 py-2.5 text-xs text-success-800">
                {notice}
              </div>
            )}

            {result && result.reply_texts.length > 0 && (
              <div className="space-y-2 rounded-2xl border border-primary-200 bg-primary-50/40 p-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-primary">
                    <Bot className="h-4 w-4" />
                    <span>Balasan Asisten OrderDesk ke Pelanggan</span>
                  </div>
                  {result.conversation_id && (
                    <Button
                      as={Link}
                      href={`/conversations?id=${result.conversation_id}`}
                      size="sm"
                      variant="light"
                      color="primary"
                      endContent={<ExternalLink className="h-3.5 w-3.5" />}
                      onPress={onClose}
                    >
                      Buka di Percakapan
                    </Button>
                  )}
                </div>
                <Divider />
                {result.reply_texts.map((reply, idx) => (
                  <p key={idx} className="whitespace-pre-wrap text-xs leading-relaxed text-foreground">
                    {reply}
                  </p>
                ))}
              </div>
            )}
              </>
            )}
          </ModalBody>

          <ModalFooter className="flex flex-wrap items-center justify-between gap-2 border-t border-divider">
            <div>
              {canReset && (
                <Button
                  size="sm"
                  variant="flat"
                  color="warning"
                  startContent={<RotateCcw className="h-3.5 w-3.5" />}
                  onPress={() => setResetOpen(true)}
                >
                  Reset Data Demo
                </Button>
              )}
            </div>
            <div className="flex items-center gap-2">
              <Button size="sm" variant="light" onPress={onClose}>
                Tutup
              </Button>
              {activeTab === "simulasi" && (
                <Button
                  type="submit"
                  form="demo-booth-form"
                  size="sm"
                  color="primary"
                  isDisabled={!messageText.trim()}
                  isLoading={sending}
                  startContent={<Send className="h-3.5 w-3.5" />}
                >
                  Kirim Simulasi WhatsApp
                </Button>
              )}
            </div>
          </ModalFooter>
        </ModalContent>
      </Modal>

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
