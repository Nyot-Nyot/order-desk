-- Phase 17b: tenant scoping for dashboard users and automation policies.
-- Users manage accounts of their own tenant only; automation policies
-- (including the legacy WhatsApp runtime config) stop leaking demo settings
-- to newly registered tenants.

alter table public.users add column if not exists tenant_id uuid references public.tenants(id) on delete set null;
create index if not exists idx_users_tenant_id on public.users(tenant_id);

alter table public.automation_policies add column if not exists tenant_id uuid references public.tenants(id) on delete set null;
create index if not exists idx_automation_policies_tenant_id on public.automation_policies(tenant_id);

-- Owners registered since Phase 17 belong to their own tenant.
update public.users
set tenant_id = (
  select t.id from public.tenants t where t.owner_id = public.users.id order by t.created_at asc limit 1
)
where tenant_id is null;

-- Semua baris lain (akun demo & policy lama) masuk tenant default.
update public.users
set tenant_id = (select id from public.tenants where slug = 'default' limit 1)
where tenant_id is null;

update public.automation_policies
set tenant_id = (select id from public.tenants where slug = 'default' limit 1)
where tenant_id is null;

-- Policy key unik per tenant, bukan global.
create unique index if not exists uq_automation_policy_key_per_tenant
  on public.automation_policies(tenant_id, policy_key);
