-- Saved charts: how to draw, never the numbers. Values are calculated from the dataset's file
-- each time a chart is opened, so a saved chart cannot disagree with its data.

create table public.charts (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  dataset_id uuid not null,
  name text not null check (char_length(btrim(name)) between 1 and 120),
  -- Chart type, columns, filters and labels, as the API's ChartConfig.
  config jsonb not null
    check (jsonb_typeof(config) = 'object' and pg_column_size(config) <= 65536),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  -- The dataset, and so the chart, belongs to one of the workspace's projects.
  foreign key (dataset_id, workspace_id)
    references public.datasets (id, workspace_id) on delete cascade
);

create index charts_dataset_idx on public.charts (dataset_id, updated_at desc);
create index charts_workspace_idx on public.charts (workspace_id, updated_at desc);

alter table public.charts enable row level security;
revoke all on public.charts from anon, authenticated;
grant select, delete on public.charts to authenticated;
grant insert (workspace_id, dataset_id, name, config), update (name, config)
  on public.charts to authenticated;
grant select, insert, update, delete on public.charts to service_role;

create policy charts_select on public.charts for select to authenticated
  using (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
create policy charts_insert on public.charts for insert to authenticated
  with check (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
create policy charts_update on public.charts for update to authenticated
  using (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  )
  with check (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
create policy charts_delete on public.charts for delete to authenticated
  using (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );

create trigger set_updated_at before update on public.charts
  for each row execute function private.set_updated_at();
create trigger write_audit_log after insert or update or delete on public.charts
  for each row execute function private.write_audit_log();
