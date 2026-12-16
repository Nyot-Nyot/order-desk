"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import {
  Button,
  Card,
  CardBody,
  CardHeader,
  Chip,
  Input,
  Modal,
  ModalBody,
  ModalContent,
  ModalFooter,
  ModalHeader,
  Select,
  SelectItem,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableColumn,
  TableHeader,
  TableRow,
} from "@heroui/react";
import { CheckCircle2, Edit, Plus, RefreshCw, Shield, Sliders, Trash2, XCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { WhatsAppLivePanel } from "@/components/WhatsAppLivePanel";
import { api, API_BASE_URL, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { hasPermission, type Permission } from "@/lib/rbac";
import type {
  AutomationPolicyOut,
  UpdateAutomationPolicyRequest,
  UserOut,
} from "@/types/api";

const PERMISSIONS_LIST: Array<{ key: Permission; label: string }> = [
  { key: "view_dashboard", label: "Lihat Ringkasan Operasional" },
  { key: "view_orders", label: "Lihat Pesanan & Detail" },
  { key: "view_conversations", label: "Lihat & Balas Percakapan" },
  { key: "edit_order_draft", label: "Edit Draft Pesanan & Quotation" },
  { key: "approve_restricted_actions", label: "Setujui / Tolak Tindakan Terbatas" },
  { key: "manage_products", label: "Kelola Produk & Alias" },
  { key: "manage_customers", label: "Kelola Data Pelanggan" },
  { key: "manage_automation_policies", label: "Kelola Kebijakan Otomasi" },
  { key: "manage_integrations", label: "Kelola Integrasi" },
  { key: "manage_users", label: "Kelola Pengguna Dashboard" },
  { key: "view_audit_logs", label: "Lihat Audit Logs" },
];

function SettingsContent() {
  const { user, token } = useAuth();
  const canManagePolicies = hasPermission(user?.role, "manage_automation_policies");

  const [health, setHealth] = useState<{ status: string; service: string } | null>(null);
  const [healthErr, setHealthErr] = useState<string | null>(null);

  useEffect(() => {
    api
      .health()
      .then((res) => {
        setHealth(res);
        setHealthErr(null);
      })
      .catch(() => {
        setHealth(null);
        setHealthErr("Backend /health tidak dapat diakses");
      });
  }, []);

  /* ---------- Automation Policies ---------- */
  const [policies, setPolicies] = useState<AutomationPolicyOut[]>([]);
  const [policiesLoading, setPoliciesLoading] = useState(true);
  const [policiesError, setPoliciesError] = useState<string | null>(null);

  const [policyModalOpen, setPolicyModalOpen] = useState(false);
  const [policyMode, setPolicyMode] = useState<"create" | "edit">("create");
  const [editingPolicy, setEditingPolicy] = useState<AutomationPolicyOut | null>(null);
  const [savingPolicy, setSavingPolicy] = useState(false);
  const [policyError, setPolicyError] = useState<string | null>(null);
  const [ppKey, setPpKey] = useState("");
  const [ppValue, setPpValue] = useState("{}");
  const [ppDesc, setPpDesc] = useState("");
  const [ppActive, setPpActive] = useState(true);

  const loadPolicies = useCallback(async () => {
    if (!token || !canManagePolicies) return;
    setPoliciesLoading(true);
    setPoliciesError(null);
    try {
      const res = await api.listAutomationPolicies(token);
      setPolicies(res.items);
    } catch (err) {
      setPoliciesError(err instanceof ApiClientError ? err.message : "Gagal memuat kebijakan");
    } finally {
      setPoliciesLoading(false);
    }
  }, [token, canManagePolicies]);

  useEffect(() => {
    void loadPolicies();
  }, [loadPolicies]);

  const openCreatePolicy = () => {
    setPolicyMode("create");
    setEditingPolicy(null);
    setPolicyError(null);
    setPpKey("");
    setPpValue("{}");
    setPpDesc("");
    setPpActive(true);
    setPolicyModalOpen(true);
  };

  const openEditPolicy = (p: AutomationPolicyOut) => {
    setPolicyMode("edit");
    setEditingPolicy(p);
    setPolicyError(null);
    setPpKey(p.policy_key);
    setPpValue(JSON.stringify(p.policy_value, null, 2));
    setPpDesc(p.description ?? "");
    setPpActive(p.is_active);
    setPolicyModalOpen(true);
  };

  const handleSavePolicySubmit = async () => {
    if (!token) return;
    setSavingPolicy(true);
    setPolicyError(null);
    let policyValue: Record<string, unknown> = {};
    try {
      policyValue = JSON.parse(ppValue || "{}");
    } catch {
      setPolicyError("policy_value harus berupa JSON yang valid");
      setSavingPolicy(false);
      return;
    }
    try {
      const body: UpdateAutomationPolicyRequest = {
        policy_value: policyValue,
        description: ppDesc.trim() || undefined,
        is_active: ppActive,
      };
      if (policyMode === "create") {
        await api.upsertAutomationPolicy(token, ppKey.trim(), body);
      } else if (editingPolicy) {
        await api.upsertAutomationPolicy(token, editingPolicy.policy_key, body);
      }
      setPolicyModalOpen(false);
      await loadPolicies();
    } catch (err) {
      setPolicyError(err instanceof ApiClientError ? err.message : "Gagal menyimpan kebijakan");
    } finally {
      setSavingPolicy(false);
    }
  };

  const handleSavePolicy = (e: React.FormEvent) => {
    e.preventDefault();
    void handleSavePolicySubmit();
  };

  const handleDeletePolicy = async (key: string) => {
    if (!token || !window.confirm(`Hapus kebijakan otomatisasi "${key}"?`)) return;
    try {
      await api.deleteAutomationPolicy(token, key);
      await loadPolicies();
    } catch (err) {
      setPolicyError(err instanceof ApiClientError ? err.message : "Gagal menghapus kebijakan");
    }
  };

  const handleTogglePolicy = async (p: AutomationPolicyOut) => {
    if (!token) return;
    try {
      await api.upsertAutomationPolicy(token, p.policy_key, {
        policy_value: p.policy_value,
        description: p.description,
        is_active: !p.is_active,
      });
      await loadPolicies();
    } catch (err) {
      setPolicyError(err instanceof ApiClientError ? err.message : "Gagal mengubah kebijakan");
    }
  };

  /* ---------- Users / Role Management ---------- */
  const [users, setUsers] = useState<UserOut[]>([]);
  const [usersLoading, setUsersLoading] = useState(true);
  const [usersError, setUsersError] = useState<string | null>(null);

  const [userModalOpen, setUserModalOpen] = useState(false);
  const [editingUser, setEditingUser] = useState<UserOut | null>(null);
  const [savingUser, setSavingUser] = useState(false);
  const [userError, setUserError] = useState<string | null>(null);
  const [urRole, setUrRole] = useState<"owner" | "manager" | "staff">("staff");

  const [createUserOpen, setCreateUserOpen] = useState(false);
  const [creatingUser, setCreatingUser] = useState(false);
  const [createUserError, setCreateUserError] = useState<string | null>(null);
  const [newUserEmail, setNewUserEmail] = useState("");
  const [newUserName, setNewUserName] = useState("");
  const [newUserRole, setNewUserRole] = useState<"owner" | "manager" | "staff">("staff");
  const [temporaryPassword, setTemporaryPassword] = useState<string | null>(null);

  const canManageUsers = hasPermission(user?.role, "manage_users");

  const loadUsers = useCallback(async () => {
    if (!token || !canManagePolicies) {
      setUsersLoading(false);
      return;
    }
    setUsersLoading(true);
    setUsersError(null);
    try {
      const res = await api.listUsers(token);
      setUsers(res.items);
    } catch (err) {
      setUsersError(err instanceof ApiClientError ? err.message : "Gagal memuat pengguna");
    } finally {
      setUsersLoading(false);
    }
  }, [token, canManagePolicies]);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  const openEditUser = (u: UserOut) => {
    setEditingUser(u);
    setUrRole(u.role as "owner" | "manager" | "staff");
    setUserError(null);
    setUserModalOpen(true);
  };

  const handleSaveUserRoleSubmit = async () => {
    if (!token || !editingUser) return;
    setSavingUser(true);
    setUserError(null);
    try {
      await api.updateUserRole(token, editingUser.id, { role: urRole });
      setUserModalOpen(false);
      await loadUsers();
    } catch (err) {
      setUserError(err instanceof ApiClientError ? err.message : "Gagal memperbarui peran pengguna");
    } finally {
      setSavingUser(false);
    }
  };

  const openCreateUser = () => {
    setNewUserEmail("");
    setNewUserName("");
    setNewUserRole("staff");
    setTemporaryPassword(null);
    setCreateUserError(null);
    setCreateUserOpen(true);
  };

  const handleCreateUserSubmit = async () => {
    if (!token) return;
    setCreatingUser(true);
    setCreateUserError(null);
    try {
      const res = await api.createUser(token, {
        email: newUserEmail.trim(),
        full_name: newUserName.trim(),
        role: newUserRole,
      });
      setTemporaryPassword(res.temporary_password);
      await loadUsers();
    } catch (err) {
      setCreateUserError(err instanceof ApiClientError ? err.message : "Gagal membuat pengguna");
    } finally {
      setCreatingUser(false);
    }
  };

  return (
    <AppShell
      title="Pengaturan & Kebijakan Otomasi"
      subtitle="Kebijakan otomatisasi, RBAC, manajemen pengguna, dan integrasi WhatsApp"
    >
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Account & RBAC Profile */}
        <Card shadow="sm" className="border border-divider bg-content1 lg:col-span-2">
          <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-divider p-4">
            <div className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-[#0F4C81]" />
              <h2 className="text-sm font-semibold text-slate-900">Profil Akun &amp; RBAC</h2>
            </div>
          </CardHeader>
          <CardBody className="space-y-4 p-4">
            {user && (
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div>
                  <p className="text-xs text-slate-500">Nama Lengkap</p>
                  <p className="font-medium text-slate-900">{user.full_name}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Peran</p>
                  <p className="font-medium text-slate-900">{user.role}</p>
                </div>
                <div className="col-span-2">
                  <p className="text-xs text-slate-500">Email</p>
                  <p className="font-mono text-xs text-slate-800">{user.email}</p>
                </div>
              </div>
            )}

            <div className="space-y-2 border-t border-divider pt-3">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Hak Akses yang Diberikan
              </p>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {PERMISSIONS_LIST.map((p) => {
                  const allowed = hasPermission(user?.role, p.key);
                  return (
                    <div key={p.key} className="flex items-center gap-2 text-xs">
                      {allowed ? (
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                      ) : (
                        <XCircle className="h-3.5 w-3.5 shrink-0 text-slate-300" />
                      )}
                      <span className={allowed ? "text-slate-800" : "text-slate-400"}>
                        {p.label}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          </CardBody>
        </Card>

        {/* Backend & Integrations */}
        <Card shadow="sm" className="border border-divider bg-content1 lg:col-span-1">
          <CardHeader className="border-b border-divider px-4 py-4">
            <div className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-[#0F4C81]" />
              <h2 className="text-sm font-semibold text-slate-900">Backend &amp; Integrasi</h2>
            </div>
          </CardHeader>
          <CardBody className="space-y-4 p-4 text-sm">
            <div>
              <p className="text-xs text-slate-500">URL Dasar API</p>
              <p className="font-mono text-xs text-slate-800">{API_BASE_URL}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Kesehatan Backend</p>
              {health ? (
                <div className="mt-1 flex items-center gap-2">
                  <Chip size="sm" color="success" variant="flat">
                    Online ({health.status})
                  </Chip>
                  <span className="text-xs text-slate-500">{health.service}</span>
                </div>
              ) : (
                <p className="mt-1 text-xs text-red-600">{healthErr || "Memeriksa…"}</p>
              )}
            </div>
            <div className="rounded-xl border border-divider bg-default-50 p-3.5 text-xs text-slate-600 space-y-1">
              <p className="font-semibold text-slate-800">Catatan Arsitektur Otoritatif</p>
              <p>
                Semua aturan harga, konversi satuan, segarnya stok, kebijakan persetujuan, dan
                pembuatan pesanan penjualan dipaksa oleh backend FastAPI dan batasan PostgreSQL.
              </p>
            </div>
          </CardBody>
        </Card>

        {/* WhatsApp Langsung (Live Demo Bridge) */}
        <Card shadow="sm" className="border border-divider bg-content1">
          <CardHeader className="border-b border-divider px-4 py-4">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold text-slate-900">
                WhatsApp Langsung (Live Demo Bridge)
              </h2>
              <p className="text-xs text-slate-500">
                Hubungkan nomor WhatsApp nyata via QR Code agar pengunjung demo dapat langsung
                chat ke OrderDesk
              </p>
            </div>
          </CardHeader>
          <CardBody className="p-5">
            <WhatsAppLivePanel />
          </CardBody>
        </Card>

        {canManagePolicies && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            {/* Automation Policies */}
            <Card shadow="sm" className="border border-divider bg-content1 lg:col-span-2">
              <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-divider p-4">
                <div className="flex items-center gap-2">
                  <Sliders className="h-4 w-4 text-[#0F4C81]" />
                  <h2 className="text-sm font-semibold text-slate-900">Kebijakan Otomasi</h2>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    color="primary"
                    variant="flat"
                    startContent={<Plus className="h-3.5 w-3.5" />}
                    onPress={openCreatePolicy}
                    isLoading={policiesLoading}
                  >
                    Tambah Kebijakan
                  </Button>
                  <Button
                    size="sm"
                    variant="bordered"
                    startContent={<RefreshCw className="h-3.5 w-3.5" />}
                    onPress={loadPolicies}
                    isLoading={policiesLoading}
                  >
                    Muat Ulang
                  </Button>
                </div>
              </CardHeader>
              <CardBody className="p-0">
                {policiesLoading && policies.length === 0 ? (
                  <LoadingState message="Memuat kebijakan…" />
                ) : policiesError ? (
                  <ErrorState message={policiesError} onRetry={loadPolicies} />
                ) : policies.length === 0 ? (
                  <EmptyState
                    title="Tidak ada kebijakan otomatisasi"
                    description="Tambahkan aturan kebijakan otomatisasi pertama di bawah ini."
                  />
                ) : (
                  <Table
                    aria-label="Kebijakan Otomasi"
                    isStriped
                    classNames={{
                      wrapper: "border border-divider shadow-sm bg-content1",
                      th: "bg-default-100/80 text-default-600 font-semibold text-xs",
                    }}
                  >
                    <TableHeader>
                      <TableColumn>Kunci Kebijakan</TableColumn>
                      <TableColumn>Nilai</TableColumn>
                      <TableColumn>Deskripsi</TableColumn>
                      <TableColumn align="center">Aktif</TableColumn>
                      <TableColumn align="end">Aksi</TableColumn>
                    </TableHeader>
                    <TableBody>
                      {policies.map((p) => (
                        <TableRow key={p.id} className="hover:bg-slate-50/70">
                          <TableCell className="font-mono text-xs font-semibold text-slate-900">
                            {p.policy_key}
                          </TableCell>
                          <TableCell className="text-xs text-slate-700 max-w-xs truncate">
                            {JSON.stringify(p.policy_value)}
                          </TableCell>
                          <TableCell className="text-xs text-slate-600 max-w-sm truncate">
                            {p.description ?? "—"}
                          </TableCell>
                          <TableCell align="center" className="text-xs">
                            <Switch
                              size="sm"
                              isSelected={p.is_active}
                              onValueChange={() => handleTogglePolicy(p)}
                              color="primary"
                            />
                          </TableCell>
                          <TableCell align="right" className="text-xs">
                            <div className="flex items-center gap-1.5">
                              <Button
                                size="sm"
                                variant="light"
                                color="primary"
                                startContent={<Edit className="h-3 w-3" />}
                                onPress={() => openEditPolicy(p)}
                                isLoading={savingPolicy}
                              >
                                Edit
                              </Button>
                              <Button
                                size="sm"
                                variant="light"
                                color="danger"
                                startContent={<Trash2 className="h-3 w-3" />}
                                onPress={() => handleDeletePolicy(p.policy_key)}
                                isLoading={savingPolicy}
                              >
                                Hapus
                              </Button>
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
                {policyError && (
                  <div className="rounded-lg border border-divider bg-content1 p-3 text-xs text-default-600">
                    {policyError}
                  </div>
                )}
              </CardBody>
            </Card>

            {/* Users & Roles */}
            <Card shadow="sm" className="border border-divider bg-content1 lg:col-span-1">
              <CardHeader className="border-b border-divider px-4 py-3.5">
                <div className="flex items-center gap-2">
                  <h2 className="text-sm font-semibold text-slate-900">Pengguna &amp; Peran</h2>
                </div>
              </CardHeader>
              <CardBody className="space-y-4 p-4">
                {usersLoading && users.length === 0 ? (
                  <LoadingState message="Memuat pengguna…" />
                ) : usersError ? (
                  <ErrorState message={usersError} onRetry={loadUsers} />
                ) : (
                  <>
                    <div className="flex items-center justify-between mb-3">
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                        Pengguna Dashboard ({users.length})
                      </p>
                      <div className="flex items-center gap-2">
                        {canManageUsers && (
                          <Button
                            size="sm"
                            color="primary"
                            variant="flat"
                            startContent={<Plus className="h-3.5 w-3.5" />}
                            onPress={openCreateUser}
                          >
                            Tambah Pengguna
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="bordered"
                          startContent={<RefreshCw className="h-3.5 w-3.5" />}
                          onPress={loadUsers}
                          isLoading={usersLoading}
                        >
                          Muat Ulang
                        </Button>
                      </div>
                    </div>
                    <div className="max-h-64 overflow-y-auto space-y-2">
                      {users.map((u) => (
                        <div
                          key={u.id}
                          className="rounded-lg border border-divider p-2.5 text-xs flex items-center justify-between"
                        >
                          <div>
                            <p className="font-medium text-slate-900 truncate">
                              {u.full_name}
                            </p>
                            <p className="text-[10px] text-slate-500 font-mono truncate">
                              {u.email}
                            </p>
                          </div>
                          <div className="flex items-center gap-2">
                            <Chip
                              size="sm"
                              variant="flat"
                              color={
                                u.role === "owner"
                                  ? "primary"
                                  : u.role === "manager"
                                  ? "warning"
                                  : "default"
                              }
                              className="text-[11px]"
                            >
                              {u.role}
                            </Chip>
                            <Button
                              size="sm"
                              variant="light"
                              color="primary"
                              onPress={() => openEditUser(u)}
                              isDisabled={u.id === user?.id}
                            >
                              Edit
                            </Button>
                          </div>
                        </div>
                      ))}
                      {users.length === 0 && (
                        <p className="text-xs text-slate-500">Tidak ada pengguna.</p>
                      )}
                      {userError && (
                        <div className="rounded-lg border border-red-200 bg-red-50 p-2 text-xs text-red-700">
                          {userError}
                        </div>
                      )}
                    </div>
                    </>
                  )}
                </CardBody>
              </Card>
            </div>
          )}
        </div>

      {/* Automation Policy Modal */}
      <Modal isOpen={policyModalOpen} onClose={() => setPolicyModalOpen(false)} size="lg">
        <ModalContent>
          <ModalHeader className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                {policyMode === "create" ? "Buat Kebijakan Otomasi" : "Edit Kebijakan Otomasi"}
              </h2>
              <p className="text-xs text-slate-500">
                {policyMode === "create"
                  ? "Tambahkan aturan otomatisasi baru."
                  : "Perbarui aturan otomatisasi yang ada."}
              </p>
            </div>
          </ModalHeader>
          <ModalBody className="space-y-4 p-4">
            <form onSubmit={handleSavePolicy} className="space-y-4">
              <div className="space-y-2">
                <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                  Kunci Kebijakan
                </label>
                <Input
                  value={ppKey}
                  onValueChange={setPpKey}
                  placeholder="e.g. auto_approve_max_total"
                  size="sm"
                  variant="bordered"
                  disabled={policyMode === "edit"}
                />
              </div>
              <div className="space-y-2">
                <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                  Nilai Kebijakan (JSON)
                </label>
                <Input
                  value={ppValue}
                  onValueChange={setPpValue}
                  placeholder='{"key": "value"}'
                  size="sm"
                  variant="bordered"
                  className="font-mono text-xs"
                />
              </div>
              <div className="space-y-2">
                <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                  Deskripsi
                </label>
                <Input
                  value={ppDesc}
                  onValueChange={setPpDesc}
                  placeholder="Deskripsi kebijakan otomatisasi"
                  size="sm"
                  variant="bordered"
                />
              </div>
              <div className="flex items-center gap-2">
                <Switch
                  size="sm"
                  isSelected={ppActive}
                  onValueChange={setPpActive}
                  color="primary"
                />
                <label className="text-xs text-slate-600">Aktif</label>
              </div>
            </form>
          </ModalBody>
          <ModalFooter className="pt-4">
            <Button variant="light" onPress={() => setPolicyModalOpen(false)}>
              Batal
            </Button>
            <Button
              type="submit"
              color="primary"
              isLoading={savingPolicy}
              isDisabled={savingPolicy}
              onPress={handleSavePolicySubmit}
            >
              {policyMode === "create" ? "Tambah Kebijakan" : "Simpan Perubahan"}
            </Button>
          </ModalFooter>
        </ModalContent>
      </Modal>

      {/* User Role Modal */}
      <Modal isOpen={userModalOpen} onClose={() => setUserModalOpen(false)} size="md">
        <ModalContent>
          <ModalHeader className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Ubah Peran Pengguna</h2>
              <p className="text-xs text-slate-500">
                Perbarui peran RBAC dari pengguna OrderDesk yang ada.
              </p>
            </div>
          </ModalHeader>
          <ModalBody className="space-y-4 p-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleSaveUserRoleSubmit();
              }}
              className="space-y-4"
            >
              {editingUser && (
                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                    Pengguna
                  </p>
                  <p className="text-sm font-medium text-slate-900">
                    {editingUser.full_name}
                  </p>
                  <p className="text-[11px] text-slate-500 font-mono truncate">
                    {editingUser.email}
                  </p>
                  <div className="space-y-2">
                    <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                      Peran
                    </label>
                    <Select
                      selectedKeys={[urRole]}
                      onSelectionChange={(keys) => {
                        const first = Array.from(keys)[0];
                        if (first) {
                          setUrRole(first as "owner" | "manager" | "staff");
                        }
                      }}
                      size="sm"
                      variant="bordered"
                    >
                      <SelectItem key="owner">Owner</SelectItem>
                      <SelectItem key="manager">Manager</SelectItem>
                      <SelectItem key="staff">Staff</SelectItem>
                    </Select>
                  </div>
                </div>
              )}
              </form>
            </ModalBody>
            <ModalFooter className="pt-4">
              <Button variant="light" onPress={() => setUserModalOpen(false)}>
                Batal
              </Button>
              <Button
                type="submit"
                color="primary"
                isLoading={savingUser}
                isDisabled={savingUser}
                onPress={handleSaveUserRoleSubmit}
              >
                Simpan Perubahan
              </Button>
            </ModalFooter>
          </ModalContent>
        </Modal>

        {/* Create User Modal */}
        <Modal isOpen={createUserOpen} onClose={() => setCreateUserOpen(false)} size="md">
          <ModalContent>
            <ModalHeader className="flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Buat Pengguna Dashboard</h2>
                <p className="text-xs text-slate-500">
                  Buat akun pengguna OrderDesk baru dan berikan peran RBAC yang sesuai.
                </p>
              </div>
            </ModalHeader>
            <ModalBody className="space-y-4 p-4">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void handleCreateUserSubmit();
                }}
                className="space-y-4"
              >
                <div className="space-y-2">
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                    Nama Lengkap
                  </label>
                  <Input
                    value={newUserName}
                    onValueChange={setNewUserName}
                    placeholder="Contoh: Budi Santoso"
                    size="sm"
                    variant="bordered"
                    isRequired
                  />
                </div>
                <div className="space-y-2">
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                    Email
                  </label>
                  <Input
                    value={newUserEmail}
                    onValueChange={setNewUserEmail}
                    placeholder="name@company.test"
                    size="sm"
                    variant="bordered"
                    type="email"
                    isRequired
                  />
                </div>
                <div className="space-y-2">
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                    Peran
                  </label>
                  <Select
                    selectedKeys={[newUserRole]}
                    onSelectionChange={(keys) => {
                      const first = Array.from(keys)[0];
                      if (first) {
                        setNewUserRole(first as "owner" | "manager" | "staff");
                      }
                    }}
                    size="sm"
                    variant="bordered"
                  >
                    <SelectItem key="owner">Owner</SelectItem>
                    <SelectItem key="manager">Manager</SelectItem>
                    <SelectItem key="staff">Staff</SelectItem>
                  </Select>
                </div>
              </form>
              {createUserError && (
                <div className="rounded-lg border border-red-200 bg-red-50 p-2 text-xs text-red-700">
                  {createUserError}
                </div>
              )}
            </ModalBody>
            <ModalFooter className="pt-4">
              <Button variant="light" onPress={() => setCreateUserOpen(false)}>
                Batal
              </Button>
              {!temporaryPassword && (
                <Button
                  type="submit"
                  color="primary"
                  isLoading={creatingUser}
                  isDisabled={
                    creatingUser || !newUserEmail.trim() || !newUserName.trim()
                  }
                  onPress={handleCreateUserSubmit}
                >
                  Buat Pengguna
                </Button>
              )}
              {temporaryPassword && (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900 space-y-2">
                  <p className="font-semibold text-emerald-900">Sandi sementara</p>
                  <p className="text-xs text-emerald-700">
                    Beri sandi sementara ini kepada pengguna baru. Tidak dapat ditampilkan kembali.
                  </p>
                  <code className="block rounded bg-white px-2 py-1 font-mono text-xs text-slate-900">
                    {temporaryPassword}
                  </code>
                </div>
              )}
            </ModalFooter>
          </ModalContent>
        </Modal>
      </AppShell>
    );
}

export default function SettingsPage() {
  return (
    <Suspense fallback={<LoadingState message="Memuat pengaturan…" />}>
      <SettingsContent />
    </Suspense>
  );
}
