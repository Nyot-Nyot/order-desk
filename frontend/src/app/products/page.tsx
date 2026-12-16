"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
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
  Table,
  TableBody,
  TableCell,
  TableColumn,
  TableHeader,
  TableRow,
} from "@heroui/react";
import { Plus, RefreshCw, Search, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatQuantity } from "@/lib/format";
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
      setError(err instanceof ApiClientError ? err.message : "Gagal memuat katalog produk");
    } finally {
      setLoading(false);
    }
  }, [token, debouncedSearch]);

  useEffect(() => {
    void loadProducts();
  }, [loadProducts]);

  const runSearchTest = async (e: React.FormEvent) => {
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

  const handleAddAlias = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !selected || !newAlias.trim()) return;
    setSavingAlias(true);
    setAliasNotice(null);
    try {
      const res = await api.addProductAlias(token, selected.id, newAlias.trim());
      setAliasNotice(
        res.is_ambiguous
          ? `Alias ditambahi, ditandai ambigu dengan SKU: ${res.ambiguous_with_skus.join(", ")}`
          : "Alias ditambahi ke produk.",
      );
      setNewAlias("");
      const updated = await api.listProducts(token, { search: selected.sku, limit: 10 });
      const refreshed = updated.items.find((p) => p.id === selected.id) ?? null;
      if (refreshed) setSelected(refreshed);
      await loadProducts();
    } catch (err) {
      setAliasError(err instanceof ApiClientError ? err.message : "Gagal menambah alias");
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
      setImportError(err instanceof ApiClientError ? err.message : "Gagal mengimpor CSV");
    } finally {
      setImporting(false);
    }
  };

  return (
    <AppShell
      title="Katalog Produk"
      subtitle="Daftar barang, nama alias yang sering disebut pelanggan, dan aturan satuan kemasan"
      actions={
        <div className="flex items-center gap-2">
          {canManage && (
            <>
              <Button
                size="sm"
                color="primary"
                variant="flat"
                startContent={<Plus className="h-3.5 w-3.5" />}
                onPress={openCreateProduct}
              >
                Tambah Produk
              </Button>
              <Button
                size="sm"
                color="primary"
                variant="flat"
                startContent={<Upload className="h-3.5 w-3.5" />}
                onPress={() => {
                  setImportResult(null);
                  setImportError(null);
                  setCsvFile(null);
                  setImportOpen(true);
                }}
              >
                Impor CSV
              </Button>
            </>
          )}
          <Button
            size="sm"
            variant="bordered"
            startContent={<RefreshCw className="h-4 w-4" />}
            onPress={loadProducts}
            isLoading={loading}
          >
            Muat Ulang
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <Input
            value={search}
            onValueChange={setSearch}
            placeholder="Cari nama produk atau kode…"
            variant="bordered"
            size="sm"
            className="max-w-sm"
            startContent={<Search className="h-4 w-4 text-slate-400" />}
            isClearable
            onClear={() => setSearch("")}
          />

          <form onSubmit={runSearchTest} className="flex items-center gap-2">
            <Input
              value={testQuery}
              onValueChange={setTestQuery}
              placeholder="Uji kata kunci (contoh: minyak kuning)…"
              variant="bordered"
              size="sm"
              className="w-64"
            />
            <Button type="submit" size="sm" variant="flat" color="primary" isLoading={testing}>
              Uji Coba
            </Button>
          </form>
        </div>

        {testResult && (
          <Card className="border border-divider bg-content1 rounded-md">
            <CardBody className="space-y-2 p-4">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold text-slate-900">
                  Pratinjau cocok untuk &ldquo;{testResult.query}&rdquo;
                </p>
                {testResult.is_ambiguous ? (
                  <Chip size="sm" color="warning" variant="flat">
                    Netra — Memicu Klarifikasi
                  </Chip>
                ) : (
                  <Chip size="sm" color="success" variant="flat">
                    Tidak Netra
                  </Chip>
                )}
              </div>
              {testResult.candidates.length === 0 ? (
                <p className="text-xs text-slate-500">Tidak ada catalog yang cocok.</p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {testResult.candidates.map((c) => (
                    <Chip key={c.product.id} size="sm" variant="bordered">
                      {c.product.sku}: {c.product.name} ({c.match_type}, {c.score.toFixed(2)})
                    </Chip>
                  ))}
                </div>
              )}
            </CardBody>
          </Card>
        )}

        {loading && products.length === 0 ? (
          <LoadingState message="Memuat katalog produk…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadProducts} />
        ) : products.length === 0 ? (
          <EmptyState
            title="Tidak ada produk di katalog"
            description="Impor produk via CSV atau sesuaikan kueri pencarian."
          />
        ) : (
          <Table
            aria-label="Tabel katalog produk"
            isStriped
            classNames={{
              wrapper: "border border-divider bg-content1 rounded-md",
              th: "bg-default-50 text-default-500 text-xs font-semibold",
            }}
          >
            <TableHeader>
              <TableColumn>SKU</TableColumn>
              <TableColumn>Nama Produk</TableColumn>
              <TableColumn>Satuan</TableColumn>
              <TableColumn>Alias</TableColumn>
              <TableColumn>Status</TableColumn>
              <TableColumn align="end">Aksi</TableColumn>
            </TableHeader>
            <TableBody>
              {products.map((prod) => (
                <TableRow key={prod.id}>
                  <TableCell className="font-mono text-xs font-semibold text-slate-900">
                    {prod.sku}
                  </TableCell>
                  <TableCell>
                    <div>
                      <p className="text-sm font-medium text-slate-900">{prod.name}</p>
                      {prod.brand && <p className="text-xs text-slate-500">{prod.brand}</p>}
                    </div>
                  </TableCell>
                  <TableCell className="text-xs text-slate-600">
                    Dasar: <strong>{prod.base_unit}</strong> &middot; Jual:{" "}
                    <strong>{prod.selling_unit}</strong>
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-wrap gap-1">
                      {prod.aliases.length === 0 ? (
                        <span className="text-xs text-slate-400">Tidak ada</span>
                      ) : (
                        prod.aliases.slice(0, 3).map((a) => (
                          <Chip key={a.id} size="sm" variant="flat">
                            {a.alias}
                          </Chip>
                        ))}
                      {prod.aliases.length > 3 && (
                        <Chip size="sm" variant="bordered">
                          +{prod.aliases.length - 3} lainnya
                        </Chip>
                      )}
                    </div>
                  </TableCell>
                  <TableCell>
                    <StatusBadge status={prod.status} />
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-1">
                      <Button size="sm" variant="light" color="primary" onPress={() => openDetail(prod)}>
                        Alias &amp; Satuan
                      </Button>
                      {canManage && (
                        <Button size="sm" variant="light" color="primary" onPress={() => openEditProduct(prod)}>
                          Edit
                        </Button>
                      )}
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </div>

      {/* Product Detail Modal */}
      <Modal isOpen={selected !== null} onClose={() => setSelected(null)} size="lg">
        <ModalContent>
          {selected && (
            <>
              <ModalHeader className="flex items-center justify-between">
                <div>
                  <p className="text-base font-semibold text-slate-900">{selected.name}</p>
                  <p className="font-mono text-xs text-slate-500">
                    SKU: {selected.sku} &middot; Dasar: {selected.base_unit} &middot; Jual:{" "}
                    {selected.selling_unit}
                  </p>
                </div>
                <StatusBadge status={selected.status} />
              </ModalHeader>
              <ModalBody className="space-y-4 p-4">
                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Alias Terkonfigurasi ({selected.aliases.length})
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {selected.aliases.length === 0 ? (
                      <p className="text-xs text-slate-500">Belum ada alias terdaftar.</p>
                    ) : (
                      selected.aliases.map((a) => (
                        <Chip key={a.id} size="sm" variant="flat" color="primary">
                          {a.alias}
                        </Chip>
                      ))
                    )}
                  </div>
                  {canManage && (
                    <form onSubmit={handleAddAlias} className="flex items-center gap-2 pt-2">
                      <Input
                        value={newAlias}
                        onValueChange={setNewAlias}
                        placeholder="Tambah alias informal (contoh: minyak kuning)…"
                        size="sm"
                        variant="bordered"
                      />
                      <Button
                        type="submit"
                        size="sm"
                        color="primary"
                        isLoading={savingAlias}
                        isDisabled={!newAlias.trim()}
                        startContent={<Plus className="h-3 w-3" />}
                      >
                        Tambah
                      </Button>
                    </form>
                  )}
                  {aliasNotice && (
                    <p className="text-xs text-slate-800 bg-default-100 rounded-md px-3 py-2">
                      {aliasNotice}
                    </p>
                  )}
                </div>

                <Divider />

                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Aturan Konversi Satuan ({conversions.length})
                  </p>
                  {conversions.length === 0 ? (
                    <p className="text-xs text-slate-500">
                      Tidak ada aturan konversi satuan untuk SKU ini.
                    </p>
                  ) : (
                    <div className="space-y-1.5">
                      {conversions.map((rule) => (
                        <div
                          key={rule.id}
                          className="flex items-center justify-between rounded-lg border border-divider px-3 py-2 text-xs"
                        >
                          <span className="font-mono text-slate-800">
                            1 {rule.from_unit} = {formatQuantity(rule.factor)} {rule.to_unit}
                          </span>
                          <Chip size="sm" variant="flat">
                            {rule.product_id ? "Spesifik Produk" : "Global"}
                          </Chip>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </ModalBody>
              <ModalFooter>
                <Button variant="light" onPress={() => setSelected(null)}>
                  Tutup
                </Button>
              </ModalFooter>
            </>
          )}
        </ModalContent>
      </Modal>

      {/* CSV Import Modal */}
      <Modal isOpen={importOpen} onClose={() => setImportOpen(false)} size="md">
        <ModalContent>
          <ModalHeader className="text-base font-semibold text-slate-900">
            Impor CSV Produk
          </ModalHeader>
          <ModalBody className="space-y-3">
            <p className="text-xs text-slate-600">
              Kolom yang diperlukan: <code>sku</code>, <code>name</code>, <code>base_unit</code>,{" "}
              <code>selling_unit</code>, optional <code>brand</code>, <code>description</code>,{" "}
              <code>status</code>, <code>aliases</code>.
            </p>
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] ?? null)}
              className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-default-100 file:px-3 file:py-1.5 file:text-xs file:font-medium"
            />
            {importError && (
              <div className="rounded-lg border border-divider bg-content1 p-2.5 text-xs text-default-500">
                {importError}
              </div>
            )}
            {importResult && (
              <div className="rounded-lg border border-divider bg-default-50 p-3 text-xs space-y-1">
                <p>Dibuat: {importResult.created}</p>
                <p>Ditolak: {importResult.rejected}</p>
              </div>
            )}
          </ModalBody>
          <ModalFooter>
            <Button variant="light" onPress={() => setImportOpen(false)}>
              Tutup
            </Button>
            <Button
              color="primary"
              isDisabled={!csvFile}
              isLoading={importing}
              onPress={handleImport}
            >
              Unggah &amp; Impor
            </Button>
          </ModalFooter>
        </ModalContent>
      </Modal>

      {productError && (
        <div className="mb-3 rounded-lg border border-divider bg-content1 p-3 text-xs text-default-500">
          {productError}
        </div>
      )}

      <Modal isOpen={productModalOpen} onClose={() => setProductModalOpen(false)} size="lg">
        <ModalContent>
          <ModalHeader className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                {productMode === "create" ? "Buat Produk" : "Edit Produk"}
              </p>
              <p className="text-xs text-slate-500">
                {productMode === "create"
                  ? "Tambah SKU baru ke katalog secara manual."
                  : "Perbarui detail katalog produk."}
              </p>
            </div>
          </ModalHeader>
          <ModalBody className="space-y-4 p-4">
            <form onSubmit={handleSaveProduct} className="space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="col-span-2 sm:col-span-1">
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                    SKU
                  </label>
                  <Input
                    value={pcSku}
                    onValueChange={setPcSku}
                    placeholder="Contoh: SKU-001"
                    size="sm"
                    variant="bordered"
                    disabled={productMode === "edit"}
                  />
                </div>
                <div className="col-span-2 sm:col-span-1">
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                    Status
                  </label>
                  <Input
                    value={pcStatus}
                    onValueChange={setPcStatus}
                    placeholder="active"
                    size="sm"
                    variant="bordered"
                  />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                  Nama Produk
                </label>
                <Input
                  value={pcName}
                  onValueChange={setPcName}
                  placeholder="Contoh: Minyak Goreng 1 Liter"
                  size="sm"
                  variant="bordered"
                />
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="col-span-2 sm:col-span-1">
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                    Satuan Dasar
                  </label>
                  <Input
                    value={pcBaseUnit}
                    onValueChange={setPcBaseUnit}
                    placeholder="pcs"
                    size="sm"
                    variant="bordered"
                  />
                </div>
                <div className="col-span-2 sm:col-span-1">
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                    Satuan Jual
                  </label>
                  <Input
                    value={pcSellingUnit}
                    onValueChange={setPcSellingUnit}
                    placeholder="box"
                    size="sm"
                    variant="bordered"
                  />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                  Merek
                </label>
                <Input
                  value={pcBrand}
                  onValueChange={setPcBrand}
                  placeholder="Contoh: Bimoli"
                  size="sm"
                  variant="bordered"
                />
              </div>
              <div className="space-y-2">
                <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                  Deskripsi
                </label>
                <Input
                  value={pcDescription}
                  onValueChange={setPcDescription}
                  placeholder="Deskripsi produk (opsional)"
                  size="sm"
                  variant="bordered"
                />
              </div>
            </form>
          </ModalBody>
          <ModalFooter className="pt-4">
            <Button variant="light" onPress={() => setProductModalOpen(false)}>
              Batal
            </Button>
            <Button
              type="submit"
              color="primary"
              isLoading={savingProduct}
              isDisabled={savingProduct}
              onPress={handleSaveProductSubmit}
            >
              {productMode === "create" ? "Buat Produk" : "Simpan Perubahan"}
            </Button>
          </ModalFooter>
        </ModalContent>
      </Modal>
    </AppShell>
  );
}
