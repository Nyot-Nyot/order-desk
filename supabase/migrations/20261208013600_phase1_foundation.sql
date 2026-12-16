-- Phase 1: Foundation schema for OrderDesk
-- Tables: roles, users, customers, products, product_aliases

create extension if not exists pgcrypto;

create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- 1. Roles
create table if not exists public.roles (
  id text primary key,
  name text not null,
  description text,
  created_at timestamptz not null default now()
);

insert into public.roles (id, name, description)
values
  ('owner', 'Business Owner', 'Full access to operations, approvals, policies, and integrations'),
  ('manager', 'Operations Manager', 'Manage orders, master data, approvals, and view audit logs'),
  ('staff', 'Order Administration Staff', 'Monitor orders, conversations, and edit order drafts')
on conflict (id) do nothing;

-- 2. Users (linked to Supabase auth.users)
create table if not exists public.users (
  id uuid primary key references auth.users(id) on delete cascade,
  email text not null unique,
  full_name text not null,
  role_id text not null references public.roles(id) on delete restrict,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_users_role_id on public.users(role_id);

drop trigger if exists trg_users_updated_at on public.users;
create trigger trg_users_updated_at
before update on public.users
for each row execute function public.set_updated_at();

-- 3. Customers
create table if not exists public.customers (
  id uuid primary key default gen_random_uuid(),
  customer_code text not null unique,
  name text not null,
  whatsapp_number text not null,
  whatsapp_conflict boolean not null default false,
  status text not null default 'active'
    check (status in ('active', 'inactive', 'pending_verification', 'blocked')),
  default_delivery_address text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_customers_whatsapp_number on public.customers(whatsapp_number);
create index if not exists idx_customers_status on public.customers(status);

drop trigger if exists trg_customers_updated_at on public.customers;
create trigger trg_customers_updated_at
before update on public.customers
for each row execute function public.set_updated_at();

-- 4. Products
create table if not exists public.products (
  id uuid primary key default gen_random_uuid(),
  sku text not null unique,
  name text not null,
  brand text,
  description text,
  base_unit text not null,
  selling_unit text not null,
  status text not null default 'active'
    check (status in ('active', 'inactive', 'discontinued')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_products_name on public.products(name);
create index if not exists idx_products_status on public.products(status);

drop trigger if exists trg_products_updated_at on public.products;
create trigger trg_products_updated_at
before update on public.products
for each row execute function public.set_updated_at();

-- 5. Product Aliases
create table if not exists public.product_aliases (
  id uuid primary key default gen_random_uuid(),
  product_id uuid not null references public.products(id) on delete cascade,
  alias text not null,
  normalized_alias text not null,
  created_at timestamptz not null default now(),
  unique (product_id, normalized_alias)
);

create index if not exists idx_product_aliases_normalized_alias
  on public.product_aliases(normalized_alias);

-- Enable Row Level Security on all public tables
alter table public.roles enable row level security;
alter table public.users enable row level security;
alter table public.customers enable row level security;
alter table public.products enable row level security;
alter table public.product_aliases enable row level security;

-- RLS Policies
create policy "Authenticated users can read roles"
  on public.roles for select
  to authenticated
  using (true);

create policy "Users can read own profile or managers can read all"
  on public.users for select
  to authenticated
  using (
    (select auth.uid()) = id
    or ((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager')
  );

create policy "Authenticated users can read customers"
  on public.customers for select
  to authenticated
  using (true);

create policy "Owner and manager can insert customers"
  on public.customers for insert
  to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Owner and manager can update customers"
  on public.customers for update
  to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Owner and manager can delete customers"
  on public.customers for delete
  to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Authenticated users can read products"
  on public.products for select
  to authenticated
  using (true);

create policy "Owner and manager can insert products"
  on public.products for insert
  to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Owner and manager can update products"
  on public.products for update
  to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Owner and manager can delete products"
  on public.products for delete
  to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Authenticated users can read product aliases"
  on public.product_aliases for select
  to authenticated
  using (true);

create policy "Owner and manager can insert product aliases"
  on public.product_aliases for insert
  to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Owner and manager can update product aliases"
  on public.product_aliases for update
  to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Owner and manager can delete product aliases"
  on public.product_aliases for delete
  to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));
