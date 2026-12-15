-- Verified results (Phase 16): one row for every independent check of a calculation.
--
-- A calculation is recorded in analysis_runs (what the engine returned). Verification is a
-- separate record: a second, independent calculation of the same numbers from the same file,
-- compared with what was stored. The record keeps the outcome of each check, the hashes of the
-- file and of the stored result at the time, and how long it took. It never keeps rows or cell
-- values of the dataset.
--
-- Written by the API's writer role only and never changed: a user cannot mark a result as
-- verified, and a verification cannot be edited afterwards. Users read their own.

create table public.result_verifications (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  dataset_id uuid not null,
  subject text not null check (subject in ('run', 'profile')),
  run_id uuid references public.analysis_runs (id) on delete cascade,
  message_id uuid references public.messages (id) on delete set null,
  plan_step integer check (plan_step between 1 and 50),
  operation text not null check (char_length(operation) between 1 and 100),
  status text not null
    check (status in ('verified', 'partially_verified', 'unverified', 'failed')),
  reason text check (reason is null or char_length(reason) <= 100),
  verifier_version text not null check (char_length(verifier_version) between 1 and 50),
  engine_version text not null check (char_length(engine_version) between 1 and 50),
  dataset_sha256 text not null check (char_length(dataset_sha256) = 64),
  result_sha256 text check (result_sha256 is null or char_length(result_sha256) = 64),
  checks jsonb not null default '[]'
    check (jsonb_typeof(checks) = 'array' and pg_column_size(checks) <= 65536),
  duration_ms integer not null check (duration_ms >= 0),
  created_at timestamptz not null default now(),
  check ((subject = 'run') = (run_id is not null)),
  foreign key (dataset_id, workspace_id)
    references public.datasets (id, workspace_id) on delete cascade
);

create index result_verifications_run_idx
  on public.result_verifications (run_id, created_at desc) where run_id is not null;
create index result_verifications_dataset_idx
  on public.result_verifications (dataset_id, created_at desc);
create index result_verifications_message_idx
  on public.result_verifications (message_id) where message_id is not null;

alter table public.result_verifications enable row level security;
revoke all on public.result_verifications from anon, authenticated;
grant select on public.result_verifications to authenticated;
grant insert (
  workspace_id, dataset_id, subject, run_id, message_id, plan_step, operation, status, reason,
  verifier_version, engine_version, dataset_sha256, result_sha256, checks, duration_ms
) on public.result_verifications to dataanalix_writer;

create policy result_verifications_select on public.result_verifications for select
  to authenticated
  using (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
create policy result_verifications_writer_insert on public.result_verifications for insert
  to dataanalix_writer
  with check (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );

-- Not even the server-side roles may edit a verification: a new check is a new row.
create function public.result_verifications_immutable() returns trigger
  language plpgsql
as $$
begin
  raise exception 'result verifications cannot be changed' using errcode = 'insufficient_privilege';
end;
$$;
create trigger result_verifications_no_update before update on public.result_verifications
  for each row execute function public.result_verifications_immutable();
