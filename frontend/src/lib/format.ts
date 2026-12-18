export function formatCurrency(
  amount: string | number | null | undefined,
  currency = "IDR",
): string {
  if (amount === null || amount === undefined || amount === "") {
    return "—";
  }
  const num = typeof amount === "number" ? amount : Number(amount);
  if (Number.isNaN(num)) {
    return String(amount);
  }
  if (currency === "IDR") {
    return `Rp${Math.round(num).toLocaleString("id-ID")}`;
  }
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(num);
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatRelativeTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const diffSec = Math.floor((Date.now() - d.getTime()) / 1000);
  if (diffSec < 60) return "baru saja";
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)} menit lalu`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)} jam lalu`;
  return `${Math.floor(diffSec / 86400)} hari lalu`;
}

export function formatQuantity(qty: string | number | null | undefined): string {
  if (qty === null || qty === undefined) return "—";
  const num = typeof qty === "number" ? qty : Number(qty);
  if (Number.isNaN(num)) return String(qty);
  return Number.isInteger(num) ? String(num) : num.toFixed(2).replace(/\.?0+$/, "");
}

export const HUMAN_STATUS_LABELS: Record<string, string> = {
  completed: "Selesai",
  valid: "Tervalidasi",
  confirmed: "Disetujui Pelanggan",
  approved: "Disetujui",
  active: "Aktif",
  inactive: "Nonaktif",
  delivered: "Terkirim",
  read: "Dibaca",
  sent: "Terkirim",
  open: "Ditangani AI",
  waiting_customer: "Menunggu Pelanggan",
  waiting_for_customer: "Menunggu Balasan Pelanggan",
  waiting_for_approval: "Butuh Persetujuan",
  pending: "Menunggu",
  requires_clarification: "Butuh Klarifikasi",
  partially_available: "Stok Terbatas",
  human_takeover: "Ditangani Admin",
  human_required: "Butuh Tinjauan Admin",
  blocked: "Tertahan",
  failed: "Gagal",
  invalid: "Perlu Diperbaiki",
  rejected: "Ditolak",
  requires_human_review: "Perlu Verifikasi Toko",
  source_unavailable: "Stok Sedang Dicek",
  uncertain: "Menunggu Konfirmasi Sistem",
  cancelled: "Dibatalkan",
  expired: "Kedaluwarsa",
  superseded: "Diganti Versi Baru",
  closed: "Selesai",
  draft: "Draf",
  received: "Diterima",
  available: "Tersedia",
  out_of_stock: "Stok Habis",
  stale: "Data Usang",
  unrecorded: "Belum Tercatat",
  agent: "Asisten AI",
  user: "Admin",
  customer: "Pelanggan",
  system: "Sistem",
};

export function formatHumanStatus(status: string): string {
  const key = status.trim().toLowerCase();
  return HUMAN_STATUS_LABELS[key] ?? humanizeSnakeCase(status);
}

export function humanizeSnakeCase(value: string): string {
  return value
    .replaceAll("_", " ")
    .replaceAll(".", " · ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}
