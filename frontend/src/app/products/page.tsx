"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Button,
  Card,
  CardBody,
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

  // Catalog matching tester
  const [testQuery, setTestQuery] = useState("");
  const [testResult, setTestResult] = useState<ProductSearchResult | null>(null);
  const [testing, setTesting] = useState(false);

  // Product detail modal
  const [selected, setSelected] = useState<ProductRecord | null>(null);
  const [conversions, setConversions] = useState<UnitConversionRecord[]>([]);
  const [newAlias, setNewAlias] = useState("");
  const [aliasNotice, setAliasNotice] = useState<string | null>(null);
  const [savingAlias, setSavingAlias] = useState(false);

  // CSV Import modal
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
      setProductError(err instanceof ApiClientError ? err.message : "Failed to save product");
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
      setError(err instanceof ApiClientError ? err.message : "Failed to load product catalog");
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
          ? `Alias added, flagged as ambiguous with SKUs: ${res.ambiguous_with_skus.join(", ")}`
          : "Alias added cleanly to product.",
      );
      setNewAlias("");
      const updated = await api.listProducts(token, { search: selected.sku, limit: 10 });
      const refreshed = updated.items.find((p) => p.id === selected.id) ?? null;
      if (refreshed) setSelected(refreshed);
      await loadProducts();
    } catch (err) {
      setAliasNotice(err instanceof ApiClientError ? err.message : "Failed to add alias");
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
      setImportError(err instanceof ApiClientError ? err.message : "CSV import failed");
    } finally {
      setImporting(false);
    }
  };

  return (
    <AppShell
      title="Products Catalog"
      subtitle="Authoritative SKUs, aliases, and unit conversion rules used by deterministic matching"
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
                Create Product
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
                Import CSV
              </Button>
            </>
          )}
          <Button
            size="sm"
            variant="bordered"
            startContent={<RefreshCw className="h-3.5 w-3.5" />}
            onPress={loadProducts}
            isLoading={loading}
          >
            Refresh
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <Input
            value={search}
            onValueChange={setSearch}
            placeholder="Filter catalog by SKU or product name…"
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
              placeholder="Test customer term (e.g. minyak kuning)…"
              variant="bordered"
              size="sm"
              className="w-64"
            />
            <Button type="submit" size="sm" variant="flat" color="primary" isLoading={testing}>
              Test Match
            </Button>
          </form>
        </div>

        {testResult && (
          <Card shadow="sm" className="border border-primary-200 bg-primary-50/40">
            <CardBody className="space-y-2 p-4">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold text-slate-800">
                  Match Preview for &ldquo;{testResult.query}&rdquo;
                </p>
                {testResult.is_ambiguous ? (
                  <Chip size="sm" color="warning" variant="flat">
                    Ambiguous — Triggers Clarification
                  </Chip>
                ) : (
                  <Chip size="sm" color="success" variant="flat">
                    Unambiguous
                  </Chip>
                )}
              </div>
              {testResult.candidates.length === 0 ? (
                <p className="text-xs text-slate-500">No catalog match found.</p>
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
          <LoadingState message="Loading products…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadProducts} />
        ) : products.length === 0 ? (
          <EmptyState
            title="No products in catalog"
            description="Import products via CSV or refine your search filter."
          />
        ) : (
          <Table
            aria-label="Product catalog table"
            isStriped
            classNames={{
              wrapper: "border border-divider shadow-sm bg-content1 rounded-2xl",
              th: "bg-default-100/80 text-default-600 text-xs font-semibold",
            }}
          >
            <TableHeader>
              <TableColumn>SKU</TableColumn>
              <TableColumn>PRODUCT NAME</TableColumn>
              <TableColumn>UNITS</TableColumn>
              <TableColumn>ALIASES</TableColumn>
              <TableColumn>STATUS</TableColumn>
              <TableColumn align="end">ACTION</TableColumn>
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
                    Base: <strong>{prod.base_unit}</strong> &middot; Sell:{" "}
                    <strong>{prod.selling_unit}</strong>
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-wrap gap-1">
                      {prod.aliases.length === 0 ? (
                        <span className="text-xs text-slate-400">None</span>
                      ) : (
                        prod.aliases.slice(0, 3).map((a) => (
                          <Chip key={a.id} size="sm" variant="flat">
                            {a.alias}
                          </Chip>
                        ))
                      )}
                      {prod.aliases.length > 3 && (
                        <Chip size="sm" variant="bordered">
                          +{prod.aliases.length - 3}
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
                        Aliases &amp; Units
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
                    SKU: {selected.sku} &middot; Base: {selected.base_unit} &middot; Selling:{" "}
                    {selected.selling_unit}
                  </p>
                </div>
                <StatusBadge status={selected.status} />
              </ModalHeader>
              <ModalBody className="space-y-4">
                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Configured Aliases ({selected.aliases.length})
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {selected.aliases.length === 0 ? (
                      <p className="text-xs text-slate-500">No aliases registered yet.</p>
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
                        placeholder="Add informal alias (e.g. minyak kuning)…"
                        size="sm"
                        variant="bordered"
                      />
                      <Button
                        type="submit"
                        size="sm"
                        color="primary"
                        isLoading={savingAlias}
                        isDisabled={!newAlias.trim()}
                        startContent={<Plus className="h-3.5 w-3.5" />}
                      >
                        Add
                      </Button>
                    </form>
                  )}
                  {aliasNotice && (
                    <p className="text-xs text-slate-700 bg-slate-100 rounded-md px-3 py-2">
                      {aliasNotice}
                    </p>
                  )}
                </div>

                <Divider />

                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Unit Conversion Rules ({conversions.length})
                  </p>
                  {conversions.length === 0 ? (
                    <p className="text-xs text-slate-500">
                      No explicit unit conversion rules for this SKU.
                    </p>
                  ) : (
                    <div className="space-y-1.5">
                      {conversions.map((rule) => (
                        <div
                          key={rule.id}
                          className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs"
                        >
                          <span className="font-mono text-slate-800">
                            1 {rule.from_unit} = {formatQuantity(rule.factor)} {rule.to_unit}
                          </span>
                          <Chip size="sm" variant="flat">
                            {rule.product_id ? "Product-specific" : "Global"}
                          </Chip>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </ModalBody>
              <ModalFooter>
                <Button variant="light" onPress={() => setSelected(null)}>
                  Close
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
            Import Products CSV
          </ModalHeader>
          <ModalBody className="space-y-3">
            <p className="text-xs text-slate-600">
              Required columns: <code>sku</code>, <code>name</code>, <code>base_unit</code>,{" "}
              <code>selling_unit</code>, optional <code>brand</code>, <code>description</code>,{" "}
              <code>status</code>, <code>aliases</code>.
            </p>
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] ?? null)}
              className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-1.5 file:text-xs file:font-medium"
            />
            {importError && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-700">
                {importError}
              </div>
            )}
            {importResult && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1">
                <p>Created: {importResult.created}</p>
                <p>Rejected: {importResult.rejected}</p>
              </div>
            )}
          </ModalBody>
          <ModalFooter>
            <Button variant="light" onPress={() => setImportOpen(false)}>
              Close
            </Button>
            <Button
              color="primary"
              isDisabled={!csvFile}
              isLoading={importing}
              onPress={handleImport}
            >
              Upload &amp; Import
            </Button>
          </ModalFooter>
        </ModalContent>
      </Modal>

          {productError && (
            <div className="mb-3 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              {productError}
            </div>
          )}

          <Modal isOpen={productModalOpen} onClose={() => setProductModalOpen(false)} size="md">
            <ModalContent>
              <ModalHeader className="flex items-center justify-between">
                <div>
                  <p className="text-base font-semibold text-slate-900">
                    {productMode === "create" ? "Create Product" : "Edit Product"}
                  </p>
                  <p className="text-xs text-slate-500">
                    {productMode === "create"
                      ? "Add a new SKU to the authoritative catalog manually."
                      : "Update catalog product details."}
                  </p>
                </div>
              </ModalHeader>
              <ModalBody className="space-y-4 p-5">
                <form onSubmit={handleSaveProduct} className="space-y-4">
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="col-span-2 sm:col-span-1">
                      <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                        SKU
                      </label>
                      <Input
                        value={pcSku}
                        onValueChange={setPcSku}
                        placeholder="e.g. SKU-001"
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
                      Product Name
                    </label>
                    <Input
                      value={pcName}
                      onValueChange={setPcName}
                      placeholder="e.g. Minyak Goreng 1 Liter"
                      size="sm"
                      variant="bordered"
                    />
                  </div>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="col-span-2 sm:col-span-1">
                      <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                        Base Unit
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
                        Selling Unit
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
                      Brand
                    </label>
                    <Input
                      value={pcBrand}
                      onValueChange={setPcBrand}
                      placeholder="e.g. Bimoli"
                      size="sm"
                      variant="bordered"
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                      Description
                    </label>
                    <Input
                      value={pcDescription}
                      onValueChange={setPcDescription}
                      placeholder="Optional product description"
                      size="sm"
                      variant="bordered"
                    />
                  </div>
                </form>
              </ModalBody>
              <ModalFooter className="pt-4">
                <Button variant="light" onPress={() => setProductModalOpen(false)}>
                  Cancel
                </Button>
                <Button
                  type="submit"
                  color="primary"
                  isLoading={savingProduct}
                  isDisabled={savingProduct}
                  onPress={handleSaveProductSubmit}
                >
                  {productMode === "create" ? "Create Product" : "Save Changes"}
                </Button>
              </ModalFooter>
            </ModalContent>
          </Modal>
    </AppShell>
  );
}
