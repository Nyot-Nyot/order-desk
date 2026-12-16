-- Phase 4: Durable Workflow & Audit schema
-- Extends order_tasks and adds workflow_events, tool_executions, outbox_events, audit_logs

alter table public.order_tasks
  add column if not exists current_step text not null default 'intake',
  add column if not exists last_processed_event_id uuid,
  add column if not exists retry_count integer not null default 0 check (retry_count >= 0),
  add column if not exists expires_at timestamptz;

create index if not exists idx_order_tasks_expires_at
  on public.order_tasks(expires_at)
  where expires_at is not null;

-- 1. Workflow Events (idempotent event log)
create table if not exists public.workflow_events (
  id uuid primary key default gen_random_uuid(),
  order_task_id uuid not null references public.order_tasks(id) on delete cascade,
  event_type text not null,
  idempotency_key text not null unique,
  from_state text,
  to_state text,
  payload jsonb not null default '{}'::jsonb,
  status text not null default 'processed' check (status in ('pending', 'processed', 'failed')),
  error_message text,
  created_at timestamptz not null default now()
);

create index if not exists idx_workflow_events_order_task_id
  on public.workflow_events(order_task_id, created_at);

-- 2. Tool Executions
create table if not exists public.tool_executions (
  id uuid primary key default gen_random_uuid(),
  order_task_id uuid references public.order_tasks(id) on delete cascade,
  tool_name text not null,
  permission_category text not null,
  input_payload jsonb not null default '{}'::jsonb,
  output_payload jsonb not null default '{}'::jsonb,
  status text not null check (status in ('succeeded', 'failed', 'denied')),
  error_message text,
  executed_at timestamptz not null default now()
);

create index if not exists idx_tool_executions_order_task_id
  on public.tool_executions(order_task_id, executed_at);

-- 3. Transactional Outbox Events
create table if not exists public.outbox_events (
  id uuid primary key default gen_random_uuid(),
  order_task_id uuid references public.order_tasks(id) on delete cascade,
  event_type text not null,
  payload jsonb not null default '{}'::jsonb,
  status text not null default 'pending'
    check (status in ('pending', 'published', 'failed')),
  retry_count integer not null default 0 check (retry_count >= 0),
  next_retry_at timestamptz,
  published_at timestamptz,
  last_error text,
  created_at timestamptz not null default now()
);

create index if not exists idx_outbox_events_pending
  on public.outbox_events(status, next_retry_at, created_at);
create index if not exists idx_outbox_events_order_task_id
  on public.outbox_events(order_task_id);

-- 4. Audit Logs (append-only at application level)
create table if not exists public.audit_logs (
  id uuid primary key default gen_random_uuid(),
  order_task_id uuid references public.order_tasks(id) on delete set null,
  actor_type text not null check (actor_type in ('system', 'agent', 'user', 'customer')),
  actor_id text,
  action text not null,
  entity_type text not null,
  entity_id text not null,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_audit_logs_order_task_id
  on public.audit_logs(order_task_id, created_at);
create index if not exists idx_audit_logs_entity
  on public.audit_logs(entity_type, entity_id);

-- Enable RLS on all Phase 4 tables
alter table public.workflow_events enable row level security;
alter table public.tool_executions enable row level security;
alter table public.outbox_events enable row level security;
alter table public.audit_logs enable row level security;

-- RLS Policies
create policy "Authenticated dashboard roles can read workflow events"
  on public.workflow_events for select to authenticated using (true);
create policy "Authenticated dashboard roles can insert workflow events"
  on public.workflow_events for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));

create policy "Authenticated dashboard roles can read tool executions"
  on public.tool_executions for select to authenticated using (true);
create policy "Owner and manager can insert tool executions"
  on public.tool_executions for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

create policy "Authenticated dashboard roles can read outbox events"
  on public.outbox_events for select to authenticated using (true);
create policy "Owner and manager can insert outbox events"
  on public.outbox_events for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));
create policy "Owner and manager can update outbox events"
  on public.outbox_events for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager'));

-- Audit logs are append-only: read & insert only, no update/delete policies
create policy "Authenticated dashboard roles can read audit logs"
  on public.audit_logs for select to authenticated using (true);
create policy "Authenticated dashboard roles can append audit logs"
  on public.audit_logs for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
