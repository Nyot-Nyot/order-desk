"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Button,
  Chip,
  Divider,
  Input,
  Select,
  SelectItem,
  Spinner,
} from "@heroui/react";
import {
  CheckCircle2,
  ExternalLink,
  Link2,
  QrCode,
  RefreshCw,
  Smartphone,
  Unplug,
} from "lucide-react";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { hasPermission } from "@/lib/rbac";
import type { WhatsAppLiveOut } from "@/types/api";

export function WhatsAppLivePanel({
  compact = false,
  onStatusChange,
}: {
  compact?: boolean;
  onStatusChange?: (status: WhatsAppLiveOut) => void;
}) {
  const { token, user } = useAuth();
  const canManage = hasPermission(user?.role, "manage_automation_policies");

  const [live, setLive] = useState<WhatsAppLiveOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [relinking, setRelinking] = useState(false);
  const [modeInput, setModeInput] = useState<"mock" | "web_bridge" | "cloud">("web_bridge");
  const [urlInput, setUrlInput] = useState("");
  const [secretInput, setSecretInput] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadLive = useCallback(
    async (silent = false) => {
      if (!token) return;
      if (!silent) setLoading(true);
      try {
        const res = await api.getWhatsAppLiveStatus(token);
        setLive(res);
        setModeInput(
          res.whatsapp_mode === "web_bridge" || res.whatsapp_mode === "cloud"
            ? res.whatsapp_mode
            : "mock",
        );
        if (res.bridge_url) {
          setUrlInput((prev) => prev || res.bridge_url || "");
        }
        setError(null);
        onStatusChange?.(res);
      } catch (err) {
        setError(
          err instanceof ApiClientError ? err.message : "Gagal memeriksa status WhatsApp nyata.",
        );
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [token, onStatusChange],
  );

  useEffect(() => {
    void loadLive(false);
  }, [loadLive]);

  // Auto-refresh QR status every 5s while bridge awaits scan
  useEffect(() => {
    if (!live || live.whatsapp_mode !== "web_bridge" || live.connected) return;
    const timer = setInterval(() => {
      void loadLive(true);
    }, 5000);
    return () => clearInterval(timer);
  }, [live, loadLive]);

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.updateWhatsAppLiveConfig(token, {
        whatsapp_mode: modeInput,
        bridge_url: modeInput === "web_bridge" ? urlInput.trim() || null : null,
        bridge_secret: secretInput.trim() ? secretInput.trim() : undefined,
      });
      setLive(res);
      setSecretInput("");
      setNotice(
        modeInput === "web_bridge"
          ? res.connected
            ? `WhatsApp Bridge terhubung ke ${res.connected_phone || "nomor demo"}.`
            : "Bridge tersimpan. Scan kode QR di bawah dengan WhatsApp di HP demo."
          : "Pengaturan jalur WhatsApp diperbarui.",
      );
      onStatusChange?.(res);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal menyimpan konfigurasi bridge.");
    } finally {
      setSaving(false);
    }
  };

  const handleRelink = async () => {
    if (!token) return;
    setRelinking(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.relinkWhatsAppBridge(token);
      setLive(res);
      setNotice("Sesi lama diputus. Silakan scan QR baru yang muncul.");
      onStatusChange?.(res);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal mereset sesi QR bridge.");
    } finally {
      setRelinking(false);
    }
  };

  if (loading && !live) {
    return (
      <div className="flex items-center gap-2 py-4 text-xs text-default-500">
        <Spinner size="sm" />
        <span>Memeriksa status koneksi WhatsApp langsung…</span>
      </div>
    );
  }

  const statusChip = live?.connected
    ? { color: "success" as const, label: `Terhubung (${live.connected_phone || "Aktif"})` }
    : live?.whatsapp_mode === "web_bridge" && live.bridge_reachable
      ? { color: "warning" as const, label: "Menunggu Scan QR" }
      : live?.whatsapp_mode === "web_bridge"
        ? { color: "danger" as const, label: "Bridge Belum Terjangkau" }
        : live?.whatsapp_mode === "cloud"
          ? { color: "primary" as const, label: "Meta Cloud API" }
          : { color: "default" as const, label: "Mode Simulasi (Mock)" };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Smartphone className="h-4 w-4 text-primary" />
          <span className="text-sm font-semibold text-foreground">Status WhatsApp Langsung</span>
          <Chip size="sm" color={statusChip.color} variant="flat">
            {statusChip.label}
          </Chip>
        </div>
        <Button
          size="sm"
          variant="light"
          startContent={<RefreshCw className="h-3.5 w-3.5" />}
          onPress={() => void loadLive(false)}
          isLoading={loading}
        >
          Muat Ulang
        </Button>
      </div>

      {live?.connected && live.wa_me_url && (
        <div className="space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-0.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-800">
                <CheckCircle2 className="h-4 w-4" />
                <span>Siap Dites Pengunjung via WhatsApp Nyata</span>
              </div>
              <p className="font-mono text-sm font-semibold text-emerald-950">
                {live.connected_phone}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                as="a"
                href={live.wa_me_url}
                target="_blank"
                rel="noopener noreferrer"
                size="sm"
                color="success"
                endContent={<ExternalLink className="h-3.5 w-3.5" />}
              >
                Chat ke WhatsApp Demo
              </Button>
              {canManage && live.runtime_override_allowed && (
                <Button
                  size="sm"
                  variant="flat"
                  color="warning"
                  startContent={<Unplug className="h-3.5 w-3.5" />}
                  onPress={handleRelink}
                  isLoading={relinking}
                >
                  Ganti Nomor (Relink)
                </Button>
              )}
            </div>
          </div>

          <div className="rounded-xl bg-white/80 p-3 text-xs text-slate-700 space-y-1">
            <p className="font-semibold text-slate-900">Panduan Tes Cepat Pengunjung (3 Langkah):</p>
            <p>1. Kirim pesan dari HP Anda: <span className="font-mono font-medium">&quot;Halo, pesan Beras Premium 5 kg 2 karung&quot;</span></p>
            <p>2. Jika nomor belum terdaftar, balas <span className="font-mono font-medium">&quot;Nama Toko: Toko Uji&quot;</span> — penawaran harga Rupiah otomatis terkirim.</p>
            <p>3. Balas <span className="font-mono font-medium">&quot;Setuju&quot;</span> untuk langsung menerbitkan nomor Sales Order.</p>
          </div>
        </div>
      )}

      {live?.whatsapp_mode === "web_bridge" && !live.connected && live.qr_data_url && (
        <div className="flex flex-col items-center gap-3 rounded-2xl border border-amber-200 bg-amber-50/60 p-4 text-center">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-900">
            <QrCode className="h-4 w-4" />
            <span>Scan QR ini dari WhatsApp → Perangkat Tertaut (Link a Device)</span>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={live.qr_data_url}
              alt="QR Pairing WhatsApp OrderDesk"
              className={compact ? "h-48 w-48" : "h-56 w-56"}
            />
          </div>
          <p className="text-[11px] text-amber-800">
            QR diperbarui otomatis setiap 5 detik setelah terhubung.
          </p>
        </div>
      )}

      {live?.last_error && !live.connected && (
        <div className="rounded-xl border border-danger-200 bg-danger-50 px-3.5 py-2.5 text-xs text-danger-700">
          {live.last_error}
        </div>
      )}

      {notice && (
        <div className="rounded-xl border border-success-200 bg-success-50 px-3.5 py-2.5 text-xs text-success-800">
          {notice}
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-danger-200 bg-danger-50 px-3.5 py-2.5 text-xs text-danger-700">
          {error}
        </div>
      )}

      {canManage && live?.runtime_override_allowed && (
        <>
          <Divider />
          <form onSubmit={handleSaveConfig} className="space-y-3">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Select
                label="Jalur WhatsApp"
                labelPlacement="outside"
                selectedKeys={[modeInput]}
                onSelectionChange={(keys) => {
                  const first = Array.from(keys)[0];
                  if (first) setModeInput(first as "mock" | "web_bridge" | "cloud");
                }}
                size="sm"
                variant="bordered"
              >
                <SelectItem key="web_bridge">WhatsApp Nyata (Web Bridge QR)</SelectItem>
                <SelectItem key="mock">Simulasi Booth (Tanpa HP)</SelectItem>
                <SelectItem key="cloud">Meta Cloud API (Resmi)</SelectItem>
              </Select>

              {modeInput === "web_bridge" && (
                <Input
                  label="URL Publik Bridge (Tunnel HTTPS)"
                  labelPlacement="outside"
                  placeholder="https://xxx.trycloudflare.com (atau URL tunnel publik lain)"
                  value={urlInput}
                  onValueChange={setUrlInput}
                  size="sm"
                  variant="bordered"
                />
              )}
            </div>

            {modeInput === "web_bridge" &&
              /(^|\/\/)(localhost|127\.0\.0\.1)(:|\/|$)/.test(urlInput.trim().toLowerCase()) && (
                <div className="rounded-xl border border-warning-200 bg-warning-50 px-3.5 py-2.5 text-xs text-warning-800">
                  URL ini masih <strong>localhost</strong> — itu hanya bisa dijangkau backend
                  yang berjalan di komputer yang sama. Dashboard ini dilayani backend cloud,
                  jadi isilah <strong>URL Tunnel HTTPS publik</strong> (mis.{" "}
                  <code className="font-mono">https://…trycloudflare.com</code>) yang dicetak{" "}
                  <code className="font-mono">whatsapp_live.ps1</code>, bukan localhost. Secret
                  saja tidak cukup — URL dan secret harus dua-duanya terisi dari sesi skrip yang
                  sama.
                </div>
              )}

            {modeInput === "web_bridge" && (
              <Input
                label={
                  live.has_bridge_secret
                    ? "Secret Bridge (X-Bridge-Secret — kosongkan jika tidak diubah)"
                    : "Secret Bridge (X-Bridge-Secret)"
                }
                labelPlacement="outside"
                type="password"
                placeholder="Harus sama dengan BRIDGE_SECRET di skrip bridge"
                value={secretInput}
                onValueChange={setSecretInput}
                size="sm"
                variant="bordered"
              />
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <p className="text-[11px] text-default-500">
                Webhook backend: <code className="font-mono">{live.webhook_path}</code>
              </p>
              <Button
                type="submit"
                size="sm"
                color="primary"
                isLoading={saving}
                startContent={<Link2 className="h-3.5 w-3.5" />}
              >
                Simpan &amp; Hubungkan
              </Button>
            </div>
          </form>
        </>
      )}
    </div>
  );
}
