"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Pencil, Plus, RefreshCw, Search, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { hasPermission } from "@/lib/rbac";
import type {
  ProductImportResult,
  ProductRecord,
  ProductSearchResult,
  UnitConversionRecord,
} from "@/types/api";

export default function ProductsPage() {
  const { token, user } = useAuth();
  const canManage = hasPermission(user?.role, "manage_products");

  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [products, setProducts] = useState<ProductRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [testQuery, setTestQuery] = useState("");
  const [testResult, setTestResult] = useState<ProductSearchResult | null>(null);
  const [testing, setTesting] = useState(false);

  const [selected, setSelected] = useState<ProductRecord | null>(null);
  const [conversions, setConversions] = useState<UnitConversionRecord[]>([]);
  const [newAlias, setNewAlias] = useState("");
  const [aliasNotice, setAliasNotice] = useState<string | null>(null);
  const [savingAlias, setSavingAlias] = useState(false);

  const [importOpen, setImportOpen] = useState(false);
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<ProductImportResult | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  const [productModalOpen, setProductModalOpen] = useState(false);
  const [productMode, setProductMode] = useState<"create" | "edit">("create");
  const [editingProduct, setEditingProduct] = useState<ProductRecord | null>(null);
  const [savingProduct, setSavingProduct] = useState(false);
  const [productError, setProductError] = useState<string | null>(null);
  const [pcSku, setPcSku] = useState("");
  const [pcName, setPcName] = useState("");
  const [pcBrand, setPcBrand] = useState("");
  const [pcDescription, setPcDescription] = useState("");
  const [pcBaseUnit, setPcBaseUnit] = useState("");
  const [pcSellingUnit, setPcSellingUnit] = useState("");
  const [pcStatus, setPcStatus] = useState("active");

  const openCreateProduct = () => {
    setProductMode("create");
    setEditingProduct(null);
    setProductError(null);
    setPcSku("");
    setPcName("");
    setPcBrand("");
    setPcDescription("");
    setPcBaseUnit("");
    setPcSellingUnit("");
    setPcStatus("active");
    setProductModalOpen(true);
  };

  const openEditProduct = (prod: ProductRecord) => {
    setProductMode("edit");
    setEditingProduct(prod);
    setProductError(null);
    setPcSku(prod.sku);
    setPcName(prod.name);
    setPcBrand(prod.brand ?? "");
    setPcDescription(prod.description ?? "");
    setPcBaseUnit(prod.base_unit);
    setPcSellingUnit(prod.selling_unit);
    setPcStatus(prod.status);
    setProductModalOpen(true);
  };

  const openDetail = async (product: ProductRecord) => {
    setSelected(product);
    setAliasNotice(null);
    setNewAlias("");
    if (!token) return;
    try {
      const rules = await api.listUnitConversions(token, product.sku);
      setConversions(rules);
    } catch {
      setConversions([]);
    }
  };

  const handleTestSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !testQuery.trim()) return;
    setTesting(true);
    try {
      const res = await api.searchProducts(token, testQuery.trim());
      setTestResult(res);
    } catch {
      setTestResult(null);
    } finally {
      setTesting(false);
    }
  };

  const handleSaveProductSubmit = async () => {
    if (!token) return;
    setSavingProduct(true);
    setProductError(null);
    try {
      if (productMode === "create") {
        await api.createProduct(token, {
          sku: pcSku.trim(),
          name: pcName.trim(),
          brand: pcBrand.trim() || undefined,
          description: pcDescription.trim() || undefined,
          base_unit: pcBaseUnit.trim(),
          selling_unit: pcSellingUnit.trim(),
          status: pcStatus,
        });
      } else if (editingProduct) {
        await api.updateProduct(token, editingProduct.id, {
          name: pcName.trim() || undefined,
          brand: pcBrand.trim() || undefined,
          description: pcDescription.trim() || undefined,
          base_unit: pcBaseUnit.trim() || undefined,
          selling_unit: pcSellingUnit.trim() || undefined,
          status: pcStatus,
        });
      }
      setProductModalOpen(false);
      await loadProducts();
    } catch (err) {
      setProductError(err instanceof ApiClientError ? err.message : "Gagal menyimpan produk");
    } finally {
      setSavingProduct(false);
    }
  };

  const handleSaveProduct = (e: React.FormEvent) => {
    e.preventDefault();
    void handleSaveProductSubmit();
  };

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search.trim()), 250);
    return () => clearTimeout(t);
  }, [search]);

  const loadProducts = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.listProducts(token, {
        search: debouncedSearch || undefined,
        limit: 200,
      });
      setProducts(res.items);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat daftar produk");
    } finally {
      setLoading(false);
    }
  }, [token, debouncedSearch]);

  useEffect(() => {
    void loadProducts();
  }, [loadProducts]);

  const handleAddAlias = async () => {
    if (!token || !selected || !newAlias.trim()) return;
    setSavingAlias(true);
    setAliasNotice(null);
    try {
      await api.addProductAlias(token, selected.id, newAlias.trim());
      setNewAlias("");
      const updated = await api.listProducts(token, { search: selected.sku, limit: 10 });
      const refreshed = updated.items.find((p) => p.id === selected.id) ?? null;
      if (refreshed) setSelected(refreshed);
      await loadProducts();
    } catch (err) {
      setAliasNotice(err instanceof ApiClientError ? err.message : "Gagal menambah alias");
    } finally {
      setSavingAlias(false);
    }
  };

  const handleImport = async () => {
    if (!token || !csvFile) return;
    setImporting(true);
    setImportError(null);
    try {
      const res = await api.importProductsCsv(token, csvFile);
      setImportResult(res);
      await loadProducts();
    } catch (err) {
      setImportError(err instanceof ApiClientError ? err.message : "Impor CSV gagal");
    } finally {
      setImporting(false);
    }
  };

  return (
    <AppShell
      title="Katalog Produk"
      subtitle="Produk, SKU, alias, dan satuan yang tersedia untuk order pelanggan"
      actions={
        <div className="flex items-center gap-2">
          {canManage && (
            <>
              <button
                type="button"
                className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors"
                onClick={openCreateProduct}
              >
                <Plus className="h-3.5 w-3.5" />
                Tambah Produk
              </button>
              <button
                type="button"
                className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors"
                onClick={() => {
                  setImportResult(null);
                  setImportError(null);
                  setCsvFile(null);
                  setImportOpen(true);
                }}
              >
                <Upload className="h-3.5 w-3.5" />
                Impor CSV
              </button>
            </>
          )}
          <button
            type="button"
            className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
            onClick={loadProducts}
            disabled={loading}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Muat Ulang
          </button>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="relative w-full max-w-sm">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-default-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Cari nama produk, SKU, atau alias…"
            className="focus-ring w-full rounded-md border border-divider bg-content1 pl-10 pr-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
            aria-label="Cari produk"
          />
        </div>

        <form onSubmit={handleTestSearch} className="flex flex-wrap items-end gap-2">
          <div className="space-y-1">
            <label htmlFor="uji-kata-kunci" className="field-label">
              Uji kata kunci pelanggan
            </label>
            <input
              id="uji-kata-kunci"
              type="text"
              value={testQuery}
              onChange={(e) => setTestQuery(e.target.value)}
              placeholder="Contoh: minyak kuning"
              className="focus-ring w-64 rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
            />
          </div>
          <button
            type="submit"
            className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
            disabled={testing || !testQuery.trim()}
          >
            {testing ? "Menguji…" : "Uji Coba"}
          </button>
        </form>

        {testResult && (
          <div className="rounded-md border border-divider bg-content1 p-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-semibold text-foreground">
                Pratinjau cocok untuk &ldquo;{testResult.query}&rdquo;
              </p>
              <span
                className={`inline-flex items-center rounded-sm border px-2 py-0.5 text-[10px] font-semibold ${
                  testResult.is_ambiguous
                    ? "border-warning bg-warning-50 text-warning-700"
                    : "border-success bg-success-50 text-success-700"
                }`}
              >
                {testResult.is_ambiguous ? "Netra — Memicu Klarifikasi" : "Tidak Netra"}
              </span>
            </div>
            {testResult.candidates.length === 0 ? (
              <p className="text-xs text-default-500">Tidak ada produk yang cocok.</p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {testResult.candidates.map((c) => (
                  <span
                    key={c.product.id}
                    className="inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-[11px] font-medium text-default-600"
                  >
                    {c.product.sku}: {c.product.name} ({c.match_type}, {c.score.toFixed(2)})
                  </span>
                ))}
              </div>
            )}
          </div>
        )}

        {loading && products.length === 0 ? (
          <LoadingState message="Memuat katalog produk…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadProducts} />
        ) : products.length === 0 ? (
          <EmptyState
            title="Belum ada produk"
            description="Produk baru akan muncul di sini setelah diimpor atau ditambahkan secara manual."
          />
        ) : (
          <div className="rounded-md border border-divider bg-content1 overflow-hidden">
            <table className="data-table">
              <thead>
                <tr>
                  <th>SKU / Nama</th>
                  <th className="w-24">Merek</th>
                  <th className="w-24 text-right">Satuan Jual</th>
                  <th className="w-24 text-right">Alias</th>
                  <th className="w-20">Status</th>
                  <th className="w-40 text-right">Aksi</th>
                </tr>
              </thead>
              <tbody>
                {products.map((prod) => (
                  <tr key={prod.id} className="group">
                    <td className="min-w-0">
                      <div>
                        <Link
                          href={`/products/${prod.id}`}
                          onClick={(e) => {
                            e.preventDefault();
                            void openDetail(prod);
                          }}
                          className="text-sm font-semibold text-foreground hover:underline"
                        >
                          {prod.name}
                        </Link>
                        <span className="font-mono text-[11px] text-default-500 block">
                          {prod.sku}
                        </span>
                      </div>
                    </td>
                    <td className="text-xs text-default-600">
                      {prod.brand ?? "—"}
                    </td>
                    <td className="text-sm text-default-600 text-right tabular-nums">
                      {prod.selling_unit}
                    </td>
                    <td className="max-w-xs truncate">
                      {prod.aliases.length === 0 ? (
                        <span className="text-xs text-default-400">Tidak ada</span>
                      ) : (
                        <>
                          {prod.aliases.slice(0, 3).map((a) => (
                            <span key={a.id} className="inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-1.5 py-0.5 text-[10px] font-medium text-default-600">
                              {a.alias}
                            </span>
                          ))}
                          {prod.aliases.length > 3 && (
                            <span className="inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-1.5 py-0.5 text-[10px] font-medium text-default-600">
                              +{prod.aliases.length - 3} lainnya
                            </span>
                          )}
                        </>
                      )}
                    </td>
                    <td>
                      <StatusBadge status={prod.status} />
                    </td>
                    <td className="text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          type="button"
                          className="focus-ring rounded-sm border border-divider bg-content1 px-2 py-1 text-[11px] font-medium text-default-600 hover:bg-default-50 hover:text-primary transition-colors"
                          onClick={() => void openDetail(prod)}
                        >
                          Alias &amp; Satuan
                        </button>
                        {canManage && (
                          <button
                            type="button"
                            className="focus-ring inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-[11px] font-medium text-default-600 hover:bg-default-50 hover:text-primary transition-colors"
                            onClick={() => openEditProduct(prod)}
                            aria-label="Edit produk"
                          >
                            <Pencil className="h-3 w-3" />
                            Edit
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {selected && (
          <div className="rounded-md border border-divider bg-content1 p-4">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold text-foreground">
                Detail Produk: {selected.name}
              </h2>
              <button
                type="button"
                className="focus-ring rounded-sm border border-divider bg-content1 p-1.5 text-default-400 hover:bg-default-50 transition-colors"
                onClick={() => setSelected(null)}
                aria-label="Tutup detail"
              >
                <span className="sr-only">Tutup</span>
                <span className="block h-6 w-6" dangerouslySetInnerHTML={{ __html: '&times;' }} />
              </button>
            </div>
            <div className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
              <div>
                <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                  SKU
                </p>
                <p className="font-mono text-sm text-foreground">{selected.sku}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                  Nama
                </p>
                <p className="text-sm text-foreground">{selected.name}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                  Merek
                </p>
                <p className="text-sm text-default-600">{selected.brand ?? "—"}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                  Satuan Dasar
                </p>
                <p className="text-sm text-foreground">{selected.base_unit}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                  Satuan Jual
                </p>
                <p className="text-sm text-foreground">{selected.selling_unit}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                  Status
                </p>
                <StatusBadge status={selected.status} />
              </div>
              {selected.description && (
                <div className="col-span-2">
                  <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                    Deskripsi
                  </p>
                  <p className="text-sm text-default-600 break-words">
                    {selected.description}
                  </p>
                </div>
              )}
            </div>

            <div className="mt-4 border-t border-divider pt-4 space-y-3">
              <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                Alias Produk
              </p>
              {selected.aliases.length === 0 ? (
                <p className="text-xs text-default-500">Belum ada alias. Tambahkan kata lain yang dipakai pelanggan untuk produk ini.</p>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {selected.aliases.map((a) => (
                    <span
                      key={a.id}
                      className="inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-1 text-[11px] font-medium text-default-600"
                    >
                      {a.alias}
                    </span>
                  ))}
                </div>
              )}
              {canManage && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void handleAddAlias();
                  }}
                  className="flex flex-wrap items-end gap-2"
                >
                  <div className="space-y-1">
                    <label htmlFor="alias-baru" className="field-label">
                      Alias baru
                    </label>
                    <input
                      id="alias-baru"
                      type="text"
                      value={newAlias}
                      onChange={(e) => setNewAlias(e.target.value)}
                      placeholder="Contoh: minyak kuning"
                      className="focus-ring w-56 rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                    />
                  </div>
                  <button
                    type="submit"
                    className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                    disabled={savingAlias || !newAlias.trim()}
                  >
                    {savingAlias ? "Menyimpan…" : "Tambah Alias"}
                  </button>
                </form>
              )}
              {aliasNotice && (
                <div className="rounded-sm border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
                  {aliasNotice}
                </div>
              )}
            </div>

            {conversions.length > 0 && (
              <div className="mt-4 border-t border-divider pt-4">
                <p className="text-[11px] font-semibold text-default-500 uppercase tracking-wider">
                  Konversi Satuan
                </p>
                <table className="data-table mt-2">
                  <thead>
                    <tr>
                      <th className="text-left">Dari</th>
                      <th className="text-right">Ke</th>
                      <th className="text-right">Faktor</th>
                    </tr>
                  </thead>
                  <tbody>
                    {conversions.map((conv) => (
                      <tr key={conv.id}>
                        <td className="text-xs text-default-600">{conv.from_unit}</td>
                        <td className="text-right font-mono text-xs text-default-600">{conv.to_unit}</td>
                        <td className="text-right font-mono text-xs text-foreground tabular-nums">
                          {conv.factor}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>

      <div
        id="product-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="product-modal-title"
        className={`fixed inset-0 z-50 flex items-center justify-center ${productModalOpen ? "block" : "hidden"}`}
      >
        <div className="fixed inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setProductModalOpen(false)} />
        <div className="relative mx-4 w-full max-w-lg max-h-[90vh] overflow-y-auto">
          <div className="rounded-md border border-divider bg-content1 p-6 shadow-lg">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 id="product-modal-title" className="text-base font-semibold text-foreground">
                  {productMode === "create" ? "Tambah Produk" : "Edit Produk"}
                </h3>
                <p className="text-[11px] text-default-500">
                  {productMode === "create"
                    ? "Tambahkan produk baru ke katalog."
                    : "Perbarui detail produk yang ada. SKU tidak dapat diubah."}
                </p>
              </div>
              <button
                type="button"
                className="focus-ring rounded-md border border-divider bg-content1 p-2 text-default-400 hover:bg-default-50 hover:text-default-600 transition-colors"
                onClick={() => setProductModalOpen(false)}
                aria-label="Tutup modal"
              >
                <span className="sr-only">Tutup</span>
                <span className="block h-6 w-6" dangerouslySetInnerHTML={{ __html: "&times;" }} />
              </button>
            </div>
            <form id="product-form" onSubmit={handleSaveProduct} className="space-y-3">
              <div className="space-y-1">
                <label htmlFor="pc-sku" className="field-label">SKU</label>
                <input
                  id="pc-sku"
                  type="text"
                  value={pcSku}
                  onChange={(e) => setPcSku(e.target.value)}
                  placeholder="Contoh: BRG-001"
                  disabled={productMode === "edit"}
                  className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors disabled:opacity-50"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="pc-name" className="field-label">Nama Produk</label>
                <input
                  id="pc-name"
                  type="text"
                  value={pcName}
                  onChange={(e) => setPcName(e.target.value)}
                  placeholder="Contoh: Beras Premium 5 kg"
                  className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                />
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <label htmlFor="pc-brand" className="field-label">Merek (opsional)</label>
                  <input
                    id="pc-brand"
                    type="text"
                    value={pcBrand}
                    onChange={(e) => setPcBrand(e.target.value)}
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="pc-status" className="field-label">Status</label>
                  <select
                    id="pc-status"
                    value={pcStatus}
                    onChange={(e) => setPcStatus(e.target.value)}
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground focus:border-primary transition-colors"
                  >
                    <option value="active">Aktif</option>
                    <option value="inactive">Nonaktif</option>
                  </select>
                </div>
                <div className="space-y-1">
                  <label htmlFor="pc-base-unit" className="field-label">Satuan Dasar</label>
                  <input
                    id="pc-base-unit"
                    type="text"
                    value={pcBaseUnit}
                    onChange={(e) => setPcBaseUnit(e.target.value)}
                    placeholder="Contoh: pcs"
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="pc-selling-unit" className="field-label">Satuan Jual</label>
                  <input
                    id="pc-selling-unit"
                    type="text"
                    value={pcSellingUnit}
                    onChange={(e) => setPcSellingUnit(e.target.value)}
                    placeholder="Contoh: dus"
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                </div>
              </div>
              <div className="space-y-1">
                <label htmlFor="pc-desc" className="field-label">Deskripsi (opsional)</label>
                <input
                  id="pc-desc"
                  type="text"
                  value={pcDescription}
                  onChange={(e) => setPcDescription(e.target.value)}
                  className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                />
              </div>
              {productError && (
                <div className="rounded-sm border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
                  {productError}
                </div>
              )}
            </form>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                className="focus-ring inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                onClick={() => setProductModalOpen(false)}
              >
                Batal
              </button>
              <button
                type="submit"
                form="product-form"
                className="focus-ring inline-flex items-center justify-center rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                disabled={savingProduct}
              >
                {savingProduct ? "Menyimpan…" : "Simpan Produk"}
              </button>
            </div>
          </div>
        </div>
      </div>

      <div
        id="product-import-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="product-import-title"
        className={`fixed inset-0 z-50 flex items-center justify-center ${importOpen ? "block" : "hidden"}`}
      >
        <div className="fixed inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setImportOpen(false)} />
        <div className="relative mx-4 w-full max-w-md">
          <div className="rounded-md border border-divider bg-content1 p-6 shadow-lg">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 id="product-import-title" className="text-base font-semibold text-foreground">
                  Impor Produk dari CSV
                </h3>
                <p className="text-[11px] text-default-500">
                  Kolom: sku, name, brand, description, base_unit, selling_unit, status.
                </p>
              </div>
              <button
                type="button"
                className="focus-ring rounded-md border border-divider bg-content1 p-2 text-default-400 hover:bg-default-50 hover:text-default-600 transition-colors"
                onClick={() => setImportOpen(false)}
                aria-label="Tutup modal"
              >
                <span className="sr-only">Tutup</span>
                <span className="block h-6 w-6" dangerouslySetInnerHTML={{ __html: "&times;" }} />
              </button>
            </div>
            <div className="space-y-3">
              <div className="space-y-1">
                <label htmlFor="product-csv" className="field-label">File CSV</label>
                <input
                  id="product-csv"
                  type="file"
                  accept=".csv"
                  onChange={(e) => {
                    if (e.target.files?.[0]) setCsvFile(e.target.files[0]);
                  }}
                  className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground focus:border-primary transition-colors"
                />
              </div>
              {importError && (
                <div className="rounded-sm border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
                  {importError}
                </div>
              )}
              {importResult && (
                <div className="rounded-sm border border-success bg-success-50 px-3 py-2 text-xs text-success-800" role="status">
                  Impor selesai: {importResult.created} berhasil dibuat, {importResult.rejected} ditolak.
                </div>
              )}
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                className="focus-ring inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                onClick={() => setImportOpen(false)}
              >
                Batal
              </button>
              <button
                type="button"
                className="focus-ring inline-flex items-center justify-center rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                onClick={() => void handleImport()}
                disabled={importing || !csvFile}
              >
                {importing ? "Mengimpor…" : "Impor CSV"}
              </button>
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
