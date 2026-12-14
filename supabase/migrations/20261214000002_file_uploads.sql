-- Dataset files: upload metadata, a private storage bucket, and cleanup of deleted files.

-- Who may write what a file says about itself --------------------------------
--
-- The API switches to this role for the few statements that record an upload. It has the
-- same row level security as the user (it is a member of `authenticated` and the claims
-- stay set), plus the right to write system columns. Users cannot assume it: it is granted
-- to the API's login only, never to `authenticator`, which serves the Data API.

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'dataanalix_writer') then
    create role dataanalix_writer nologin nobypassrls;
  end if;
end
$$;

grant authenticated to dataanalix_writer;
grant dataanalix_writer to dataanalix_api;

-- Metadata --------------------------------------------------------------------

alter table public.datasets
  add column owner_id uuid references public.profiles (id) on delete cascade,
  add column uploaded_at timestamptz,
  add column content_sha256 text check (content_sha256 ~ '^[0-9a-f]{64}$'),
  -- Filled by profiling in a later phase.
  add column column_names jsonb check (jsonb_typeof(column_names) = 'array');

update public.datasets d set owner_id = w.owner_id
  from public.workspaces w where w.id = d.workspace_id;

alter table public.datasets alter column owner_id set not null;

alter table public.datasets
  drop constraint datasets_source_format_check,
  add constraint datasets_source_format_check check (source_format in ('csv', 'xlsx')),
  drop constraint datasets_status_check,
  add constraint datasets_status_check
    check (status in ('pending', 'uploading', 'ready', 'failed'));

-- The owner is the workspace's owner, whatever the statement says.
create function private.set_dataset_owner() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  select w.owner_id into new.owner_id from public.workspaces w where w.id = new.workspace_id;
  return new;
end
$$;

revoke all on function private.set_dataset_owner() from public;

create trigger set_owner
  before insert or update of owner_id, workspace_id on public.datasets
  for each row execute function private.set_dataset_owner();

grant insert (source_format, status, storage_path, content_sha256),
  update (status, size_bytes, content_sha256, uploaded_at)
  on public.datasets to dataanalix_writer;

-- Files waiting to be removed from storage ------------------------------------
--
-- Deleting a row (directly, or with its project or workspace) records the file here in the
-- same transaction. The API removes the file and then this record; if storage is down the
-- record stays and is retried. Nothing else remembers the path.

create table public.file_deletions (
  storage_path text primary key,
  owner_id uuid not null,
  created_at timestamptz not null default now()
);

alter table public.file_deletions enable row level security;
revoke all on public.file_deletions from anon, authenticated;
grant select, delete on public.file_deletions to dataanalix_writer;
grant select, insert, delete on public.file_deletions to service_role;

create policy file_deletions_select on public.file_deletions for select to dataanalix_writer
  using (owner_id = (select auth.uid()));
create policy file_deletions_delete on public.file_deletions for delete to dataanalix_writer
  using (owner_id = (select auth.uid()));

create function private.queue_file_deletion() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.file_deletions (storage_path, owner_id)
  values (old.storage_path, old.owner_id)
  on conflict (storage_path) do nothing;
  return null;
end
$$;

revoke all on function private.queue_file_deletion() from public;

create trigger queue_file_deletion
  after delete on public.datasets
  for each row when (old.storage_path is not null)
  execute function private.queue_file_deletion();

-- Storage ---------------------------------------------------------------------
--
-- Private bucket. Paths are `<owner>/<project>/<dataset>/original.<ext>`, made by the API.
-- The bucket limit is the ceiling; MAX_UPLOAD_MB can only lower it.

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'datasets', 'datasets', false, 52428800,
  array['text/csv', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet']
)
on conflict (id) do update set
  public = excluded.public,
  file_size_limit = excluded.file_size_limit,
  allowed_mime_types = excluded.allowed_mime_types;

create policy dataset_files_read on storage.objects for select to authenticated
  using (
    bucket_id = 'datasets' and (storage.foldername(name))[1] = (select auth.uid())::text
  );

-- Only a path the API has just registered can be written, so a user's own token cannot be
-- used to put unchecked files into the bucket.
create policy dataset_files_write on storage.objects for insert to authenticated
  with check (
    bucket_id = 'datasets'
    and (storage.foldername(name))[1] = (select auth.uid())::text
    and exists (
      select 1 from public.datasets d
      where d.storage_path = objects.name and d.status = 'uploading'
    )
  );

-- There is no update policy: an original file is never changed. A file can be removed only
-- once no dataset refers to it.
create policy dataset_files_remove on storage.objects for delete to authenticated
  using (
    bucket_id = 'datasets'
    and (storage.foldername(name))[1] = (select auth.uid())::text
    and not exists (select 1 from public.datasets d where d.storage_path = objects.name)
  );
