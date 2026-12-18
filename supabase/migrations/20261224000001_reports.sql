-- Reports (Phase 20): PDF and Excel documents made from calculations that already exist.
--
-- A report is a snapshot. `content` keeps the numbers, labels, verification statuses and texts
-- the report shows (aggregated results only: never rows of a dataset), so a report still reads
-- the same after the history it came from is deleted. The two files are rendered from it and
-- kept in the private `reports` bucket.
--
-- Only the API's writer role creates a report: a user cannot forge one, or mark a number in it
-- as verified. Users read and delete their own. A finished report cannot be changed.

-- Deleted files are queued with the bucket they live in.
alter table public.file_deletions
  add column bucket text not null default 'datasets' check (bucket in ('datasets', 'reports'));

create table public.reports (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  dataset_id uuid not null,
  -- Written by the system: the folder of the report's files in storage.
  owner_id uuid not null references public.profiles (id) on delete cascade,
  kind text not null check (kind in ('sales', 'runs')),
  title text not null check (char_length(btrim(title)) between 1 and 120),
  language text not null check (language in ('en', 'uz')),
  status text not null default 'generating' check (status in ('generating', 'ready', 'failed')),
  -- The weakest status of the numbers in the report, as the verifier recorded them.
  verification_status text
    check (verification_status in ('verified', 'partially_verified', 'unverified', 'failed')),
  -- off: not asked or turned off; unavailable: the provider failed; withheld: the text held a
  -- number that is not in the results; written: shown, marked as AI-written.
  ai_state text not null default 'off'
    check (ai_state in ('off', 'unavailable', 'withheld', 'written')),
  content jsonb check (
    content is null or (jsonb_typeof(content) = 'object' and pg_column_size(content) <= 1048576)
  ),
  generator_version text check (char_length(generator_version) <= 50),
  pdf_path text unique,
  xlsx_path text unique,
  pdf_bytes integer check (pdf_bytes >= 0),
  xlsx_bytes integer check (xlsx_bytes >= 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  foreign key (dataset_id, workspace_id)
    references public.datasets (id, workspace_id) on delete cascade
);

create index reports_workspace_idx on public.reports (workspace_id, created_at desc);
create index reports_dataset_idx on public.reports (dataset_id, created_at desc);

create function private.set_report_owner() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  select w.owner_id into new.owner_id from public.workspaces w where w.id = new.workspace_id;
  return new;
end
$$;
revoke all on function private.set_report_owner() from public;

create trigger set_owner
  before insert or update of owner_id, workspace_id on public.reports
  for each row execute function private.set_report_owner();
create trigger set_updated_at before update on public.reports
  for each row execute function private.set_updated_at();
create trigger write_audit_log after insert or update or delete on public.reports
  for each row execute function private.write_audit_log();

-- Deleting a report, or the dataset it came from, queues its files for removal.
create function private.queue_report_files() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.file_deletions (storage_path, owner_id, bucket)
  select p, old.owner_id, 'reports'
  from unnest(array[old.pdf_path, old.xlsx_path]) as p
  where p is not null
  on conflict (storage_path) do nothing;
  return null;
end
$$;
revoke all on function private.queue_report_files() from public;

create trigger queue_report_files after delete on public.reports
  for each row execute function private.queue_report_files();

alter table public.reports enable row level security;
revoke all on public.reports from anon, authenticated;
grant select, delete on public.reports to authenticated;
grant insert (workspace_id, dataset_id, kind, title, language, pdf_path, xlsx_path)
  on public.reports to dataanalix_writer;
grant update (
  status, verification_status, ai_state, content, generator_version, pdf_bytes, xlsx_bytes
) on public.reports to dataanalix_writer;

create policy reports_select on public.reports for select to authenticated
  using (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
create policy reports_delete on public.reports for delete to authenticated
  using (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
create policy reports_writer_insert on public.reports for insert to dataanalix_writer
  with check (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
-- Only a report that is still being made can be written to: a finished one is a record.
create policy reports_writer_update on public.reports for update to dataanalix_writer
  using (
    status = 'generating'
    and workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  )
  with check (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );

-- The files. Private; each user's own folder; a file may only arrive for a report that is
-- being made, so the bucket cannot be used as free storage.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'reports', 'reports', false, 20971520,
  array['application/pdf', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet']
)
on conflict (id) do update set
  public = excluded.public,
  file_size_limit = excluded.file_size_limit,
  allowed_mime_types = excluded.allowed_mime_types;

create policy report_files_read on storage.objects for select to authenticated
  using (
    bucket_id = 'reports' and (storage.foldername(name))[1] = (select auth.uid())::text
  );

create policy report_files_write on storage.objects for insert to authenticated
  with check (
    bucket_id = 'reports'
    and (storage.foldername(name))[1] = (select auth.uid())::text
    and exists (
      select 1 from public.reports r
      where r.status = 'generating' and (r.pdf_path = objects.name or r.xlsx_path = objects.name)
    )
  );

create policy report_files_remove on storage.objects for delete to authenticated
  using (
    bucket_id = 'reports'
    and (storage.foldername(name))[1] = (select auth.uid())::text
    and not exists (
      select 1 from public.reports r where r.pdf_path = objects.name or r.xlsx_path = objects.name
    )
  );
