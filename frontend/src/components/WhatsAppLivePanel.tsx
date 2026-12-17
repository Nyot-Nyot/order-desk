"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Link2, QrCode, RefreshCw, Smartphone, Unplug } from "lucide-react";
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
      <div className="flex items-center gap-2 py-2 text-[11px] text-default-500">
        <span className="relative flex h-3 w-3">
          <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary opacity-75"></span>
          <span className="relative inline-flex rounded-full h-3 w-3 bg-primary"></span>
        </span>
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
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-1.5">
        <div className="flex items-center gap-1.5">
          <Smartphone className="h-3.5 w-3.5 text-primary" />
          <span className="text-sm font-semibold text-foreground">Status WhatsApp Langsung</span>
          <span
            className={`inline-flex items-center justify-center rounded-xs border px-1.5 py-0.5 text-[10px] font-semibold ${
              statusChip.color === "success"
                ? "border-success bg-success-50 text-success-700"
                : statusChip.color === "warning"
                  ? "border-warning bg-warning-50 text-warning-700"
                  : statusChip.color === "danger"
                    ? "border-danger bg-danger-50 text-danger-700"
                    : statusChip.color === "primary"
                      ? "border-primary bg-primary-50 text-primary-700"
                      : "border-divider bg-content1 text-default-600"
            }`}
          >
            {statusChip.label}
          </span>
        </div>
        <button
          type="button"
          className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-[11px] font-medium text-default-600 hover:bg-default-50 transition-colors"
          onClick={() => void loadLive(false)}
          disabled={loading}
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Muat Ulang
        </button>
      </div>

      {live?.connected && live.wa_me_url && (
        <div className="space-y-2 rounded-sm border border-success bg-success-50/70 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="space-y-0.5">
              <div className="flex items-center gap-1 text-[10px] font-semibold text-success-800">
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>Siap Dites Pengunjung via WhatsApp Nyata</span>
              </div>
              <p className="font-mono text-[11px] font-semibold text-success-950 truncate">
                {live.connected_phone}
              </p>
            </div>
            <div className="flex flex-wrap gap-1">
              <a
                href={live.wa_me_url}
                target="_blank"
                rel="noopener noreferrer"
                className="focus-ring inline-flex items-center gap-1 rounded-sm border border-success bg-success-50 px-2.5 py-1 text-[11px] font-semibold text-success-700 hover:bg-success-100 transition-colors"
              >
                Chat ke WhatsApp Demo
              </a>
              {canManage && live.runtime_override_allowed && (
                <button
                  type="button"
                  className="focus-ring inline-flex items-center gap-1 rounded-sm border border-warning bg-warning-50 px-2 py-1 text-[11px] font-semibold text-warning-700 hover:bg-warning-100 transition-colors"
                  onClick={handleRelink}
                  disabled={relinking}
                >
                  <Unplug className="h-3 w-3" />
                  Ganti Nomor (Relink)
                </button>
              )}
            </div>
          </div>

          <div className="rounded-sm bg-white/80 p-2 text-[11px] text-default-700 space-y-1">
            <p className="font-semibold text-default-900">Panduan Tes Cepat Pengunjung (3 Langkah):</p>
            <p>
              1. Kirim pesan dari HP Anda:
              <span className="font-mono font-medium">&quot;Halo, pesan Beras Premium 5 kg 2 karung&quot;</span>
            </p>
            <p>
              2. Jika nomor belum terdaftar, balas:
              <span className="font-mono font-medium">&quot;Nama Toko: Toko Uji&quot;</span>
              &mdash; penawaran harga Rupiah otomatis terkirim.
            </p>
            <p>
              3. Balas:
              <span className="font-mono font-medium">&quot;Setuju&quot;</span> untuk langsung
              menerbitkan nomor Sales Order.
            </p>
          </div>
        </div>
      )}

      {live?.whatsapp_mode === "web_bridge" && !live.connected && live.qr_data_url && (
        <div className="flex flex-col items-center gap-2 rounded-sm border border-warning bg-warning-50/60 p-3 text-center">
          <div className="flex items-center gap-1 text-[10px] font-semibold text-warning-900">
            <QrCode className="h-3.5 w-3.5" />
            <span>Scan QR dari WhatsApp &rarr; Perangkat Tertaut</span>
          </div>
          <div className="rounded-sm border border-divider bg-white p-2 shadow-sm">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={live.qr_data_url}
              alt="QR Pairing WhatsApp OrderDesk"
              className={compact ? "h-40 w-40" : "h-48 w-48"}
            />
          </div>
          <p className="text-[10px] text-warning-800">
            QR diperbarui otomatis setiap 5 detik setelah terhubung.
          </p>
        </div>
      )}

      {live?.last_error && !live.connected && (
        <div className="rounded-sm border border-danger bg-danger-50 px-2.5 py-2 text-[11px] text-danger-700">
          {live.last_error}
        </div>
      )}

      {notice && (
        <div className="rounded-sm border border-success bg-success-50 px-2.5 py-2 text-[11px] text-success-800">
          {notice}
        </div>
      )}

      {error && (
        <div className="rounded-sm border border-danger bg-danger-50 px-2.5 py-2 text-[11px] text-danger-700">
          {error}
        </div>
      )}

      {canManage && live?.runtime_override_allowed && (
        <>
          <div className="border-t border-divider mt-2 pt-2" />
          <form onSubmit={handleSaveConfig} className="space-y-2">
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              <div className="space-y-1">
                <label className="field-label">Jalur WhatsApp</label>
                <select
                  value={modeInput}
                  onChange={(e) => setModeInput(e.target.value as "mock" | "web_bridge" | "cloud")}
                  className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-2 py-1.5 text-[11px] text-foreground focus:border-primary transition-colors"
                >
                  <option value="web_bridge">WhatsApp Nyata (Web Bridge QR)</option>
                  <option value="mock">Simulasi Booth (Tanpa HP)</option>
                  <option value="cloud">Meta Cloud API (Resmi)</option>
                </select>
              </div>
              {modeInput === "web_bridge" && (
                <div className="space-y-1">
                  <label className="field-label">URL Publik Bridge (Tunnel HTTPS)</label>
                  <input
                    type="text"
                    placeholder="https://xxx.trycloudflare.com"
                    value={urlInput}
                    onChange={(e) => setUrlInput(e.target.value)}
                    className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-2 py-1.5 text-[11px] text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                </div>
              )}
            </div>

            {modeInput === "web_bridge" &&
              /(^|\/\/)(localhost|127\.0\.0\.1)(:|\/|$)/.test(urlInput.trim().toLowerCase()) && (
                <div className="rounded-sm border border-warning bg-warning-50 px-2 py-2 text-[11px] text-warning-800">
                  URL ini masih <strong>localhost</strong> &mdash; hanya bisa dijangkau backend di komputer
                  yang sama. Isilah <strong>URL Tunnel HTTPS publik</strong> (mis.
                  <code className="font-mono">https://…trycloudflare.com</code>) dari
                  <code className="font-mono">whatsapp_live.ps1</code>.
                </div>
              )}

            {modeInput === "web_bridge" && (
              <div className="space-y-1">
                <label className="field-label">
                  {live.has_bridge_secret
                    ? "Secret Bridge (X-Bridge-Secret &mdash; kosongkan jika tidak diubah)"
                    : "Secret Bridge (X-Bridge-Secret)"}
                </label>
                <input
                  type="password"
                  placeholder="Harus sama dengan BRIDGE_SECRET di skrip bridge"
                  value={secretInput}
                  onChange={(e) => setSecretInput(e.target.value)}
                  className="focus-ring w-full rounded-sm border border-divider bg-content1 pl-2 py-1.5 text-[11px] text-foreground placeholder-default-400 focus:border-primary transition-colors"
                />
              </div>
            )}

            <div className="flex items-center justify-between gap-1 pt-1">
              <p className="text-[10px] text-default-500">
                Webhook backend: <code className="font-mono">{live.webhook_path}</code>
              </p>
              <button
                type="submit"
                className="focus-ring inline-flex items-center justify-center rounded-sm border border-primary bg-primary px-2 py-1.5 text-[11px] font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                disabled={saving}
              >
                <Link2 className="h-3 w-3" />
                Simpan &amp; Hubungkan
              </button>
            </div>
          </form>
        </>
      )}
    </div>
  );
}
