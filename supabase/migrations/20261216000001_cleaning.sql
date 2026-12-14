-- Cleaned versions of datasets, and the history of how they were made.
--
-- A cleaned version is an ordinary dataset with its own file, so it is previewed, profiled,
-- downloaded and deleted like any other. Only the API's writer role can say what it came from.

alter table public.datasets
  add column parent_id uuid,
  -- In the same workspace. Deleting a dataset deletes what was made from it; each file is
  -- queued for removal by the existing trigger.
  add constraint datasets_parent_fkey foreign key (parent_id, workspace_id)
    references public.datasets (id, workspace_id) on delete cascade;

create index datasets_parent_idx on public.datasets (parent_id) where parent_id is not null;

grant insert (parent_id) on public.datasets to dataanalix_writer;

-- Cleaning runs are recorded in analysis_runs. Users can read theirs and nothing more.
grant insert on public.analysis_runs to dataanalix_writer;
create policy analysis_runs_insert on public.analysis_runs for insert to dataanalix_writer
  with check (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
