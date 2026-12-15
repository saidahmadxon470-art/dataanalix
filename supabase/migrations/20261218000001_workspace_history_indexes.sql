-- Lists, history and the activity feed read the newest rows of one workspace, filtered by
-- row level security to the caller's own. These indexes keep that fast as history grows.
-- No new tables: projects, datasets, analysis_runs and charts already hold everything the
-- workspace screens show, and deleting a parent already deletes what depends on it.

create index projects_workspace_updated_idx on public.projects (workspace_id, updated_at desc);

create index datasets_workspace_created_idx on public.datasets (workspace_id, created_at desc);
-- Uploads of original files, for the activity feed (cleaned copies are listed by created_at).
create index datasets_workspace_uploaded_idx on public.datasets (workspace_id, uploaded_at desc)
  where uploaded_at is not null and parent_id is null;

create index analysis_runs_workspace_created_idx
  on public.analysis_runs (workspace_id, created_at desc);
-- "Failed" and "completed" are listed apart, newest first.
create index analysis_runs_workspace_status_idx
  on public.analysis_runs (workspace_id, status, created_at desc);

create index charts_workspace_created_idx on public.charts (workspace_id, created_at desc);

-- Replaced by the wider indexes above (same leading column, so nothing is lost).
drop index public.datasets_workspace_idx;
drop index public.analysis_runs_workspace_idx;
