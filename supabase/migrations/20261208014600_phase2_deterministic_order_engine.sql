-- Phase 2: Deterministic Order Engine schema
-- Tables: unit_conversions, price_lists, product_prices, inventory_records,
--         order_tasks, order_drafts, order_items

-- 1. Unit Conversions
create table if not exists public.unit_conversions (
  id uuid primary key default gen_random_uuid(),
  product_id uuid references public.products(id) on delete cascade,
  from_unit text not null,
  to_unit text not null,
  factor numeric(18, 6) not null check (factor > 0),
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create unique index if not exists uq_unit_conversions_scope
  on public.unit_conversions (
    coalesce(product_id, '00000000-0000-0000-0000-000000000000'::uuid),
    from_unit,
    to_unit
  );
create index if not exists idx_unit_conversions_product_id on public.unit_conversions(product_id);

drop trigger if exists trg_unit_conversions_updated_at on public.unit_conversions;
create trigger trg_unit_conversions_updated_at
before update on public.unit_conversions
for each row execute function public.set_updated_at();

-- 2. Price Lists
create table if not exists public.price_lists (
  id uuid primary key default gen_random_uuid(),
  code text not null unique,
  name text not null,
  customer_id uuid references public.customers(id) on delete cascade,
  priority integer not null default 100,
  currency text not null default 'IDR',
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_price_lists_customer_id on public.price_lists(customer_id);

drop trigger if exists trg_price_lists_updated_at on public.price_lists;
create trigger trg_price_lists_updated_at
before update on public.price_lists
for each row execute function public.set_updated_at();

-- 3. Product Prices
create table if not exists public.product_prices (
  id uuid primary key default gen_random_uuid(),
  price_list_id uuid not null references public.price_lists(id) on delete cascade,
  product_id uuid not null references public.products(id) on delete cascade,
  selling_unit text not null,
  unit_price numeric(18, 2) not null check (unit_price >= 0),
  discount_percent numeric(5, 2) not null default 0
    check (discount_percent >= 0 and discount_percent <= 100),
  effective_from timestamptz not null default now(),
  effective_to timestamptz,
  status text not null default 'active' check (status in ('active', 'inactive')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_product_prices_lookup
  on public.product_prices(product_id, price_list_id, selling_unit);
create index if not exists idx_product_prices_price_list_id
  on public.product_prices(price_list_id);

drop trigger if exists trg_product_prices_updated_at on public.product_prices;
create trigger trg_product_prices_updated_at
before update on public.product_prices
for each row execute function public.set_updated_at();

-- 4. Inventory Records
create table if not exists public.inventory_records (
  id uuid primary key default gen_random_uuid(),
  product_id uuid not null references public.products(id) on delete cascade,
  warehouse_id text not null default 'MAIN',
  available_quantity numeric(18, 4) not null check (available_quantity >= 0),
  reserved_quantity numeric(18, 4) not null default 0 check (reserved_quantity >= 0),
  unit text not null,
  recorded_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (product_id, warehouse_id)
);

drop trigger if exists trg_inventory_records_updated_at on public.inventory_records;
create trigger trg_inventory_records_updated_at
before update on public.inventory_records
for each row execute function public.set_updated_at();

-- 5. Order Tasks
create table if not exists public.order_tasks (
  id uuid primary key default gen_random_uuid(),
  task_number text not null unique,
  customer_id uuid references public.customers(id) on delete restrict,
  conversation_id uuid,
  workflow_state text not null default 'received',
  validation_status text not null default 'pending',
  requires_attention boolean not null default false,
  attention_reason text,
  created_by_user_id uuid references public.users(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_order_tasks_customer_id on public.order_tasks(customer_id);
create index if not exists idx_order_tasks_workflow_state on public.order_tasks(workflow_state);
create index if not exists idx_order_tasks_created_by on public.order_tasks(created_by_user_id);

drop trigger if exists trg_order_tasks_updated_at on public.order_tasks;
create trigger trg_order_tasks_updated_at
before update on public.order_tasks
for each row execute function public.set_updated_at();

-- 6. Order Drafts
create table if not exists public.order_drafts (
  id uuid primary key default gen_random_uuid(),
  order_task_id uuid not null unique references public.order_tasks(id) on delete cascade,
  customer_id uuid references public.customers(id) on delete restrict,
  delivery_address text,
  currency text not null default 'IDR',
  subtotal_amount numeric(18, 2) not null default 0 check (subtotal_amount >= 0),
  discount_amount numeric(18, 2) not null default 0 check (discount_amount >= 0),
  tax_amount numeric(18, 2) not null default 0 check (tax_amount >= 0),
  total_amount numeric(18, 2) not null default 0 check (total_amount >= 0),
  validation_status text not null default 'pending',
  validation_summary jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_order_drafts_customer_id on public.order_drafts(customer_id);

drop trigger if exists trg_order_drafts_updated_at on public.order_drafts;
create trigger trg_order_drafts_updated_at
before update on public.order_drafts
for each row execute function public.set_updated_at();

-- 7. Order Items
create table if not exists public.order_items (
  id uuid primary key default gen_random_uuid(),
  order_draft_id uuid not null references public.order_drafts(id) on delete cascade,
  line_number integer not null check (line_number > 0),
  requested_name text not null,
  product_id uuid references public.products(id) on delete restrict,
  requested_quantity numeric(18, 4) not null check (requested_quantity > 0),
  requested_unit text not null,
  normalized_quantity numeric(18, 4),
  normalized_unit text,
  unit_price numeric(18, 2) check (unit_price is null or unit_price >= 0),
  discount_amount numeric(18, 2) not null default 0 check (discount_amount >= 0),
  subtotal_amount numeric(18, 2) not null default 0 check (subtotal_amount >= 0),
  price_source_id uuid references public.product_prices(id) on delete set null,
  validation_status text not null default 'pending',
  validation_reasons jsonb not null default '[]'::jsonb,
  match_metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (order_draft_id, line_number)
);

create index if not exists idx_order_items_product_id on public.order_items(product_id);
create index if not exists idx_order_items_price_source_id on public.order_items(price_source_id);

drop trigger if exists trg_order_items_updated_at on public.order_items;
create trigger trg_order_items_updated_at
before update on public.order_items
for each row execute function public.set_updated_at();

-- Enable RLS on all Phase 2 tables
alter table public.unit_conversions enable row level security;
alter table public.price_lists enable row level security;
alter table public.product_prices enable row level security;
alter table public.inventory_records enable row level security;
alter table public.order_tasks enable row level security;
alter table public.order_drafts enable row level security;
alter table public.order_items enable row level security;

-- RLS Policies
create policy "Authenticated users can read unit conversions"
  on public.unit_conversions for select to authenticated using (true);
create policy "Owner and manager can insert unit conversions"
  on public.unit_conversions for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));
create policy "Owner and manager can update unit conversions"
  on public.unit_conversions for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));
create policy "Owner and manager can delete unit conversions"
  on public.unit_conversions for delete to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Authenticated users can read price lists"
  on public.price_lists for select to authenticated using (true);
create policy "Owner and manager can insert price lists"
  on public.price_lists for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));
create policy "Owner and manager can update price lists"
  on public.price_lists for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));
