-- Phase 6: Messaging Integration schema
-- Tables: conversations, messages; links order_tasks.conversation_id

-- 1. Conversations
create table if not exists public.conversations (
  id uuid primary key default gen_random_uuid(),
  customer_id uuid references public.customers(id) on delete set null,
  channel text not null default 'whatsapp',
  external_thread_id text not null,
  status text not null default 'open'
    check (status in ('open', 'waiting_customer', 'human_takeover', 'closed')),
  unread_count integer not null default 0 check (unread_count >= 0),
  last_message_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (channel, external_thread_id)
);

create index if not exists idx_conversations_customer_id on public.conversations(customer_id);
create index if not exists idx_conversations_last_message_at on public.conversations(last_message_at desc);

drop trigger if exists trg_conversations_updated_at on public.conversations;
create trigger trg_conversations_updated_at
before update on public.conversations
for each row execute function public.set_updated_at();

-- Link order_tasks.conversation_id -> conversations(id)
alter table public.order_tasks
  drop constraint if exists fk_order_tasks_conversation_id;
alter table public.order_tasks
  add constraint fk_order_tasks_conversation_id
  foreign key (conversation_id) references public.conversations(id) on delete set null;
create index if not exists idx_order_tasks_conversation_id on public.order_tasks(conversation_id);

-- 2. Messages
create table if not exists public.messages (
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null references public.conversations(id) on delete cascade,
  order_task_id uuid references public.order_tasks(id) on delete set null,
  external_message_id text unique,
  direction text not null check (direction in ('inbound', 'outbound')),
  sender_type text not null check (sender_type in ('customer', 'agent', 'operator', 'system')),
  sender_id text,
  message_type text not null default 'text'
    check (message_type in ('text', 'audio', 'image', 'document', 'interactive', 'unsupported')),
  content jsonb not null default '{}'::jsonb,
  delivery_status text not null default 'received'
    check (delivery_status in ('received', 'queued', 'sent', 'delivered', 'read', 'failed', 'unsupported')),
  error_message text,
  received_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);

create index if not exists idx_messages_conversation_id
  on public.messages(conversation_id, received_at);
create index if not exists idx_messages_order_task_id
  on public.messages(order_task_id);

-- Enable RLS on Phase 6 tables
alter table public.conversations enable row level security;
alter table public.messages enable row level security;

-- RLS Policies
create policy "Authenticated dashboard roles can read conversations"
  on public.conversations for select to authenticated using (true);
create policy "Authenticated dashboard roles can insert conversations"
  on public.conversations for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
create policy "Authenticated dashboard roles can update conversations"
  on public.conversations for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));

create policy "Authenticated dashboard roles can read messages"
  on public.messages for select to authenticated using (true);
create policy "Authenticated dashboard roles can insert messages"
  on public.messages for insert to authenticated
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
create policy "Authenticated dashboard roles can update messages"
  on public.messages for update to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'))
  with check (((select auth.jwt()) -> 'app_metadata' ->> 'role') in ('owner', 'manager', 'staff'));
