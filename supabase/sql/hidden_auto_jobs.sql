-- Run once in Supabase SQL Editor. Suppresses automatic postings across refreshes.
create table if not exists public.hidden_auto_jobs (
  job_id text primary key,
  apply_url text not null,
  company text,
  title text,
  hidden_at timestamptz not null default now()
);
alter table public.hidden_auto_jobs enable row level security;
revoke all on public.hidden_auto_jobs from anon, authenticated;
grant usage on schema public to service_role;
grant select, insert, update, delete on public.hidden_auto_jobs to service_role;
create index if not exists hidden_auto_jobs_url_idx on public.hidden_auto_jobs (apply_url);
-- Never grant public insert/delete access. Admin-only modifications use Edge Function.
