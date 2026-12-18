import type {
  ActivityItem,
  AdjustInventoryStockRequest,
  ApiResponse,
  ApprovalItem,
  AutomationPolicyOut,
  ConversationDetail,
  ConversationMessage,
  ConversationSummary,
  CreateCustomerRequest,
  CreateOrderDraftRequest,
  CreateProductRequest,
  CreateUserRequest,
  CreateUserResponse,
  CustomerImportResult,
  CustomerRecord,
  DashboardSummary,
  DemoResetOut,
  EmbeddedSignupOut,
  ExceptionItem,
  InventoryItem,
  InventoryListResponse,
  InventoryStockStatus,
  LoginResponse,
  MetaSignupConfig,
  OrderTask,
  PaginatedData,
  ProductImportResult,
  ProductRecord,
  ProductSearchResult,
  QuickRegisterCustomerRequest,
  Quotation,
  RegisterRequest,
  Role,
  SalesOrder,
  SetInventoryStockRequest,
  SimulateDemoMessageOut,
  SimulateDemoMessageRequest,
  SyncUserAuthResponse,
  SystemStatus,
  TimelineEntry,
  UnitConversionRecord,
  UpdateAutomationPolicyRequest,
  UpdateCustomerRequest,
  UpdateProductRequest,
  UpdateUserRoleRequest,
  UpdateUserRoleResponse,
  UserOut,
  UserProfile,
  WhatsAppLiveOut,
  WhatsAppLiveUpdateRequest,
} from "@/types/api";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/+$/, "") || "http://localhost:8000/api/v1";

export const ACCESS_TOKEN_KEY = "orderdesk_auth_token";
export const REFRESH_TOKEN_KEY = "orderdesk_refresh_token";
export const TOKEN_REFRESHED_EVENT = "orderdesk:token-refreshed";

export class ApiClientError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details?: unknown;

  constructor(code: string, message: string, status: number, details?: unknown) {
    super(message);
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

function readStoredToken(key: string): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(key);
}

function storeSessionTokens(accessToken: string, refreshToken: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(ACCESS_TOKEN_KEY, accessToken);
  window.localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken);
  window.dispatchEvent(new CustomEvent<string>(TOKEN_REFRESHED_EVENT, { detail: accessToken }));
}

function clearStoredSession(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(ACCESS_TOKEN_KEY);
  window.localStorage.removeItem(REFRESH_TOKEN_KEY);
}

async function request<T>(
  path: string,
  options: {
    method?: string;
    token?: string | null;
    body?: unknown;
    formData?: FormData;
    retryOnUnauthorized?: boolean;
  } = {},
): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.token) {
    headers.Authorization = `Bearer ${options.token}`;
  }
  let body: BodyInit | undefined;
  if (options.formData) {
    body = options.formData;
  } else if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    method: options.method ?? "GET",
    headers,
    body,
    cache: "no-store",
  });

  let payload: ApiResponse<T> | null = null;
  try {
    payload = (await res.json()) as ApiResponse<T>;
  } catch {
    throw new ApiClientError(
      "NETWORK_PARSE_ERROR",
      `Unexpected response from server (${res.status})`,
      res.status,
    );
  }

  // Access token expired: rotate the session once and replay the original request.
  if (
    res.status === 401 &&
    options.retryOnUnauthorized !== false &&
    payload.error?.code === "TOKEN_EXPIRED"
  ) {
    const refreshed = await refreshSession();
    if (refreshed) {
      return request<T>(path, { ...options, token: refreshed });
    }
  }

  if (!res.ok || !payload.success || payload.data === null) {
    throw new ApiClientError(
      payload.error?.code ?? "API_ERROR",
      payload.error?.message ?? `Request failed (${res.status})`,
      res.status,
      payload.error?.details,
    );
  }

  return payload.data;
}

let refreshInFlight: Promise<string | null> | null = null;

