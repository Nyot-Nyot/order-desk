-- Phase 5: Transaction Lifecycle schema
-- Tables: quotations, customer_confirmations, approvals, sales_orders, sales_order_items

-- 1. Quotations
create table if not exists public.quotations (
  id uuid primary key default gen_random_uuid(),
  order_task_id uuid not null references public.order_tasks(id) on delete cascade,
  order_draft_id uuid not null references public.order_drafts(id) on delete cascade,
  quotation_number text not null unique,
  version integer not null check (version > 0),
  customer_id uuid not null references public.customers(id) on delete restrict,
  currency text not null default 'IDR',
  subtotal_amount numeric(18, 2) not null check (subtotal_amount >= 0),
  discount_amount numeric(18, 2) not null default 0 check (discount_amount >= 0),
  tax_amount numeric(18, 2) not null default 0 check (tax_amount >= 0),
  total_amount numeric(18, 2) not null check (total_amount >= 0),
  delivery_address text,
  items_snapshot jsonb not null default '[]'::jsonb,
  status text not null default 'draft'
    check (status in ('draft', 'sent', 'confirmed', 'rejected', 'superseded', 'expired')),
  valid_until timestamptz,
  sent_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (order_task_id, version)
);

create index if not exists idx_quotations_order_draft_id on public.quotations(order_draft_id);
create index if not exists idx_quotations_customer_id on public.quotations(customer_id);

drop trigger if exists trg_quotations_updated_at on public.quotations;
create trigger trg_quotations_updated_at
before update on public.quotations
for each row execute function public.set_updated_at();

-- 2. Customer Confirmations
create table if not exists public.customer_confirmations (
  id uuid primary key default gen_random_uuid(),
  quotation_id uuid not null references public.quotations(id) on delete cascade,
  order_task_id uuid not null references public.order_tasks(id) on delete cascade,
  decision text not null
    check (decision in ('confirmed', 'rejected', 'change_requested', 'ambiguous')),
  source_message_id text,
  raw_response text,
  idempotency_key text not null unique,
  confirmed_at timestamptz not null default now()
);

create index if not exists idx_customer_confirmations_quotation_id
  on public.customer_confirmations(quotation_id);
create index if not exists idx_customer_confirmations_order_task_id
  on public.customer_confirmations(order_task_id);

-- 3. Approvals
create table if not exists public.approvals (
  id uuid primary key default gen_random_uuid(),
  order_task_id uuid not null references public.order_tasks(id) on delete cascade,
  quotation_id uuid references public.quotations(id) on delete set null,
  approval_type text not null,
  reason text not null,
  policy_rule text not null,
  requested_action text not null,
  context_snapshot jsonb not null default '{}'::jsonb,
  status text not null default 'pending'
    check (status in ('pending', 'approved', 'rejected', 'invalidated')),
  decided_by_user_id uuid references public.users(id) on delete set null,
  decision_note text,
  decided_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_approvals_order_task_id on public.approvals(order_task_id);
create index if not exists idx_approvals_quotation_id on public.approvals(quotation_id);
create index if not exists idx_approvals_status on public.approvals(status);
create index if not exists idx_approvals_decided_by on public.approvals(decided_by_user_id);

drop trigger if exists trg_approvals_updated_at on public.approvals;
create trigger trg_approvals_updated_at
before update on public.approvals
for each row execute function public.set_updated_at();

-- 4. Sales Orders
create table if not exists public.sales_orders (
  id uuid primary key default gen_random_uuid(),
  order_number text not null unique,
  idempotency_key text not null unique,
  order_task_id uuid not null unique references public.order_tasks(id) on delete restrict,
  quotation_id uuid not null references public.quotations(id) on delete restrict,
  confirmation_id uuid not null references public.customer_confirmations(id) on delete restrict,
  customer_id uuid not null references public.customers(id) on delete restrict,
  currency text not null default 'IDR',
  subtotal_amount numeric(18, 2) not null check (subtotal_amount >= 0),
  discount_amount numeric(18, 2) not null default 0 check (discount_amount >= 0),
  tax_amount numeric(18, 2) not null default 0 check (tax_amount >= 0),
  total_amount numeric(18, 2) not null check (total_amount >= 0),
  delivery_address text,
  status text not null default 'created'
    check (status in ('created', 'uncertain', 'submitted', 'processing', 'cancelled')),
  external_reference text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_sales_orders_quotation_id on public.sales_orders(quotation_id);
create index if not exists idx_sales_orders_confirmation_id on public.sales_orders(confirmation_id);
create index if not exists idx_sales_orders_customer_id on public.sales_orders(customer_id);

drop trigger if exists trg_sales_orders_updated_at on public.sales_orders;
create trigger trg_sales_orders_updated_at
before update on public.sales_orders
for each row execute function public.set_updated_at();

-- 5. Sales Order Items
create table if not exists public.sales_order_items (
  id uuid primary key default gen_random_uuid(),
  sales_order_id uuid not null references public.sales_orders(id) on delete cascade,
  product_id uuid not null references public.products(id) on delete restrict,
  sku text not null,
  product_name text not null,
  quantity numeric(18, 4) not null check (quantity > 0),
  unit text not null,
  unit_price numeric(18, 2) not null check (unit_price >= 0),
  discount_amount numeric(18, 2) not null default 0 check (discount_amount >= 0),
  subtotal_amount numeric(18, 2) not null check (subtotal_amount >= 0),
  price_source_id uuid references public.product_prices(id) on delete set null
);

create index if not exists idx_sales_order_items_sales_order_id
  on public.sales_order_items(sales_order_id);
create index if not exists idx_sales_order_items_product_id
  on public.sales_order_items(product_id);
create index if not exists idx_sales_order_items_price_source_id
  on public.sales_order_items(price_source_id);

-- Enable RLS on all Phase 5 tables
alter table public.quotations enable row level security;
alter table public.customer_confirmations enable row level security;
alter table public.approvals enable row level security;
alter table public.sales_orders enable row level security;
alter table public.sales_order_items enable row level security;

-- RLS Policies
create policy "Authenticated dashboard roles can read quotations"
  on public.quotations for select to authenticated using (true);
create policy "Authenticated dashboard roles can insert quotations"
  on public.quotations for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
create policy "Authenticated dashboard roles can update quotations"
  on public.quotations for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));

create policy "Authenticated dashboard roles can read confirmations"
  on public.customer_confirmations for select to authenticated using (true);
create policy "Authenticated dashboard roles can insert confirmations"
  on public.customer_confirmations for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));

create policy "Authenticated dashboard roles can read approvals"
  on public.approvals for select to authenticated using (true);
create policy "Authenticated dashboard roles can insert approvals"
  on public.approvals for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
create policy "Owner and manager can update approvals"
  on public.approvals for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Authenticated dashboard roles can read sales orders"
  on public.sales_orders for select to authenticated using (true);
create policy "Owner and manager can insert sales orders"
  on public.sales_orders for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
create policy "Owner and manager can update sales orders"
  on public.sales_orders for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Authenticated dashboard roles can read sales order items"
  on public.sales_order_items for select to authenticated using (true);
create policy "Authenticated dashboard roles can insert sales order items"
  on public.sales_order_items for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
