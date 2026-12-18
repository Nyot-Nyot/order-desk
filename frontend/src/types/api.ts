export type Role = "owner" | "manager" | "staff";

export interface ApiErrorPayload {
  code: string;
  message: string;
  details?: unknown;
}

export interface ApiResponse<T> {
  success: boolean;
  data: T | null;
  error: ApiErrorPayload | null;
}

export interface PaginatedMeta {
  total: number;
  limit: number;
  offset: number;
}

export interface PaginatedData<T> {
  items: T[];
  meta: PaginatedMeta;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  tenant_id: string | null;
  tenant_name: string | null;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name: string;
  tenant_name?: string | null;
}

export interface CreateUserRequest {
  email: string;
  full_name: string;
  role: Role;
  password?: string | null;
}

export interface CreateUserResponse {
  user: UserOut;
  temporary_password: string | null;
}

export interface SyncUserAuthResponse {
  created: string[];
  created_count: number;
  existing: number;
  total: number;
}

export interface DashboardSummary {
  orders_received_today: number;
  orders_needing_attention: number;
  pending_approvals: number;
  auto_processed_orders: number;
  sales_orders_created_today: number;
  open_conversations: number;
  state_counts: Record<string, number>;
}

export interface ExceptionItem {
  order_task_id: string;
  task_number: string;
  customer_id: string | null;
  customer_name: string | null;
  workflow_state: string;
  validation_status: string;
  attention_reason: string | null;
  total_amount: string;
  updated_at: string;
}

