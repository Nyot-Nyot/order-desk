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
import { Edit, Plus, RefreshCw, Shield, Sliders, Trash2, XCircle } from "lucide-react";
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
  { key: "view_dashboard", label: "View Operational Overview" },
  { key: "view_orders", label: "View Live Orders & Details" },
  { key: "view_conversations", label: "View & Reply to Conversations" },
  { key: "edit_order_draft", label: "Edit Order Drafts & Quotations" },
  { key: "approve_restricted_actions", label: "Approve / Reject Restricted Actions" },
  { key: "manage_products", label: "Manage Products & Aliases" },
  { key: "manage_customers", label: "Manage Customer Master Data" },
  { key: "manage_automation_policies", label: "Manage Automation Policies" },
  { key: "manage_integrations", label: "Manage Integrations" },
  { key: "manage_users", label: "Manage Dashboard Users" },
  { key: "view_audit_logs", label: "View Audit Logs" },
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
        setHealthErr("Backend /health endpoint unreachable");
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
      setPoliciesError(err instanceof ApiClientError ? err.message : "Failed to load policies");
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
      setPolicyError("policy_value must be valid JSON");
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
      setPolicyError(err instanceof ApiClientError ? err.message : "Failed to save policy");
    } finally {
      setSavingPolicy(false);
    }
  };

  const handleSavePolicy = (e: React.FormEvent) => {
    e.preventDefault();
    void handleSavePolicySubmit();
  };

  const handleDeletePolicy = async (key: string) => {
    if (!token || !window.confirm(`Delete automation policy "${key}"?`)) return;
    try {
      await api.deleteAutomationPolicy(token, key);
      await loadPolicies();
    } catch (err) {
      setPolicyError(err instanceof ApiClientError ? err.message : "Failed to delete policy");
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
      setPolicyError(err instanceof ApiClientError ? err.message : "Failed to toggle policy");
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
      setUsersError(err instanceof ApiClientError ? err.message : "Failed to load users");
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
      setUserError(err instanceof ApiClientError ? err.message : "Failed to update user role");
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
      setCreateUserError(
        err instanceof ApiClientError ? err.message : "Failed to create dashboard user",
      );
    } finally {
      setCreatingUser(false);
    }
  };

  return (
    <AppShell
      title="Settings & System Status"
      subtitle="Account role permissions, backend connectivity, automation policies, and user management"
    >
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Account & RBAC Profile */}
        <Card shadow="sm" className="border border-divider bg-content1 lg:col-span-2">
          <CardHeader className="border-b border-divider px-5 py-4">
            <div className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-[#0F4C81]" />
              <h2 className="text-sm font-semibold text-slate-900">Account &amp; RBAC Profile</h2>
            </div>
          </CardHeader>
          <CardBody className="space-y-4 p-5">
            {user && (
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div>
                  <p className="text-xs text-slate-500">Full Name</p>
                  <p className="font-medium text-slate-900">{user.full_name}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Role</p>
                  <Chip size="sm" color="primary" variant="flat" className="capitalize mt-0.5">
                    {user.role}
                  </Chip>
                </div>
                <div className="col-span-2">
                  <p className="text-xs text-slate-500">Email</p>
                  <p className="font-mono text-xs text-slate-800">{user.email}</p>
                </div>
              </div>
            )}

            <div className="space-y-2 border-t border-slate-100 pt-3">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Granted Capabilities
              </p>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {PERMISSIONS_LIST.map((p) => {
                  const allowed = hasPermission(user?.role, p.key);
                  return (
                    <div key={p.key} className="flex items-center gap-2 text-xs">
                      {allowed ? (
                        <CheckCircle2Icon className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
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
          <CardHeader className="border-b border-divider px-5 py-4">
            <h2 className="text-sm font-semibold text-slate-900">Backend &amp; Integrations</h2>
          </CardHeader>
          <CardBody className="space-y-4 p-5 text-sm">
            <div>
              <p className="text-xs text-slate-500">API Base URL</p>
              <p className="font-mono text-xs text-slate-800">{API_BASE_URL}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Backend Health</p>
              {health ? (
                <div className="mt-1 flex items-center gap-2">
                  <Chip size="sm" color="success" variant="flat">
                    Online ({health.status})
                  </Chip>
                  <span className="text-xs text-slate-600">{health.service}</span>
                </div>
              ) : (
                <p className="mt-1 text-xs text-red-600">{healthErr || "Checking…"}</p>
              )}
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-600 space-y-1">
              <p className="font-semibold text-slate-800">Authoritative Architecture Note</p>
              <p>
                All pricing, unit conversion, inventory freshness, approval policies, and sales order
                creation rules are enforced by the FastAPI backend and PostgreSQL constraints.
              </p>
            </div>
          </CardBody>
        </Card>
      </div>

      {/* WhatsApp Langsung (Live Demo Bridge) */}
      <Card shadow="sm" className="border border-divider bg-content1">
        <CardHeader className="border-b border-divider px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              WhatsApp Langsung (Live Demo Bridge)
            </h2>
            <p className="text-xs text-slate-500">
              Hubungkan nomor WhatsApp nyata via QR Code agar pengunjung demo dapat langsung chat ke OrderDesk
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
                <h2 className="text-sm font-semibold text-slate-900">Automation Policies</h2>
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
                <LoadingState message="Loading policies…" />
              ) : policiesError ? (
                <ErrorState message={policiesError} onRetry={loadPolicies} />
              ) : policies.length === 0 ? (
                <EmptyState
                  title="Tidak ada kebijakan otomatisasi"
                  description="Tambah aturan kebijakan otomatisasi pertama di bawah ini."
                />
              ) : (
                <Table
                  aria-label="Automation policies"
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
                <div className="p-4 rounded-lg border border-red-200 bg-red-50 text-xs text-red-700">
                  {policyError}
                </div>
              )}
            </CardBody>
          </Card>

          {/* User & Role Management */}
          <Card shadow="sm" className="border border-divider bg-content1 lg:col-span-1">
            <CardHeader className="border-b border-divider px-4 py-3.5">
              <h2 className="text-sm font-semibold text-slate-900">Users &amp; Roles</h2>
            </CardHeader>
            <CardBody className="space-y-4 p-4">
              {usersLoading && users.length === 0 ? (
                <LoadingState message="Loading users…" />
              ) : usersError ? (
                <ErrorState message={usersError} onRetry={loadUsers} />
              ) : (
                <>
                  <div className="flex items-center justify-between mb-3">
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                      Dashboard Users ({users.length})
                    </p>
                    <div className="flex items-center gap-2">
                      {canManageUsers && (
                        <Button
                          size="sm"
                          color="primary"
                          startContent={<Plus className="h-3.5 w-3.5" />}
                          onPress={openCreateUser}
                        >
                          Add User
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="bordered"
                        startContent={<RefreshCw className="h-3.5 w-3.5" />}
                        onPress={loadUsers}
                        isLoading={usersLoading}
                      >
                        Refresh
                      </Button>
                    </div>
                  </div>
                  <div className="max-h-64 overflow-y-auto space-y-2">
                    {users.map((u) => (
                      <div
                        key={u.id}
                        className="rounded-lg border border-slate-200 p-2.5 text-xs flex items-center justify-between"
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
                            className="capitalize text-[10px]"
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
                      <p className="text-xs text-slate-500">No users found.</p>
                    )}
                  </div>
                  {userError && (
                    <div className="rounded-lg border border-red-200 bg-red-50 p-2 text-xs text-red-700">
                      {userError}
                    </div>
                  )}
                </>
              )}
            </CardBody>
          </Card>
        </div>
      )}

      {/* Automation Policy Modal */}
      <Modal isOpen={policyModalOpen} onClose={() => setPolicyModalOpen(false)} size="lg">
        <ModalContent>
          <ModalHeader className="flex items-center justify-between">
            <div>
              <p className="text-base font-semibold text-slate-900">
                {policyMode === "create" ? "Add Automation Policy" : "Edit Automation Policy"}
              </p>
              <p className="text-xs text-slate-500">
                {policyMode === "create"
                  ? "Register a new operator-tunable automation rule."
                  : "Update an existing automation rule."}
              </p>
            </div>
          </ModalHeader>
          <ModalBody className="space-y-4 p-5">
            <form onSubmit={handleSavePolicy} className="space-y-4">
              <div className="space-y-2">
                <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                  Policy Key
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
                  Policy Value (JSON)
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
                  Description
                </label>
                <Input
                  value={ppDesc}
                  onValueChange={setPpDesc}
                  placeholder="Human-readable description"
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
                <label className="text-xs text-slate-600">Is Active</label>
              </div>
            </form>
          </ModalBody>
          <ModalFooter className="pt-4">
            <Button variant="light" onPress={() => setPolicyModalOpen(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              color="primary"
              isLoading={savingPolicy}
              isDisabled={savingPolicy}
              onPress={handleSavePolicySubmit}
            >
              {policyMode === "create" ? "Add Policy" : "Save Policy"}
            </Button>
          </ModalFooter>
        </ModalContent>
      </Modal>

      {/* User Role Modal */}
      <Modal isOpen={userModalOpen} onClose={() => setUserModalOpen(false)} size="md">
        <ModalContent>
          <ModalHeader className="flex items-center justify-between">
            <div>
              <p className="text-base font-semibold text-slate-900">Change User Role</p>
              <p className="text-xs text-slate-500">
                Update the RBAC role of an existing dashboard user.
              </p>
            </div>
          </ModalHeader>
          <ModalBody className="space-y-4 p-5">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleSaveUserRoleSubmit();
              }}
              className="space-y-4"
            >
              {editingUser && (
                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1">
                    User
                  </p>
                  <p className="text-sm font-medium text-slate-900">{editingUser.full_name}</p>
                  <p className="text-[11px] text-slate-500 font-mono">{editingUser.email}</p>
                  <div className="space-y-2">
                    <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                      New Role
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
              Cancel
            </Button>
            <Button
              type="submit"
              color="primary"
              isLoading={savingUser}
              isDisabled={savingUser}
              onPress={handleSaveUserRoleSubmit}
            >
              Save Role
            </Button>
          </ModalFooter>
        </ModalContent>
      </Modal>
      {/* Create User Modal */}
      <Modal isOpen={createUserOpen} onClose={() => setCreateUserOpen(false)} size="md">
        <ModalContent>
          <ModalHeader className="flex items-center justify-between">
            <div>
              <p className="text-base font-semibold text-slate-900">Add Dashboard User</p>
              <p className="text-xs text-slate-500">
                Creates the OrderDesk profile and provisions the matching Supabase Auth account.
              </p>
            </div>
          </ModalHeader>
          <ModalBody className="space-y-4 p-5">
            {temporaryPassword ? (
              <div className="space-y-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3">
                <p className="text-xs font-semibold text-emerald-800">User created</p>
                <p className="text-xs text-emerald-700">
                  Share this temporary password with the new user. It is shown only once.
                </p>
                <code className="block rounded bg-white px-2 py-1 font-mono text-xs text-slate-900">
                  {temporaryPassword}
                </code>
              </div>
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void handleCreateUserSubmit();
                }}
                className="space-y-4"
              >
                <div className="space-y-2">
                  <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-1.5">
                    Full Name
                  </label>
                  <Input
                    value={newUserName}
                    onValueChange={setNewUserName}
                    placeholder="e.g. Budi Santoso"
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
                    Role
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
            )}
            {createUserError && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-2 text-xs text-red-700">
                {createUserError}
              </div>
            )}
          </ModalBody>
          <ModalFooter className="pt-4">
            <Button variant="light" onPress={() => setCreateUserOpen(false)}>
              {temporaryPassword ? "Close" : "Cancel"}
            </Button>
            {!temporaryPassword && (
              <Button
                type="submit"
                color="primary"
                isLoading={creatingUser}
                isDisabled={creatingUser || !newUserEmail.trim() || !newUserName.trim()}
                onPress={handleCreateUserSubmit}
              >
                Create User
              </Button>
            )}
          </ModalFooter>
        </ModalContent>
      </Modal>
    </AppShell>
  );
}

function CheckCircle2Icon(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="3"
      strokeLinecap="round"
      strokeLinejoin="round"
      {...props}
    >
      <polyline points="20 6 9 17 4 12"></polyline>
    </svg>
  );
}

export default function SettingsPage() {
  return (
    <Suspense fallback={<LoadingState message="Loading settings…" />}>
      <SettingsContent />
    </Suspense>
  );
}
