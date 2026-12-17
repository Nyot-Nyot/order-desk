"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { Printer } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatCurrency, formatDateTime } from "@/lib/format";
import type { Quotation } from "@/types/api";

function PrintQuotationContent() {
  const { token } = useAuth();
  const [quotation, setQuotation] = useState<Quotation | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [quotationId, setQuotationId] = useState<string | null>(null);

  const loadQuotation = useCallback(async (id: string) => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const qt = await api.getQuotation(token, id);
      setQuotation(qt);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat penawaran");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    if (quotationId) {
      void loadQuotation(quotationId);
    }
  }, [quotationId, loadQuotation]);

  const handlePrint = () => {
    window.print();
  };

  return (
    <AppShell
      title="Cetak Penawaran"
      subtitle="Salinan cetak ramah printer"
      actions={
        <button
          type="button"
          className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
          onClick={handlePrint}
          disabled={loading}
        >
          <Printer className="h-4 w-4" />
          Cetak
        </button>
      }
    >
      <style jsx>{`
        @media print {
          .no-print {
            display: none !important;
          }
          .printable {
            display: block !important;
          }
          body {
            background: #ffffff !important;
          }
        }
      `}</style>

      {error && <ErrorState message={error} onRetry={() => void loadQuotation(quotationId ?? "")} />}

      <div className="space-y-4 no-print">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-[11px] font-semibold text-default-400 uppercase tracking-wider">
              Cari penawaran
            </p>
            <input
              type="text"
              value={quotationId ?? ""}
              onChange={(e) => setQuotationId(e.target.value)}
              placeholder="ID Penawaran"
              className="focus-ring w-64 rounded-sm border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
              onKeyDown={(e) => {
                if (e.key === "Enter" && quotationId) {
                  void loadQuotation(quotationId);
                }
              }}
            />
          </div>
          <p className="text-xs text-default-500">
            Masukkan ID penawaran di atas untuk memuat dan mencetak detailnya.
          </p>
        </div>
      </div>

      {loading && quotation === null ? (
        <LoadingState message="Memuat penawaran…" />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void loadQuotation(quotationId ?? "")} />
      ) : quotation === null ? (
        <EmptyState
          title="Belum ada penawaran yang dipilih"
          description="Masukkan ID penawaran di atas untuk memuat dan mencetak detailnya."
        />
      ) : (
        <div className="printable max-w-2xl mx-auto">
          <div className="rounded-lg border border-divider bg-content1 p-6 sm:p-8">
            <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4 mb-6">
              <div>
                <h2 className="text-base font-semibold text-foreground">
                  Penawaran OrderDesk
                </h2>
                <p className="text-xs text-default-500">
                  Penawaran jual B2B &middot; {formatDateTime(quotation.created_at)}
                </p>
              </div>
              <div className="flex flex-col items-end sm:text-right gap-1">
                <span className="font-mono text-xs font-semibold text-default-600">
                  {quotation.quotation_number}
                </span>
                <span
                  className="text-[11px] font-semibold rounded-sm bg-primary-50 px-2 py-0.5 text-primary-700"
                >
                  v{quotation.version}
                </span>
                <StatusBadge status={quotation.status} />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 mb-6">
              <div>
                <p className="text-[11px] font-semibold text-default-400 uppercase tracking-wider">
                  Detail penawaran
                </p>
                <div className="space-y-1.5 text-sm">
                  <div className="flex justify-between">
                    <span className="text-default-600">ID Penawaran</span>
                    <span className="font-mono">{quotation.id}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-default-600">Versi</span>
                    <span>{quotation.version}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-default-600">Tugas pesanan</span>
                    <span className="font-mono">{quotation.order_task_id}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-default-600">Mata uang</span>
                    <span>{quotation.currency}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-default-600">Berlaku hingga</span>
                    <span>
                      {quotation.valid_until ? formatDateTime(quotation.valid_until) : "—"}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-default-600">Dikirim pada</span>
                    <span>{quotation.sent_at ? formatDateTime(quotation.sent_at) : "—"}</span>
                  </div>
                </div>
              </div>
              <div>
                <p className="text-[11px] font-semibold text-default-400 uppercase tracking-wider">
                  Pelanggan
                </p>
                <div className="space-y-1.5 text-sm">
                  <div className="flex justify-between">
                    <span className="text-default-600">ID pelanggan</span>
                    <span className="font-mono">{quotation.customer_id}</span>
                  </div>
                  {quotation.delivery_address && (
                    <div className="flex justify-between">
                      <span className="text-default-600">Alamat pengiriman</span>
                      <span className="max-w-xs break-words">{quotation.delivery_address}</span>
                    </div>
                  )}
                </div>
              </div>
            </div>

            <div className="overflow-hidden rounded-sm border border-divider mb-6">
              <table className="w-full text-sm text-left">
                <thead className="bg-default-50 text-default-500 text-xs font-semibold uppercase tracking-wider">
                  <tr>
                    <th className="px-4 py-3">No.</th>
                    <th className="px-4 py-3">Produk</th>
                    <th className="px-4 py-3 text-right">Jumlah</th>
                    <th className="px-4 py-3 text-right">Satuan</th>
                    <th className="px-4 py-3 text-right">Harga satuan</th>
                    <th className="px-4 py-3 text-right">Subtotal</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-divider">
                  {quotation.items_snapshot.map((item) => (
                    <tr key={String(item.line_number)}>
                      <td className="px-4 py-3 font-mono text-default-500">
                        {item.line_number}
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-foreground">
                          {item.product_name}
                        </div>
                        <div className="text-xs text-default-500">{item.sku}</div>
                      </td>
                      <td className="px-4 py-3 text-right font-mono tabular-nums">
                        {item.quantity}
                      </td>
                      <td className="px-4 py-3 text-right text-default-600">{item.unit}</td>
                      <td className="px-4 py-3 text-right font-mono text-foreground tabular-nums">
                        {formatCurrency(item.unit_price, quotation.currency)}
                      </td>
                      <td className="px-4 py-3 text-right font-mono font-semibold text-foreground tabular-nums">
                        {formatCurrency(item.subtotal_amount, quotation.currency)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex justify-end">
              <table className="text-sm">
                <tbody className="divide-y divide-divider">
                  <tr>
                    <td className="px-4 py-2 text-right w-64 text-default-600">Subtotal</td>
                    <td className="px-4 py-2 text-right font-mono font-semibold text-foreground tabular-nums">
                      {formatCurrency(quotation.subtotal_amount, quotation.currency)}
                    </td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2 text-right w-64 text-default-600">Diskon</td>
                    <td className="px-4 py-2 text-right font-mono text-foreground tabular-nums">
                      {formatCurrency(quotation.discount_amount, quotation.currency)}
                    </td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2 text-right w-64 text-default-600">Pajak</td>
                    <td className="px-4 py-2 text-right font-mono text-foreground tabular-nums">
                      {formatCurrency(quotation.tax_amount, quotation.currency)}
                    </td>
                  </tr>
                  <tr className="font-bold border-t border-divider pt-4">
                    <td className="px-4 py-2 text-right w-64 text-foreground">Total</td>
                    <td className="px-4 py-2 text-right font-mono font-semibold text-primary-700 tabular-nums">
                      {formatCurrency(quotation.total_amount, quotation.currency)}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            {quotation.confirmations.length > 0 && (
              <div className="mt-6 rounded-sm border border-divider bg-default-50 p-4">
                <p className="text-[11px] font-semibold text-default-400 uppercase tracking-wider mb-3">
                  Konfirmasi pelanggan
                </p>
                <div className="space-y-2">
                  {quotation.confirmations.map((c) => (
                    <div key={c.id} className="rounded-sm border border-divider p-2.5 text-xs">
                      <div className="flex justify-between text-default-700">
                        <span className="font-semibold">Keputusan</span>
                        <span className="capitalize">{c.decision}</span>
                      </div>
                      {c.raw_response && (
                        <div className="flex justify-between text-default-600">
                          <span>Respons mentah</span>
                          <span className="truncate max-w-xs">{c.raw_response}</span>
                        </div>
                      )}
                      {c.confirmed_at && (
                        <div className="flex justify-between text-default-600">
                          <span>Dikonfirmasi pada</span>
                          <span className="font-mono">{formatDateTime(c.confirmed_at)}</span>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
}

export default function PrintQuotationPage() {
  return (
    <Suspense fallback={<LoadingState message="Memuat penawaran…" />}>
      <PrintQuotationContent />
    </Suspense>
  );
}