export interface ActivityItem {
  id: string;
  order_task_id: string | null;
  actor_type: string;
  actor_id: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface OrderItem {
  id: string;
  line_number: number;
  requested_name: string;
  product_id: string | null;
  product_sku: string | null;
  product_name: string | null;
  requested_quantity: string;
  requested_unit: string;
  normalized_quantity: string | null;
  normalized_unit: string | null;
  unit_price: string | null;
  discount_amount: string;
  subtotal_amount: string;
  price_source_id: string | null;
  validation_status: string;
  validation_reasons: string[];
  match_metadata: Record<string, unknown>;
}

export interface OrderDraft {
  id: string;
  customer_id: string | null;
  delivery_address: string | null;
  currency: string;
  subtotal_amount: string;
  discount_amount: string;
  tax_amount: string;
  total_amount: string;
  validation_status: string;
  validation_summary: Record<string, unknown>;
  items: OrderItem[];
}

export interface OrderTask {
  id: string;
  task_number: string;
  customer_id: string | null;
  customer_name: string | null;
  customer_code: string | null;
  conversation_id: string | null;
  workflow_state: string;
  validation_status: string;
  requires_attention: boolean;
  attention_reason: string | null;
  created_at: string;
  updated_at: string;
  draft: OrderDraft | null;
}

export interface CustomerConfirmation {
  id: string;
  quotation_id: string;
  decision: string;
  raw_response: string | null;
  source_message_id: string | null;
  confirmed_at: string;
}

export interface QuotationSnapshotItem {
  line_number: number;
  product_id: string;
  sku: string;
  product_name: string;
  quantity: string;
  unit: string;
  unit_price: string;
  discount_amount: string;
  subtotal_amount: string;
  price_source_id: string | null;
}

export interface Quotation {
  id: string;
  order_task_id: string;
  order_draft_id: string;
  quotation_number: string;
  version: number;
  customer_id: string;
  currency: string;
  subtotal_amount: string;
  discount_amount: string;
  tax_amount: string;
  total_amount: string;
  delivery_address: string | null;
  items_snapshot: QuotationSnapshotItem[];
  status: string;
  valid_until: string | null;
  sent_at: string | null;
  created_at: string;
  confirmations: CustomerConfirmation[];
}

export interface SalesOrderItem {
  id: string;
  product_id: string;
  sku: string;
  product_name: string;
  quantity: string;
  unit: string;
  unit_price: string;
  discount_amount: string;
  subtotal_amount: string;
  price_source_id: string | null;
}

export interface SalesOrder {
  id: string;
  order_number: string;
  idempotency_key: string;
  order_task_id: string;
  quotation_id: string;
  confirmation_id: string;
  customer_id: string;
  currency: string;
  subtotal_amount: string;
  discount_amount: string;
  tax_amount: string;
  total_amount: string;
  delivery_address: string | null;
  status: string;
  external_reference: string | null;
  created_at: string;
  items: SalesOrderItem[];
}

export interface TimelineEntry {
  entry_type: string;
  title: string;
  actor_type: string;
  from_state: string | null;
  to_state: string | null;
  details: Record<string, unknown>;
  occurred_at: string;
}

export interface ConversationMessage {
  id: string;
  conversation_id: string;
  order_task_id: string | null;
  external_message_id: string | null;
  direction: string;
  sender_type: "customer" | "agent" | "operator" | "system" | string;
  sender_id: string | null;
  message_type: string;
  content: Record<string, unknown>;
  delivery_status: string;
  error_message: string | null;
  received_at: string;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  customer_id: string | null;
  customer_name: string | null;
  customer_code: string | null;
  channel: string;
  external_thread_id: string;
  status: string;
  unread_count: number;
  last_message_at: string;
  last_message_preview: string | null;
  active_order_task_id: string | null;
  active_order_task_number: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: ConversationMessage[];
}

export interface ApprovalItem {
  id: string;
  order_task_id: string;
  task_number: string | null;
  customer_name: string | null;
  workflow_state: string | null;
  quotation_id: string | null;
  approval_type: string;
  reason: string;
  policy_rule: string;
  requested_action: string;
  context_snapshot: Record<string, unknown>;
  status: string;
  decided_by_user_id: string | null;
  decision_note: string | null;
  decided_at: string | null;
  created_at: string;
}

export interface CustomerRecord {
  id: string;
  customer_code: string;
  name: string;
  whatsapp_number: string;
  whatsapp_conflict: boolean;
  status: string;
  default_delivery_address: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProductAlias {
  id: string;
  alias: string;
  normalized_alias: string;
  created_at: string;
}

export interface ProductRecord {
  id: string;
  sku: string;
  name: string;
  brand: string | null;
  description: string | null;
  base_unit: string;
  selling_unit: string;
  status: string;
  aliases: ProductAlias[];
  created_at: string;
  updated_at: string;
}

export interface ProductSearchCandidate {
  product: ProductRecord;
  match_type: string;
  matched_term: string;
  score: number;
}

export interface ProductSearchResult {
  query: string;
  is_ambiguous: boolean;
  candidates: ProductSearchCandidate[];
}

export interface UnitConversionRecord {
  id: string;
  product_id: string | null;
  from_unit: string;
  to_unit: string;
  factor: string;
  is_active: boolean;
  created_at: string;
}

export interface CustomerImportResult {
  created: number;
  rejected: number;
  conflicts: number;
  errors: Array<{ row_number: number; customer_code: string | null; reason: string }>;
}

export interface CreateCustomerRequest {
  customer_code: string;
  name: string;
  whatsapp_number: string;
  status?: string;
  default_delivery_address?: string | null;
}

export interface UpdateCustomerRequest {
  name?: string;
  whatsapp_number?: string;
  status?: string;
  default_delivery_address?: string | null;
}

export interface ProductImportResult {
  created: number;
  rejected: number;
  errors: Array<{ row_number: number; sku: string | null; reason: string }>;
}

export interface AutomationPolicyOut {
  id: string;
  policy_key: string;
  policy_value: Record<string, unknown>;
  description: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface UpdateAutomationPolicyRequest {
  policy_value?: Record<string, unknown>;
  description?: string | null;
  is_active?: boolean;
}

export interface UserOut {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface UpdateUserRoleRequest {
  role: Role;
}

export interface UpdateUserRoleResponse {
  user: UserOut;
}

export interface CreateProductRequest {
  sku: string;
  name: string;
  brand?: string | null;
  description?: string | null;
  base_unit: string;
  selling_unit: string;
  status?: string;
}

export interface UpdateProductRequest {
  name?: string;
  brand?: string | null;
  description?: string | null;
  base_unit?: string;
  selling_unit?: string;
  status?: string;
}

export type InventoryStockStatus = "available" | "out_of_stock" | "stale" | "unrecorded";

export interface InventoryItem {
  product_id: string;
  sku: string;
  product_name: string;
  product_status: string;
  base_unit: string;
  selling_unit: string;
  warehouse_id: string;
  has_inventory_record: boolean;
  available_quantity: string | null;
  reserved_quantity: string | null;
  sellable_quantity: string | null;
  unit: string | null;
  recorded_at: string | null;
  is_fresh: boolean;
  stock_status: InventoryStockStatus;
}

export interface InventorySummary {
  total_products: number;
  available_count: number;
  out_of_stock_count: number;
  stale_count: number;
  unrecorded_count: number;
}

export interface InventoryListResponse {
  items: InventoryItem[];
  meta: PaginatedMeta;
  summary: InventorySummary;
}

export interface SetInventoryStockRequest {
  available_quantity: number;
  unit?: string | null;
  warehouse_id?: string;
}

export interface AdjustInventoryStockRequest {
  delta: number;
  unit?: string | null;
  warehouse_id?: string;
}

export interface OrderItemInput {
  product_query: string;
  sku?: string | null;
  quantity: number;
  unit: string;
}

export interface CreateOrderDraftRequest {
  customer_identifier?: string | null;
  whatsapp_number?: string | null;
  delivery_address?: string | null;
  items: OrderItemInput[];
}

export interface SystemStatus {
  app_env: string;
  database: string;
  ai_provider: string;
  whatsapp_mode: string;
  whatsapp_bridge: string;
  demo_booth_enabled: boolean;
}

export interface SimulateDemoMessageRequest {
  sender_number: string;
  text: string;
}

export interface SimulateDemoMessageOut {
  processed_messages: number;
  order_task_ids: string[];
  conversation_id: string | null;
  reply_texts: string[];
}

export interface DemoResetOut {
  users: number;
  products: number;
  customers: number;
  order_tasks: number;
}

export interface WhatsAppLiveOut {
  app_env: string;
  whatsapp_mode: string;
  runtime_override_allowed: boolean;
  bridge_url: string | null;
  has_bridge_secret: boolean;
  bridge_reachable: boolean;
  bridge_status: string;
  connected: boolean;
  connected_phone: string | null;
  wa_me_url: string | null;
  qr_data_url: string | null;
  last_error: string | null;
  webhook_path: string;
  cloud_configured: boolean;
  has_access_token: boolean;
  has_app_secret: boolean;
  phone_number_id: string | null;
}

export interface WhatsAppLiveUpdateRequest {
  whatsapp_mode: "mock" | "web_bridge" | "cloud";
  bridge_url?: string | null;
  bridge_secret?: string | null;
  whatsapp_access_token?: string | null;
  whatsapp_phone_number_id?: string | null;
  whatsapp_app_secret?: string | null;
  whatsapp_verify_token?: string | null;
}

export interface QuickRegisterCustomerRequest {
  name: string;
  delivery_address?: string | null;
  reprocess_last_order?: boolean;
}

export interface MetaSignupConfig {
  enabled: boolean;
  app_id: string | null;
  config_id: string | null;
  graph_api_version: string;
}

export interface EmbeddedSignupOut {
  phone_number_id: string;
  display_phone_number: string | null;
  waba_id: string;
  waba_name: string | null;
}
