-- Run this once in the Supabase SQL editor
create table if not exists notes (
  id bigint generated always as identity primary key,
  content text not null,
  created_at timestamptz not null default now()
);

-- RLS on with no policies = only the service_role key can access it
alter table notes enable row level security;
