-- What profiling found in a dataset's file. Written by the API, read by the owner.
--
-- A cache of facts about an unchanged file: it can be deleted and computed again. It quotes
-- some of the file's values, so it is private like the dataset and removed with it.

create table public.dataset_profiles (
  dataset_id uuid primary key,
  workspace_id uuid not null,
  -- The rules that produced it; a newer engine computes it again.
  version text not null check (char_length(version) between 1 and 50),
  content_sha256 text not null check (content_sha256 ~ '^[0-9a-f]{64}$'),
  profile jsonb not null check (jsonb_typeof(profile) = 'object'),
  created_at timestamptz not null default now(),
  foreign key (dataset_id, workspace_id)
    references public.datasets (id, workspace_id) on delete cascade
);

create index dataset_profiles_workspace_idx on public.dataset_profiles (workspace_id);

alter table public.dataset_profiles enable row level security;
revoke all on public.dataset_profiles from anon, authenticated;
grant select on public.dataset_profiles to authenticated;
grant insert, update on public.dataset_profiles to dataanalix_writer;
grant select, insert, update, delete on public.dataset_profiles to service_role;

create policy dataset_profiles_select on public.dataset_profiles for select to authenticated
  using (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
create policy dataset_profiles_insert on public.dataset_profiles for insert to dataanalix_writer
  with check (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
create policy dataset_profiles_update on public.dataset_profiles for update to dataanalix_writer
  using (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  )
  with check (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
