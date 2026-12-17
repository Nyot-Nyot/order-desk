-- Phase 17: Multi-tenancy (tenants) + per-tenant WhatsApp configuration.
-- Business rows gain a nullable tenant_id; legacy rows are backfilled to the
-- default tenant owned by the first owner account. Tenant scoping is enforced
-- in the application layer; RLS policies below mirror the existing tables.

create table if not exists public.tenants (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid references public.users(id) on delete set null,
  name text not null,
  slug text unique,
  is_active boolean not null default true,
  onboarding_completed boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.tenant_whatsapp_configs (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null unique references public.tenants(id) on delete cascade,
  whatsapp_mode text not null default 'mock',
  whatsapp_access_token text not null default '',
  whatsapp_phone_number_id text not null default '',
  whatsapp_app_secret text not null default '',
  whatsapp_verify_token text not null default '',
  bridge_url text not null default '',
  bridge_secret text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_tenants_owner_id on public.tenants(owner_id);
create index if not exists idx_tenants_slug on public.tenants(slug);
create index if not exists idx_tenant_whatsapp_phone_number_id
  on public.tenant_whatsapp_configs(whatsapp_phone_number_id);

-- Default tenant untuk seluruh data sebelum Phase 17 (owner = akun owner pertama).
insert into public.tenants (id, owner_id, name, slug)
select
  '00000000-0000-5000-8000-000000000017'::uuid,
  (select id from public.users where role_id = 'owner' order by created_at asc limit 1),
  'Toko Default (Demo)',
  'default'
on conflict (slug) do nothing;

-- tenant_id columns on top-level business tables (static DDL so the file runs
-- unchanged through both the psycopg migration runner and psql).
alter table public.customers add column if not exists tenant_id uuid references public.tenants(id) on delete set null;
alter table public.products add column if not exists tenant_id uuid references public.tenants(id) on delete set null;
alter table public.order_tasks add column if not exists tenant_id uuid references public.tenants(id) on delete set null;
alter table public.quotations add column if not exists tenant_id uuid references public.tenants(id) on delete set null;
alter table public.sales_orders add column if not exists tenant_id uuid references public.tenants(id) on delete set null;
alter table public.approvals add column if not exists tenant_id uuid references public.tenants(id) on delete set null;
alter table public.conversations add column if not exists tenant_id uuid references public.tenants(id) on delete set null;
alter table public.messages add column if not exists tenant_id uuid references public.tenants(id) on delete set null;
alter table public.audit_logs add column if not exists tenant_id uuid references public.tenants(id) on delete set null;
alter table public.price_lists add column if not exists tenant_id uuid references public.tenants(id) on delete set null;

create index if not exists idx_customers_tenant_id on public.customers(tenant_id);
create index if not exists idx_products_tenant_id on public.products(tenant_id);
create index if not exists idx_order_tasks_tenant_id on public.order_tasks(tenant_id);
create index if not exists idx_quotations_tenant_id on public.quotations(tenant_id);
create index if not exists idx_sales_orders_tenant_id on public.sales_orders(tenant_id);
create index if not exists idx_approvals_tenant_id on public.approvals(tenant_id);
create index if not exists idx_conversations_tenant_id on public.conversations(tenant_id);
create index if not exists idx_messages_tenant_id on public.messages(tenant_id);
create index if not exists idx_audit_logs_tenant_id on public.audit_logs(tenant_id);
create index if not exists idx_price_lists_tenant_id on public.price_lists(tenant_id);

-- Backfill legacy rows into the default tenant.
update public.customers set tenant_id = (select id from public.tenants where slug = 'default' limit 1) where tenant_id is null;
update public.products set tenant_id = (select id from public.tenants where slug = 'default' limit 1) where tenant_id is null;
update public.order_tasks set tenant_id = (select id from public.tenants where slug = 'default' limit 1) where tenant_id is null;
update public.quotations set tenant_id = (select id from public.tenants where slug = 'default' limit 1) where tenant_id is null;
update public.sales_orders set tenant_id = (select id from public.tenants where slug = 'default' limit 1) where tenant_id is null;
update public.approvals set tenant_id = (select id from public.tenants where slug = 'default' limit 1) where tenant_id is null;
update public.conversations set tenant_id = (select id from public.tenants where slug = 'default' limit 1) where tenant_id is null;
update public.messages set tenant_id = (select id from public.tenants where slug = 'default' limit 1) where tenant_id is null;
update public.audit_logs set tenant_id = (select id from public.tenants where slug = 'default' limit 1) where tenant_id is null;
update public.price_lists set tenant_id = (select id from public.tenants where slug = 'default' limit 1) where tenant_id is null;

-- Per-tenant uniqueness for codes that used to be global.
alter table public.customers drop constraint if exists customers_customer_code_key;
create unique index if not exists uq_customer_code_per_tenant
  on public.customers(tenant_id, customer_code);

alter table public.products drop constraint if exists products_sku_key;
create unique index if not exists uq_product_sku_per_tenant
  on public.products(tenant_id, sku);

alter table public.conversations drop constraint if exists uq_conversation_channel_thread;
create unique index if not exists uq_conversation_channel_thread
  on public.conversations(channel, external_thread_id, tenant_id);

drop trigger if exists trg_tenants_updated_at on public.tenants;
create trigger trg_tenants_updated_at
before update on public.tenants
for each row execute function public.set_updated_at();

drop trigger if exists trg_tenant_whatsapp_configs_updated_at on public.tenant_whatsapp_configs;
create trigger trg_tenant_whatsapp_configs_updated_at
before update on public.tenant_whatsapp_configs
for each row execute function public.set_updated_at();

-- Enable Row Level Security
alter table public.tenants enable row level security;
alter table public.tenant_whatsapp_configs enable row level security;

-- RLS Policies (application layer enforces tenant scoping; these mirror the
-- existing tables' authenticated-role policies)
create policy "Authenticated dashboard roles can read tenants"
  on public.tenants for select to authenticated using (true);

create policy "Authenticated dashboard roles can insert tenants"
  on public.tenants for insert to authenticated with check (true);

create policy "Authenticated dashboard roles can update tenants"
  on public.tenants for update to authenticated using (true) with check (true);

create policy "Authenticated dashboard roles can read tenant whatsapp configs"
  on public.tenant_whatsapp_configs for select to authenticated using (true);

create policy "Authenticated dashboard roles can insert tenant whatsapp configs"
  on public.tenant_whatsapp_configs for insert to authenticated with check (true);

create policy "Authenticated dashboard roles can update tenant whatsapp configs"
  on public.tenant_whatsapp_configs for update to authenticated using (true) with check (true);