create policy "Owner and manager can delete price lists"
  on public.price_lists for delete to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Authenticated users can read product prices"
  on public.product_prices for select to authenticated using (true);
create policy "Owner and manager can insert product prices"
  on public.product_prices for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));
create policy "Owner and manager can update product prices"
  on public.product_prices for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));
create policy "Owner and manager can delete product prices"
  on public.product_prices for delete to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Authenticated users can read inventory records"
  on public.inventory_records for select to authenticated using (true);
create policy "Owner and manager can insert inventory records"
  on public.inventory_records for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));
create policy "Owner and manager can update inventory records"
  on public.inventory_records for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));
create policy "Owner and manager can delete inventory records"
  on public.inventory_records for delete to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Authenticated dashboard roles can read order tasks"
  on public.order_tasks for select to authenticated using (true);
create policy "Authenticated dashboard roles can insert order tasks"
  on public.order_tasks for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
create policy "Authenticated dashboard roles can update order tasks"
  on public.order_tasks for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
create policy "Owner and manager can delete order tasks"
  on public.order_tasks for delete to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Authenticated dashboard roles can read order drafts"
  on public.order_drafts for select to authenticated using (true);
create policy "Authenticated dashboard roles can insert order drafts"
  on public.order_drafts for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
create policy "Authenticated dashboard roles can update order drafts"
  on public.order_drafts for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
create policy "Owner and manager can delete order drafts"
  on public.order_drafts for delete to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Authenticated dashboard roles can read order items"
  on public.order_items for select to authenticated using (true);
create policy "Authenticated dashboard roles can insert order items"
  on public.order_items for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
create policy "Authenticated dashboard roles can update order items"
  on public.order_items for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
create policy "Owner and manager can delete order items"
  on public.order_items for delete to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));
