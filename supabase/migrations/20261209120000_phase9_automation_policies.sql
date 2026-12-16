-- Phase 9: Settings & Governance - automation policies
-- Table: automation_policies (persistent, operator-tunable automation rules)

create table if not exists public.automation_policies (
  id uuid primary key default gen_random_uuid(),
  policy_key text not null unique,
  policy_value jsonb not null default '{}'::jsonb,
  description text,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_automation_policies_policy_key on public.automation_policies(policy_key);
create index if not exists idx_automation_policies_is_active on public.automation_policies(is_active);

drop trigger if exists trg_automation_policies_updated_at on public.automation_policies;
create trigger trg_automation_policies_updated_at
before update on public.automation_policies
for each row execute function public.set_updated_at();

-- Enable Row Level Security
alter table public.automation_policies enable row level security;

-- RLS Policies
create policy "Authenticated dashboard roles can read automation policies"
  on public.automation_policies for select to authenticated using (true);

create policy "Owner and manager can insert automation policies"
  on public.automation_policies for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Owner and manager can update automation policies"
  on public.automation_policies for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Owner and manager can delete automation policies"
  on public.automation_policies for delete to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));
