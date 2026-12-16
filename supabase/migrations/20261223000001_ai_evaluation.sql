-- Phase 18: stored AI evaluation runs. Synthetic cases only: no customer data is ever stored here.
-- Administrators (the knowledge administrators list) read and add runs; nothing is ever changed
-- or deleted through the application, so the history stays as it was measured.
--
-- To undo: drop table public.evaluation_results, public.evaluation_runs;

create table public.evaluation_runs (
  id uuid primary key default gen_random_uuid(),
  created_by uuid references auth.users (id) on delete set null,
  label text not null default '' check (char_length(label) <= 120),
  mode text not null check (mode in ('scripted', 'real')),
  provider text not null check (char_length(provider) <= 60),
  model text check (char_length(model) <= 120),
  dataset_version text not null check (char_length(dataset_version) <= 40),
  passed integer not null check (passed >= 0),
  total integer not null check (total >= passed),
  meta jsonb not null check (pg_column_size(meta) <= 65536),
  summary jsonb not null check (pg_column_size(summary) <= 262144),
  started_at timestamptz not null,
  finished_at timestamptz not null,
  created_at timestamptz not null default now()
);
create index evaluation_runs_started on public.evaluation_runs (started_at desc);

create table public.evaluation_results (
  run_id uuid not null references public.evaluation_runs (id) on delete cascade,
  case_id text not null check (char_length(case_id) <= 40),
  case_version integer not null,
  suite text not null check (char_length(suite) <= 20),
  category text not null check (char_length(category) <= 40),
  language text not null check (language in ('en', 'uz')),
  difficulty text not null check (difficulty in ('easy', 'medium', 'hard')),
  question text not null check (char_length(question) <= 1000),
  status text not null check (status in ('passed', 'failed', 'error')),
  checks jsonb not null check (pg_column_size(checks) <= 32768),
  detail jsonb not null check (pg_column_size(detail) <= 32768),
  duration_ms double precision not null check (duration_ms >= 0),
  primary key (run_id, case_id)
);

alter table public.evaluation_runs enable row level security;
alter table public.evaluation_results enable row level security;
revoke all on public.evaluation_runs, public.evaluation_results from anon, authenticated;
grant select on public.evaluation_runs, public.evaluation_results to authenticated;
grant select, insert on public.evaluation_runs, public.evaluation_results to dataanalix_writer;

create policy evaluation_runs_select on public.evaluation_runs for select to authenticated
  using ((select public.is_knowledge_admin()));
create policy evaluation_results_select on public.evaluation_results for select to authenticated
  using ((select public.is_knowledge_admin()));

create policy evaluation_runs_writer_read on public.evaluation_runs for select to dataanalix_writer
  using (public.is_knowledge_admin());
create policy evaluation_runs_writer_add on public.evaluation_runs for insert to dataanalix_writer
  with check (public.is_knowledge_admin() and created_by = auth.uid());
create policy evaluation_results_writer_read on public.evaluation_results
  for select to dataanalix_writer using (public.is_knowledge_admin());
create policy evaluation_results_writer_add on public.evaluation_results
  for insert to dataanalix_writer
  with check (
    public.is_knowledge_admin()
    and exists (
      select 1 from public.evaluation_runs r where r.id = run_id and r.created_by = auth.uid()
    )
  );
