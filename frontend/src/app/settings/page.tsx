"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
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
  const canManageUsers = hasPermission(user?.role, "manage_users");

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

  const handleSavePolicySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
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

  const handleDeletePolicy = async (key: string) => {
    if (!token || !confirm(`Hapus kebijakan ${key}?`)) return;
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
      setPolicyError(err instanceof ApiClientError ? err.message : "Gagal mengubah status kebijakan");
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

  const loadUsers = useCallback(async () => {
    if (!token || !canManageUsers) return;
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
  }, [token, canManageUsers]);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  const openEditUser = (u: UserOut) => {
    setEditingUser(u);
    setUrRole(u.role as "owner" | "manager" | "staff");
    setUserError(null);
    setUserModalOpen(true);
  };

  const handleSaveUserRoleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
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

  const handleCreateUserSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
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
        <div className="rounded-md border border-divider bg-content1 lg:col-span-2">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-divider p-4">
            <div className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-default-600" />
              <h2 className="text-sm font-semibold text-foreground">Profil Akun &amp; RBAC</h2>
            </div>
          </div>
          <div className="space-y-4 p-4">
            {user && (
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div>
                  <p className="field-label">Nama Lengkap</p>
                  <p className="font-medium text-foreground">{user.full_name}</p>
                </div>
                <div>
                  <p className="field-label">Peran</p>
                  <p className="font-medium text-foreground">{user.role}</p>
                </div>
                <div>
                  <p className="field-label">Toko Anda</p>
                  <p className="font-medium text-foreground">{user.tenant_name ?? "—"}</p>
                </div>
                <div className="col-span-2">
                  <p className="field-label">Email</p>
                  <p className="font-mono text-xs text-default-800">{user.email}</p>
                </div>
              </div>
            )}
            <div className="space-y-2 border-t border-divider pt-3">
              <p className="text-[11px] font-semibold text-default-400 uppercase tracking-wider">
                Hak Akses yang Diberikan
              </p>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {PERMISSIONS_LIST.map((p) => {
                  const allowed = hasPermission(user?.role, p.key);
                  return (
                    <div key={p.key} className="flex items-center gap-2 text-xs">
                      {allowed ? (
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-success-700" />
                      ) : (
                        <XCircle className="h-3.5 w-3.5 shrink-0 text-default-400" />
                      )}
                      <span className={allowed ? "text-default-800" : "text-default-400"}>
                        {p.label}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="space-y-2 border-t border-divider pt-3">
              <p className="text-[11px] font-semibold text-default-400 uppercase tracking-wider">
                Backend &amp; Integrasi
              </p>
              <div className="grid grid-cols-1 gap-3 text-sm">
                <div>
                  <p className="field-label">URL Dasar API</p>
                  <p className="font-mono text-xs text-default-800 break-all">{API_BASE_URL}</p>
                </div>
                <div>
                  <p className="field-label">Kesehatan Backend</p>
                  {healthErr ? (
                    <p className="mt-1 text-xs text-danger-700">{healthErr}</p>
                  ) : (
                    <p className="mt-1 font-semibold text-success-700">Terhubung ({health?.service})</p>
                  )}
                </div>
              </div>
            </div>

            <div className="space-y-2 border-t border-divider pt-3">
              <div className="flex items-center justify-between">
                <div>
                  <p className="field-label">WhatsApp Langsung (Live Demo Bridge)</p>
                  <p className="text-[11px] text-default-500">
                    Hubungkan nomor WhatsApp nyata via QR Code agar pengunjung demo dapat langsung
                    chat ke OrderDesk
                  </p>
                </div>
              </div>
              <WhatsAppLivePanel />
            </div>
          </div>
        </div>

        {/* Automation Policies */}
        <div className="rounded-md border border-divider bg-content1 lg:col-span-2">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-divider p-4">
            <div className="flex items-center gap-2">
              <Sliders className="h-4 w-4 text-default-600" />
              <h2 className="text-sm font-semibold text-foreground">Kebijakan Otomasi</h2>
            </div>
            <div className="flex items-center gap-2">
              {canManagePolicies && (
                <button
                  type="button"
                  className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors"
                  onClick={openCreatePolicy}
                >
                  <Plus className="h-3.5 w-3.5" />
                  Tambah Kebijakan
                </button>
              )}
              <button
                type="button"
                className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                onClick={loadPolicies}
                disabled={policiesLoading}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Muat Ulang
              </button>
            </div>
          </div>
          <div className="p-0">
            <div className="space-y-1 border border-divider">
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
                <table className="data-table w-full">
                  <thead>
                    <tr>
                      <th>Kunci Kebijakan</th>
                      <th className="w-40 text-left">Nilai</th>
                      <th className="w-32 text-left">Deskripsi</th>
                      <th className="w-16 text-center">Aktif</th>
                      <th className="w-20 text-right">Aksi</th>
                    </tr>
                  </thead>
                  <tbody>
                    {policies.map((p) => (
                      <tr key={p.id} className="group hover:bg-default-50">
                        <td className="font-mono text-xs font-semibold text-foreground truncate">
                          {p.policy_key}
                        </td>
                        <td className="text-xs text-default-700 max-w-xs truncate">
                          {JSON.stringify(p.policy_value)}
                        </td>
                        <td className="text-xs text-default-600 max-w-sm truncate">
                          {p.description ?? "—"}
                        </td>
                        <td className="text-center">
                          <button
                            type="button"
                            className="focus-ring inline-flex items-center justify-center rounded-sm border border-divider bg-content1 p-1 text-xs transition-colors"
                            onClick={() => handleTogglePolicy(p)}
                            aria-label={p.is_active ? "Nonaktifkan" : "Aktifkan"}
                          >
                            {p.is_active ? (
                              <span className="text-success-700">Aktif</span>
                            ) : (
                              <span className="text-default-400">Nonaktif</span>
                            )}
                          </button>
                        </td>
                        <td className="text-right">
                          <div className="flex items-center justify-end gap-1">
                            {canManagePolicies && (
                              <button
                                type="button"
                                className="focus-ring rounded-sm border border-divider bg-content1 p-1 text-default-400 hover:bg-default-50 hover:text-primary-600 transition-colors"
                                onClick={() => openEditPolicy(p)}
                                aria-label="Edit kebijakan"
                              >
                                <Edit className="h-3 w-3" />
                              </button>
                            )}
                            {canManagePolicies && (
                              <button
                                type="button"
                                className="focus-ring rounded-sm border border-divider bg-content1 p-1 text-default-400 hover:bg-default-50 hover:text-danger-600 transition-colors"
                                onClick={() => handleDeletePolicy(p.policy_key)}
                                aria-label="Hapus kebijakan"
                              >
                                <Trash2 className="h-3 w-3" />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
            {policyError && (
              <div className="rounded-md border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700 mt-3" role="alert">
                {policyError}
              </div>
            )}
          </div>
        </div>

        {/* Users & Roles */}
        <div className="rounded-md border border-divider bg-content1 lg:col-span-1">
          <div className="border-b border-divider px-4 py-3.5">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold text-foreground">Pengguna &amp; Peran</h2>
            </div>
          </div>
          <div className="space-y-4 p-4">
            {usersLoading && users.length === 0 ? (
              <LoadingState message="Memuat pengguna…" />
            ) : usersError ? (
              <ErrorState message={usersError} onRetry={loadUsers} />
            ) : (
              <div>
                <div className="flex items-center justify-between mb-3">
                  <p className="text-[11px] font-semibold text-default-400 uppercase tracking-wider">
                    Pengguna Dashboard ({users.length})
                  </p>
                  <div className="flex items-center gap-2">
                    {canManageUsers && (
                      <button
                        type="button"
                        className="focus-ring inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors"
                        onClick={openCreateUser}
                      >
                        <Plus className="h-3 w-3" />
                        Tambah Pengguna
                      </button>
                    )}
                    <button
                      type="button"
                      className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                      onClick={loadUsers}
                      disabled={usersLoading}
                    >
                      <RefreshCw className="h-3 w-3" />
                      Muat Ulang
                    </button>
                  </div>
                </div>
                <div className="max-h-64 overflow-y-auto space-y-2">
                  {users.map((u) => (
                    <div
                      key={u.id}
                      className="rounded-sm border border-divider p-2.5 text-xs flex items-center justify-between"
                    >
                      <div>
                        <p className="font-medium text-foreground truncate">{u.full_name}</p>
                        <p className="text-[10px] text-default-500 font-mono truncate">{u.email}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span
                          className={`inline-flex items-center gap-1 rounded-sm px-2 py-0.5 text-[10px] font-semibold ${
                            u.role === "owner"
                              ? "bg-primary-50 text-primary-700"
                              : u.role === "manager"
                                ? "bg-warning-50 text-warning-700"
                                : "bg-muted-50 text-muted-700"
                          }`}
                        >
                          {u.role}
                        </span>
                        {canManageUsers && u.id !== user?.id && (
                          <button
                            type="button"
                            className="focus-ring rounded-sm border border-divider bg-content1 p-1 text-default-400 hover:bg-default-50 hover:text-primary-600 transition-colors"
                            onClick={() => openEditUser(u)}
                            aria-label="Edit peran pengguna"
                          >
                            <Edit className="h-3 w-3" />
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                  {users.length === 0 && (
                    <p className="text-xs text-default-500 text-center">Tidak ada pengguna.</p>
                  )}
                </div>
                {userError && (
                  <div className="rounded-md border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
                    {userError}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Automation Policy Modal */}
        <div
          id="policy-modal"
          role="dialog"
          aria-modal="true"
          aria-labelledby="policy-modal-title"
          className={`fixed inset-0 z-50 flex items-center justify-center ${policyModalOpen ? "block" : "hidden"}`}
        >
          <div className="fixed inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setPolicyModalOpen(false)} />
          <div className="relative mx-4 w-full max-w-lg">
            <div className="rounded-md border border-divider bg-content1 p-6 shadow-lg">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 id="policy-modal-title" className="text-base font-semibold text-foreground">
                    {policyMode === "create" ? "Buat Kebijakan Otomasi" : "Edit Kebijakan Otomasi"}
                  </h3>
                  <p className="text-[11px] text-default-500">
                    {policyMode === "create"
                      ? "Tambahkan aturan otomatisasi baru."
                      : "Perbarui aturan otomatisasi yang ada."}
                  </p>
                </div>
                <button
                  type="button"
                  className="focus-ring rounded-md border border-divider bg-content1 p-2 text-default-400 hover:bg-default-50 hover:text-default-600 transition-colors"
                  onClick={() => setPolicyModalOpen(false)}
                  aria-label="Tutup modal"
                >
                  <span className="sr-only">Tutup</span>
                  <span className="block h-6 w-6" dangerouslySetInnerHTML={{ __html: '&times;' }} />
                </button>
              </div>
              <form onSubmit={handleSavePolicySubmit} id="policy-form" className="space-y-4">
                <div className="space-y-2">
                  <label className="field-label">Kunci Kebijakan</label>
                  <input
                    type="text"
                    value={ppKey}
                    onChange={(e) => setPpKey(e.target.value)}
                    placeholder="e.g. auto_approve_max_total"
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                    disabled={policyMode === "edit"}
                  />
                </div>
                <div className="space-y-2">
                  <label className="field-label">Nilai Kebijakan (JSON)</label>
                  <textarea
                    value={ppValue}
                    onChange={(e) => setPpValue(e.target.value)}
                    placeholder='{"key": "value"}'
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm font-mono text-foreground placeholder-default-400 focus:border-primary transition-colors"
                    rows={4}
                  />
                </div>
                <div className="space-y-2">
                  <label className="field-label">Deskripsi</label>
                  <input
                    type="text"
                    value={ppDesc}
                    onChange={(e) => setPpDesc(e.target.value)}
                    placeholder="Deskripsi kebijakan otomatisasi"
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                </div>
                <div className="space-y-2">
                  <label className="field-label">Aktif</label>
                  <select
                    value={ppActive ? "true" : "false"}
                    onChange={(e) => setPpActive(e.target.value === "true")}
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground focus:border-primary transition-colors"
                  >
                    <option value="true">Ya</option>
                    <option value="false">Tidak</option>
                  </select>
                </div>
                {policyError && (
                  <div className="rounded-md border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
                    {policyError}
                  </div>
                )}
              </form>
              <div className="mt-4 flex justify-end gap-2">
                <button
                  type="button"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                  onClick={() => setPolicyModalOpen(false)}
                >
                  Batal
                </button>
                <button
                  type="submit"
                  form="policy-form"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                  disabled={savingPolicy}
                >
                  {savingPolicy ? "Memproses…" : "Simpan Kebijakan"}
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* User Role Modal */}
        <div
          id="user-modal"
          role="dialog"
          aria-modal="true"
          aria-labelledby="user-modal-title"
          className={`fixed inset-0 z-50 flex items-center justify-center ${userModalOpen ? "block" : "hidden"}`}
        >
          <div className="fixed inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setUserModalOpen(false)} />
          <div className="relative mx-4 w-full max-w-md">
            <div className="rounded-md border border-divider bg-content1 p-6 shadow-lg">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 id="user-modal-title" className="text-base font-semibold text-foreground">
                    Ubah Peran Pengguna
                  </h3>
                  <p className="text-[11px] text-default-500">
                    Perbarui peran RBAC dari pengguna OrderDesk yang ada.
                  </p>
                </div>
                <button
                  type="button"
                  className="focus-ring rounded-md border border-divider bg-content1 p-2 text-default-400 hover:bg-default-50 hover:text-default-600 transition-colors"
                  onClick={() => setUserModalOpen(false)}
                  aria-label="Tutup modal"
                >
                  <span className="sr-only">Tutup</span>
                  <span className="block h-6 w-6" dangerouslySetInnerHTML={{ __html: '&times;' }} />
                </button>
              </div>
              <form onSubmit={handleSaveUserRoleSubmit} id="user-form" className="space-y-4">
                <div className="space-y-2">
                  <label className="field-label">Pengguna</label>
                  <p className="text-sm font-medium text-foreground">{editingUser?.full_name}</p>
                  <p className="text-[11px] text-mono text-default-500 font-mono truncate">
                    {editingUser?.email}
                  </p>
                  <div className="space-y-2">
                    <label className="field-label">Peran</label>
                    <select
                      value={urRole}
                      onChange={(e) => setUrRole(e.target.value as "owner" | "manager" | "staff")}
                      className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground focus:border-primary transition-colors"
                    >
                      <option value="owner">Owner</option>
                      <option value="manager">Manager</option>
                      <option value="staff">Staff</option>
                    </select>
                  </div>
                </div>
                {userError && (
                  <div className="rounded-md border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
                    {userError}
                  </div>
                )}
              </form>
              <div className="mt-4 flex justify-end gap-2">
                <button
                  type="button"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                  onClick={() => setUserModalOpen(false)}
                >
                  Batal
                </button>
                <button
                  type="submit"
                  form="user-form"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                  disabled={savingUser}
                >
                  {savingUser ? "Memproses…" : "Simpan Peran"}
                </button>
              </div>
            </div>
          </div>
        </div>

        <div
          id="create-user-modal"
          role="dialog"
          aria-modal="true"
          aria-labelledby="create-user-title"
          className={`fixed inset-0 z-50 flex items-center justify-center ${createUserOpen ? "block" : "hidden"}`}
        >
          <div className="fixed inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setCreateUserOpen(false)} />
          <div className="relative mx-4 w-full max-w-md">
            <div className="rounded-md border border-divider bg-content1 p-6 shadow-lg">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 id="create-user-title" className="text-base font-semibold text-foreground">
                    Buat Pengguna Dashboard
                  </h3>
                  <p className="text-[11px] text-default-500">
                    Buat akun pengguna OrderDesk baru dan berikan peran RBAC yang sesuai.
                  </p>
                </div>
                <button
                  type="button"
                  className="focus-ring rounded-md border border-divider bg-content1 p-2 text-default-400 hover:bg-default-50 hover:text-default-600 transition-colors"
                  onClick={() => setCreateUserOpen(false)}
                  aria-label="Tutup modal"
                >
                  <span className="sr-only">Tutup</span>
                  <span className="block h-6 w-6" dangerouslySetInnerHTML={{ __html: "&times;" }} />
                </button>
              </div>
              <form id="create-user-form" onSubmit={handleCreateUserSubmit} className="space-y-3">
                <div className="space-y-1">
                  <label htmlFor="nu-name" className="field-label">Nama Lengkap</label>
                  <input
                    id="nu-name"
                    type="text"
                    value={newUserName}
                    onChange={(e) => setNewUserName(e.target.value)}
                    placeholder="Contoh: Sari Dewi"
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="nu-email" className="field-label">Email</label>
                  <input
                    id="nu-email"
                    type="email"
                    value={newUserEmail}
                    onChange={(e) => setNewUserEmail(e.target.value)}
                    placeholder="operator@orderdesk.demo"
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="nu-role" className="field-label">Peran</label>
                  <select
                    id="nu-role"
                    value={newUserRole}
                    onChange={(e) => setNewUserRole(e.target.value as "owner" | "manager" | "staff")}
                    className="focus-ring w-full rounded-md border border-divider bg-content1 pl-3 py-2 text-sm text-foreground focus:border-primary transition-colors"
                  >
                    <option value="owner">Owner</option>
                    <option value="manager">Manager</option>
                    <option value="staff">Staff</option>
                  </select>
                </div>
                {createUserError && (
                  <div className="rounded-sm border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
                    {createUserError}
                  </div>
                )}
                {temporaryPassword && (
                  <div className="rounded-sm border border-success bg-success-50 p-3 space-y-2">
                    <p className="text-xs font-semibold text-success-800">Sandi sementara</p>
                    <p className="text-[11px] text-success-700">
                      Beri sandi sementara ini kepada pengguna baru. Tidak dapat ditampilkan kembali.
                    </p>
                    <code className="block rounded-sm bg-white px-2 py-1 font-mono text-xs text-default-900 break-all">
                      {temporaryPassword}
                    </code>
                  </div>
                )}
              </form>
              <div className="mt-4 flex justify-end gap-2">
                <button
                  type="button"
                  className="focus-ring inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
                  onClick={() => setCreateUserOpen(false)}
                >
                  {temporaryPassword ? "Tutup" : "Batal"}
                </button>
                {!temporaryPassword && (
                  <button
                    type="submit"
                    form="create-user-form"
                    className="focus-ring inline-flex items-center justify-center rounded-md border border-primary bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
                    disabled={creatingUser || !newUserEmail.trim() || !newUserName.trim()}
                  >
                    {creatingUser ? "Memproses…" : "Buat Pengguna"}
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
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