async function refreshSession(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    const refreshToken = readStoredToken(REFRESH_TOKEN_KEY);
    if (!refreshToken) {
      clearStoredSession();
      return null;
    }
    try {
      const session = await request<LoginResponse>("/auth/refresh", {
        method: "POST",
        body: { refresh_token: refreshToken },
        retryOnUnauthorized: false,
      });
      storeSessionTokens(session.access_token, session.refresh_token);
      return session.access_token;
    } catch {
      clearStoredSession();
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();

  return refreshInFlight;
}

export const api = {
  health: async (): Promise<{ status: string; service: string }> => {
    const rootUrl = API_BASE_URL.replace(/\/api\/v1$/, "");
    const res = await fetch(`${rootUrl}/health`, { cache: "no-store" });
    const payload = (await res.json()) as ApiResponse<{ status: string; service: string }>;
    if (!res.ok || !payload.success || !payload.data) {
      throw new ApiClientError("HEALTH_ERROR", "Backend health check failed", res.status);
    }
    return payload.data;
  },

  login: (email: string, password: string) =>
    request<LoginResponse>("/auth/login", { method: "POST", body: { email, password } }),

  register: (body: RegisterRequest) =>
    request<LoginResponse>("/auth/register", { method: "POST", body }),

  refresh: (refreshToken: string) =>
    request<LoginResponse>("/auth/refresh", {
      method: "POST",
      body: { refresh_token: refreshToken },
      retryOnUnauthorized: false,
    }),

  logout: (token: string) =>
    request<{ logged_out: boolean }>("/auth/logout", { method: "POST", token }),

  me: (token: string) => request<UserProfile>("/auth/me", { token }),

  getDashboardSummary: (token: string) => request<DashboardSummary>("/dashboard/summary", { token }),

  getDashboardExceptions: (token: string, limit = 50, offset = 0) =>
    request<PaginatedData<ExceptionItem>>(
      `/dashboard/exceptions?limit=${limit}&offset=${offset}`,
      { token },
    ),

  getDashboardActivity: (token: string, limit = 30, offset = 0) =>
    request<PaginatedData<ActivityItem>>(`/dashboard/activity?limit=${limit}&offset=${offset}`, {
      token,
    }),

  listOrders: (
    token: string,
    params: { workflow_state?: string; search?: string; limit?: number; offset?: number } = {},
  ) => {
    const qs = new URLSearchParams();
    if (params.workflow_state) qs.set("workflow_state", params.workflow_state);
    if (params.search) qs.set("search", params.search);
    qs.set("limit", String(params.limit ?? 50));
    qs.set("offset", String(params.offset ?? 0));
    return request<PaginatedData<OrderTask>>(`/orders?${qs.toString()}`, { token });
  },

  getOrder: (token: string, orderId: string) => request<OrderTask>(`/orders/${orderId}`, { token }),

  getOrderTimeline: (token: string, orderId: string) =>
    request<TimelineEntry[]>(`/orders/${orderId}/timeline`, { token }),

  getOrderQuotations: (token: string, orderId: string) =>
    request<Quotation[]>(`/orders/${orderId}/quotations`, { token }),

  getQuotation: (token: string, quotationId: string) =>
    request<Quotation>(`/quotations/${quotationId}`, { token }),

  getOrderSalesOrder: (token: string, orderId: string) =>
    request<SalesOrder>(`/orders/${orderId}/sales-order`, { token }),

  createOrderDraft: (token: string, body: CreateOrderDraftRequest) =>
    request<OrderTask>("/orders/drafts", { method: "POST", token, body }),

  exportSalesOrdersCsv: (token: string) =>
    fetch(`${API_BASE_URL}/orders/sales-orders/export`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    }).then(async (res) => {
      if (!res.ok) {
        const text = await res.text();
        throw new ApiClientError(
          "API_ERROR",
          `Sales order export failed (${res.status})`,
          res.status,
          text,
        );
      }
      return res.text();
    }),

  updateOrderDraft: (
    token: string,
    orderId: string,
    body: {
      delivery_address?: string | null;
      items?: Array<{ product_query: string; sku?: string | null; quantity: number; unit: string }>;
    },
  ) => request<OrderTask>(`/orders/${orderId}/draft`, { method: "PATCH", token, body }),

  cancelOrder: (token: string, orderId: string) =>
    request<OrderTask>(`/orders/${orderId}/cancel`, { method: "POST", token }),

  generateQuotation: (token: string, orderId: string) =>
    request<Quotation>(`/orders/${orderId}/quotation`, { method: "POST", token }),

  sendQuotation: (token: string, quotationId: string) =>
    request<Quotation>(`/quotations/${quotationId}/send`, { method: "POST", token }),

  confirmQuotation: (
    token: string,
    quotationId: string,
    body: { decision: "confirmed" | "rejected" | "change_requested"; idempotency_key: string; raw_response?: string },
  ) =>
    request<{ quotation: Quotation; deduplicated: boolean }>(
      `/quotations/${quotationId}/confirm`,
      { method: "POST", token, body },
    ),

  createSalesOrder: (token: string, orderId: string) =>
    request<{ sales_order: SalesOrder; deduplicated: boolean }>(
      `/orders/${orderId}/sales-order`,
      { method: "POST", token, body: {} },
    ),

  reconcileSalesOrder: (token: string, orderId: string) =>
    request<SalesOrder>(`/orders/${orderId}/sales-order/reconcile`, { method: "POST", token }),

  listConversations: (token: string, params: { status?: string; limit?: number } = {}) => {
    const qs = new URLSearchParams();
    if (params.status) qs.set("status", params.status);
    qs.set("limit", String(params.limit ?? 50));
    return request<PaginatedData<ConversationSummary>>(`/conversations?${qs.toString()}`, {
      token,
    });
  },

  getConversation: (token: string, conversationId: string) =>
    request<ConversationDetail>(`/conversations/${conversationId}`, { token }),

  takeoverConversation: (token: string, conversationId: string) =>
    request<ConversationDetail>(`/conversations/${conversationId}/takeover`, {
      method: "POST",
      token,
    }),

  releaseConversation: (token: string, conversationId: string) =>
    request<ConversationDetail>(`/conversations/${conversationId}/release`, {
      method: "POST",
      token,
    }),

  sendOperatorMessage: (
    token: string,
    conversationId: string,
    body: { text: string; order_task_id?: string | null },
  ) =>
    request<ConversationMessage>(`/conversations/${conversationId}/messages`, {
      method: "POST",
      token,
      body,
    }),

  quickRegisterConversationCustomer: (
    token: string,
    conversationId: string,
    body: QuickRegisterCustomerRequest,
  ) =>
    request<ConversationDetail>(`/conversations/${conversationId}/quick-register`, {
      method: "POST",
      token,
      body,
    }),

  listApprovals: (token: string, params: { status?: string; limit?: number } = {}) => {
    const qs = new URLSearchParams();
    if (params.status) qs.set("status", params.status);
    qs.set("limit", String(params.limit ?? 50));
    return request<PaginatedData<ApprovalItem>>(`/approvals?${qs.toString()}`, { token });
  },

  approveRequest: (token: string, approvalId: string, note?: string) =>
    request<ApprovalItem>(`/approvals/${approvalId}/approve`, {
      method: "POST",
      token,
      body: note ? { note } : {},
    }),

  rejectRequest: (token: string, approvalId: string, note?: string) =>
    request<ApprovalItem>(`/approvals/${approvalId}/reject`, {
      method: "POST",
      token,
      body: note ? { note } : {},
    }),

  listCustomers: (token: string, params: { search?: string; status?: string; limit?: number } = {}) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set("search", params.search);
    if (params.status) qs.set("status", params.status);
    qs.set("limit", String(params.limit ?? 100));
    return request<PaginatedData<CustomerRecord>>(`/customers?${qs.toString()}`, { token });
  },

  importCustomersCsv: (token: string, file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return request<CustomerImportResult>("/customers/import", {
      method: "POST",
      token,
      formData,
    });
  },

  createCustomer: (token: string, body: CreateCustomerRequest) =>
    request<{ customer: CustomerRecord }>("/customers", { method: "POST", token, body }),

  updateCustomer: (token: string, customerId: string, body: UpdateCustomerRequest) =>
    request<{ customer: CustomerRecord }>(
      `/customers/${customerId}`,
      { method: "PATCH", token, body },
    ),

  deleteCustomer: (token: string, customerId: string, force = false) =>
    request<{ status: string; customer_id: string; customer_code: string; forced?: string }>(
      `/customers/${customerId}${force ? "?force=true" : ""}`,
      { method: "DELETE", token },
    ),

  listProducts: (token: string, params: { search?: string; status?: string; limit?: number } = {}) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set("search", params.search);
    if (params.status) qs.set("status", params.status);
    qs.set("limit", String(params.limit ?? 100));
    return request<PaginatedData<ProductRecord>>(`/products?${qs.toString()}`, { token });
  },

  searchProducts: (token: string, query: string) =>
    request<ProductSearchResult>(`/products/search?q=${encodeURIComponent(query)}`, { token }),

  addProductAlias: (token: string, productId: string, alias: string) =>
    request<{ is_ambiguous: boolean; ambiguous_with_skus: string[] }>(
      `/products/${productId}/aliases`,
      { method: "POST", token, body: { alias } },
    ),

  listUnitConversions: (token: string, productIdentifier?: string) => {
    const qs = productIdentifier
      ? `?product_identifier=${encodeURIComponent(productIdentifier)}`
      : "";
    return request<UnitConversionRecord[]>(`/products/unit-conversions${qs}`, { token });
  },

  importProductsCsv: (token: string, file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return request<ProductImportResult>("/products/import", {
      method: "POST",
      token,
      formData,
    });
  },

  createProduct: (token: string, body: CreateProductRequest) =>
    request<{ product: ProductRecord }>("/products", { method: "POST", token, body }),

  updateProduct: (token: string, productId: string, body: UpdateProductRequest) =>
    request<{ product: ProductRecord }>(
      `/products/${productId}`,
      { method: "PATCH", token, body },
    ),

  listInventory: (
    token: string,
    params: {
      search?: string;
      status?: InventoryStockStatus | "";
      warehouse_id?: string;
      limit?: number;
      offset?: number;
    } = {},
  ) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set("search", params.search);
    if (params.status) qs.set("status", params.status);
    if (params.warehouse_id) qs.set("warehouse_id", params.warehouse_id);
    qs.set("limit", String(params.limit ?? 50));
    qs.set("offset", String(params.offset ?? 0));
    return request<InventoryListResponse>(`/inventory?${qs.toString()}`, { token });
  },

  getInventoryItem: (token: string, productIdentifier: string, warehouseId?: string) => {
    const qs = warehouseId ? `?warehouse_id=${encodeURIComponent(warehouseId)}` : "";
    return request<InventoryItem>(`/inventory/${encodeURIComponent(productIdentifier)}${qs}`, {
      token,
    });
  },

  setInventoryStock: (
    token: string,
    productIdentifier: string,
    body: SetInventoryStockRequest,
  ) =>
    request<InventoryItem>(`/inventory/${encodeURIComponent(productIdentifier)}`, {
      method: "PUT",
      token,
      body,
    }),

  adjustInventoryStock: (
    token: string,
    productIdentifier: string,
    body: AdjustInventoryStockRequest,
  ) =>
    request<InventoryItem>(`/inventory/${encodeURIComponent(productIdentifier)}/adjust`, {
      method: "POST",
      token,
      body,
    }),

  listAuditLogs: (
    token: string,
    params: { order_task_id?: string; entity_type?: string; limit?: number } = {},
  ) => {
    const qs = new URLSearchParams();
    if (params.order_task_id) qs.set("order_task_id", params.order_task_id);
    if (params.entity_type) qs.set("entity_type", params.entity_type);
    qs.set("limit", String(params.limit ?? 100));
    return request<PaginatedData<ActivityItem>>(`/audit-logs?${qs.toString()}`, { token });
  },

  listAutomationPolicies: (token: string, params: { limit?: number; offset?: number } = {}) => {
    const qs = new URLSearchParams();
    qs.set("limit", String(params.limit ?? 50));
    qs.set("offset", String(params.offset ?? 0));
    return request<PaginatedData<AutomationPolicyOut>>(
      `/settings/policies?${qs.toString()}`,
      { token },
    );
  },

  upsertAutomationPolicy: (
    token: string,
    policyKey: string,
    body: UpdateAutomationPolicyRequest,
  ) =>
    request<AutomationPolicyOut>(
      `/settings/policies/${encodeURIComponent(policyKey)}`,
      { method: "PUT", token, body },
    ),

  deleteAutomationPolicy: (token: string, policyKey: string) =>
    request<{ status: string; policy_key: string }>(
      `/settings/policies/${encodeURIComponent(policyKey)}`,
      { method: "DELETE", token },
    ),

  listUsers: (token: string, params: { limit?: number; offset?: number } = {}) => {
    const qs = new URLSearchParams();
    qs.set("limit", String(params.limit ?? 50));
    qs.set("offset", String(params.offset ?? 0));
    return request<PaginatedData<UserOut>>(`/users?${qs.toString()}`, { token });
  },

  updateUserRole: (token: string, userId: string, body: UpdateUserRoleRequest) =>
    request<UpdateUserRoleResponse>(
      `/users/${encodeURIComponent(userId)}/role`,
      { method: "PATCH", token, body },
    ),

  createUser: (token: string, body: CreateUserRequest) =>
    request<CreateUserResponse>("/users", { method: "POST", token, body }),

  syncAuthAccounts: (token: string, defaultRole: Role = "staff") =>
    request<SyncUserAuthResponse>("/users/sync-auth", {
      method: "POST",
      token,
      body: { default_role: defaultRole },
    }),

  getSystemStatus: (token: string) =>
    request<SystemStatus>("/dashboard/system-status", { token }),

  simulateDemoMessage: (token: string, body: SimulateDemoMessageRequest) =>
    request<SimulateDemoMessageOut>("/dashboard/demo/simulate-message", {
      method: "POST",
      token,
      body,
    }),

  resetDemoData: (token: string) =>
    request<DemoResetOut>("/dashboard/demo/reset", { method: "POST", token, body: {} }),

  getWhatsAppLiveStatus: (token: string) =>
    request<WhatsAppLiveOut>("/dashboard/whatsapp-live", { token }),

  updateWhatsAppLiveConfig: (token: string, body: WhatsAppLiveUpdateRequest) =>
    request<WhatsAppLiveOut>("/dashboard/whatsapp-live", { method: "PUT", token, body }),

  relinkWhatsAppBridge: (token: string) =>
    request<WhatsAppLiveOut>("/dashboard/whatsapp-live/relink", {
      method: "POST",
      token,
      body: {},
    }),

  getMetaSignupConfig: (token: string) =>
    request<MetaSignupConfig>("/integrations/whatsapp/meta/config", { token }),

  completeEmbeddedSignup: (token: string, code: string, wabaId?: string | null) =>
    request<EmbeddedSignupOut>("/integrations/whatsapp/meta/embedded-signup", {
      method: "POST",
      token,
      body: { code, waba_id: wabaId ?? null },
    }),
};
