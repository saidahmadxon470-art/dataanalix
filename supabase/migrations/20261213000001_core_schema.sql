-- Core tables, indexes, grants and row level security.
--
-- Ownership model: a user owns workspaces; everything else belongs to a workspace.
-- Child rows repeat workspace_id and use composite foreign keys, so a row can never
-- point at a parent in a different workspace. Every policy resolves to one question:
-- "is this workspace mine?"

create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  display_name text check (char_length(display_name) between 1 and 80),
  locale text not null default 'uz' check (locale in ('uz', 'en')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.workspaces (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  name text not null check (char_length(btrim(name)) between 1 and 120),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.projects (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces (id) on delete cascade,
  name text not null check (char_length(btrim(name)) between 1 and 120),
  description text check (char_length(description) <= 2000),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (id, workspace_id)
);

create table public.datasets (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  project_id uuid not null,
  name text not null check (char_length(btrim(name)) between 1 and 120),
  description text check (char_length(description) <= 2000),
  source_format text not null default 'csv' check (source_format = 'csv'),
  original_filename text check (char_length(original_filename) between 1 and 255),
  size_bytes bigint check (size_bytes between 1 and 52428800),
  -- The columns below are written by the system (upload phase), never by users.
  status text not null default 'pending' check (status in ('pending', 'ready', 'failed')),
  storage_path text unique,
  row_count bigint check (row_count >= 0),
  column_count integer check (column_count >= 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (id, workspace_id),
  foreign key (project_id, workspace_id)
    references public.projects (id, workspace_id) on delete cascade
);

create table public.analysis_runs (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  dataset_id uuid not null,
  operation text not null check (char_length(operation) between 1 and 100),
  operation_version text not null check (char_length(operation_version) between 1 and 50),
  parameters jsonb not null default '{}' check (jsonb_typeof(parameters) = 'object'),
  status text not null default 'queued'
    check (status in ('queued', 'running', 'succeeded', 'failed')),
  result jsonb,
  warnings jsonb not null default '[]' check (jsonb_typeof(warnings) = 'array'),
  error_message text,
  started_at timestamptz,
  finished_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (finished_at is null or started_at is null or finished_at >= started_at),
  foreign key (dataset_id, workspace_id)
    references public.datasets (id, workspace_id) on delete cascade
);

create table public.conversations (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  project_id uuid not null,
  title text not null check (char_length(btrim(title)) between 1 and 200),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (id, workspace_id),
  foreign key (project_id, workspace_id)
    references public.projects (id, workspace_id) on delete cascade
);

create table public.messages (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  conversation_id uuid not null,
  role text not null default 'user' check (role in ('user', 'assistant', 'system')),
  content text not null check (char_length(content) between 1 and 100000),
  created_at timestamptz not null default now(),
  foreign key (conversation_id, workspace_id)
    references public.conversations (id, workspace_id) on delete cascade
);

create table public.usage_events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  workspace_id uuid references public.workspaces (id) on delete set null,
  event_type text not null check (char_length(event_type) between 1 and 100),
  quantity numeric not null default 1 check (quantity >= 0),
  metadata jsonb not null default '{}' check (jsonb_typeof(metadata) = 'object'),
  created_at timestamptz not null default now()
);

-- Append-only. No foreign keys: the trail must survive deletion of what it describes.
create table public.audit_logs (
  id uuid primary key default gen_random_uuid(),
  actor_id uuid,
  workspace_id uuid,
  action text not null check (action in ('insert', 'update', 'delete')),
  table_name text not null,
  record_id uuid not null,
  created_at timestamptz not null default now()
);

create index workspaces_owner_idx on public.workspaces (owner_id, created_at desc);
create index projects_workspace_idx on public.projects (workspace_id, created_at desc);
create index datasets_project_idx on public.datasets (project_id, created_at desc);
create index datasets_workspace_idx on public.datasets (workspace_id);
create index analysis_runs_dataset_idx on public.analysis_runs (dataset_id, created_at desc);
create index analysis_runs_workspace_idx on public.analysis_runs (workspace_id);
create index analysis_runs_pending_idx on public.analysis_runs (created_at)
  where status in ('queued', 'running');
create index conversations_project_idx on public.conversations (project_id, created_at desc);
create index conversations_workspace_idx on public.conversations (workspace_id);
create index messages_conversation_idx on public.messages (conversation_id, created_at);
create index messages_workspace_idx on public.messages (workspace_id);
create index usage_events_user_idx on public.usage_events (user_id, created_at desc);
create index usage_events_workspace_idx on public.usage_events (workspace_id);
create index audit_logs_actor_idx on public.audit_logs (actor_id, created_at desc);

-- Row level security --------------------------------------------------------

alter table public.profiles enable row level security;
alter table public.workspaces enable row level security;
alter table public.projects enable row level security;
alter table public.datasets enable row level security;
alter table public.analysis_runs enable row level security;
alter table public.conversations enable row level security;
alter table public.messages enable row level security;
alter table public.usage_events enable row level security;
alter table public.audit_logs enable row level security;

-- Start from nothing, whatever the project's default privileges are.
revoke all on
  public.profiles, public.workspaces, public.projects, public.datasets,
  public.analysis_runs, public.conversations, public.messages,
  public.usage_events, public.audit_logs
from anon, authenticated;

-- Column lists keep ids, parents, timestamps and system-written values out of reach.
-- A missing grant means the action is denied, whatever the policies say.
grant select on public.profiles to authenticated;
grant update (display_name, locale) on public.profiles to authenticated;

grant select, delete on public.workspaces to authenticated;
grant insert (name), update (name) on public.workspaces to authenticated;

grant select, delete on public.projects to authenticated;
grant insert (workspace_id, name, description), update (name, description)
  on public.projects to authenticated;

grant select, delete on public.datasets to authenticated;
grant insert (workspace_id, project_id, name, description, original_filename, size_bytes),
  update (name, description)
  on public.datasets to authenticated;

grant select, delete on public.conversations to authenticated;
grant insert (workspace_id, project_id, title), update (title)
  on public.conversations to authenticated;

grant select, delete on public.messages to authenticated;
grant insert (workspace_id, conversation_id, content) on public.messages to authenticated;

-- Written by the system only; users may read their own.
grant select on public.analysis_runs, public.usage_events, public.audit_logs to authenticated;

-- The server-side admin role keeps full access (it bypasses RLS; never give it to a browser).
grant select, insert, update, delete on
  public.profiles, public.workspaces, public.projects, public.datasets,
  public.analysis_runs, public.conversations, public.messages, public.usage_events
to service_role;
grant select, insert on public.audit_logs to service_role;

-- `(select auth.uid())` is evaluated once per statement instead of once per row.
create policy profiles_select on public.profiles for select to authenticated
  using (id = (select auth.uid()));
create policy profiles_update on public.profiles for update to authenticated
  using (id = (select auth.uid()))
  with check (id = (select auth.uid()));

create policy workspaces_select on public.workspaces for select to authenticated
  using (owner_id = (select auth.uid()));
create policy workspaces_insert on public.workspaces for insert to authenticated
  with check (owner_id = (select auth.uid()));
create policy workspaces_update on public.workspaces for update to authenticated
  using (owner_id = (select auth.uid()))
  with check (owner_id = (select auth.uid()));
create policy workspaces_delete on public.workspaces for delete to authenticated
  using (owner_id = (select auth.uid()));

-- Workspace-scoped tables. Adding team members later means changing only these predicates.
do $$
declare
  t text;
  mine constant text :=
    'workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))';
begin
  foreach t in array array['projects', 'datasets', 'conversations'] loop
    execute format('create policy %I on public.%I for select to authenticated using (%s)',
      t || '_select', t, mine);
    execute format('create policy %I on public.%I for insert to authenticated with check (%s)',
      t || '_insert', t, mine);
    execute format(
      'create policy %I on public.%I for update to authenticated using (%s) with check (%s)',
      t || '_update', t, mine, mine);
    execute format('create policy %I on public.%I for delete to authenticated using (%s)',
      t || '_delete', t, mine);
  end loop;

  execute format('create policy messages_select on public.messages for select to authenticated using (%s)', mine);
  execute format('create policy messages_insert on public.messages for insert to authenticated with check (role = ''user'' and %s)', mine);
  execute format('create policy messages_delete on public.messages for delete to authenticated using (%s)', mine);

  execute format('create policy analysis_runs_select on public.analysis_runs for select to authenticated using (%s)', mine);
end
$$;

create policy usage_events_select on public.usage_events for select to authenticated
  using (user_id = (select auth.uid()));
create policy audit_logs_select on public.audit_logs for select to authenticated
  using (actor_id = (select auth.uid()));
