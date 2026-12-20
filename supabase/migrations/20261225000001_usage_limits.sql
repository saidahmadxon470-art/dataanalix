-- Phase 21: usage and limits.
--
-- One row of `usage_events` is one operation. It is written as "reserved" before the work starts
-- (that is when a limit is checked, under a lock, so parallel requests cannot all pass), and
-- becomes "settled" with the real numbers or "released" when the work never really started.
-- Limits are rows, not code: plans have limits, a user may have an override, and every change an
-- administrator makes is kept in `limit_changes`.
--
-- Windows are UTC days and months. They are cut from the time the operation was reserved.
-- Nothing here stores prompts, answers or dataset contents.

-- Usage events grow the columns the new accounting needs --------------------------------------

alter table public.usage_events
  add column state text not null default 'settled'
    check (state in ('reserved', 'settled', 'released')),
  add column cost_micros bigint check (cost_micros is null or cost_micros >= 0),
  add column cost_basis text check (cost_basis in ('estimated', 'confirmed', 'unknown')),
  add column provider_request_id text
    check (provider_request_id is null or char_length(provider_request_id) <= 200),
  add constraint usage_events_cost_consistent check (
    (cost_basis is null and cost_micros is null)
    or (cost_basis = 'unknown' and cost_micros is null)
    or (cost_basis in ('estimated', 'confirmed') and cost_micros is not null)
  );

-- The same provider request is never recorded twice for a user (it is also the key a later
-- import of confirmed provider billing would match on).
create unique index usage_events_provider_request_uidx
  on public.usage_events (user_id, provider_request_id) where provider_request_id is not null;
-- The operator-wide daily count of AI calls.
create index usage_events_type_time_idx
  on public.usage_events (event_type, created_at desc) where state <> 'released';

-- Only the functions below write usage; the API's writer role no longer inserts rows itself.
revoke insert on public.usage_events from dataanalix_writer;
drop policy usage_events_insert on public.usage_events;

-- Plans, metrics and limits -------------------------------------------------------------------

create table public.plans (
  id text primary key check (id ~ '^[a-z][a-z0-9_]{1,30}$'),
  name text not null check (char_length(name) between 1 and 60),
  -- Only an active plan can be given to a user. Paid plans exist as rows and stay inactive.
  active boolean not null default false,
  -- A plan with no row for some limit takes the one of the plan it is based on.
  base_plan_id text references public.plans (id),
  created_at timestamptz not null default now()
);

-- What can be limited. `window` metrics are counted per day and per month from usage_events;
-- `total` metrics count what exists now; `each` metrics cap one operation.
create table public.usage_metrics (
  metric text primary key,
  kind text not null check (kind in ('window', 'total', 'each')),
  event_type text,
  aggregate text check (aggregate in ('count', 'sum')),
  unit text not null check (unit in ('requests', 'tokens', 'bytes', 'runs', 'reports', 'files', 'items')),
  sort integer not null
);

create table public.plan_limits (
  plan_id text not null references public.plans (id) on delete cascade,
  metric text not null references public.usage_metrics (metric),
  period text not null check (period in ('day', 'month', 'total', 'each')),
  -- NULL is "no limit" (stated, not forgotten); 0 switches the thing off.
  limit_value bigint check (limit_value is null or limit_value >= 0),
  primary key (plan_id, metric, period)
);

create table public.user_plans (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  plan_id text not null references public.plans (id),
  changed_at timestamptz not null default now(),
  changed_by uuid
);

create table public.user_limit_overrides (
  user_id uuid not null references public.profiles (id) on delete cascade,
  metric text not null references public.usage_metrics (metric),
  period text not null check (period in ('day', 'month', 'total', 'each')),
  limit_value bigint check (limit_value is null or limit_value >= 0),
  reason text not null check (char_length(reason) between 3 and 500),
  set_by uuid not null,
  set_at timestamptz not null default now(),
  primary key (user_id, metric, period)
);

-- Append-only trail of what administrators changed. No foreign keys: it outlives what it describes.
create table public.limit_changes (
  id uuid primary key default gen_random_uuid(),
  actor_id uuid not null,
  scope text not null check (scope in ('plan', 'user')),
  plan_id text,
  target_user_id uuid,
  metric text not null,
  period text not null,
  action text not null check (action in ('set', 'clear')),
  before jsonb,
  after jsonb,
  reason text not null,
  created_at timestamptz not null default now()
);
create index limit_changes_time_idx on public.limit_changes (created_at desc);
create index limit_changes_target_idx on public.limit_changes (target_user_id, created_at desc);

-- Price of one million tokens, in millionths of a currency unit. Operator-managed: a new price is
-- a new row with a later effective_from. `verified` stays false until someone has checked it
-- against the provider's own price list.
create table public.model_prices (
  id uuid primary key default gen_random_uuid(),
  provider text not null check (char_length(provider) between 1 and 60),
  model text not null check (char_length(model) between 1 and 120),
  currency text not null default 'USD' check (currency ~ '^[A-Z]{3}$'),
  input_micros_per_mtok bigint not null check (input_micros_per_mtok >= 0),
  output_micros_per_mtok bigint not null check (output_micros_per_mtok >= 0),
  effective_from timestamptz not null default now(),
  verified boolean not null default false,
  source text not null check (char_length(source) between 3 and 300),
  created_at timestamptz not null default now(),
  unique (provider, model, effective_from)
);

-- A limit must use a period that fits its metric.
create function public.check_limit_period() returns trigger
  language plpgsql set search_path = ''
as $$
declare v_kind text;
begin
  select m.kind into v_kind from public.usage_metrics m where m.metric = new.metric;
  if not (
    (v_kind = 'window' and new.period in ('day', 'month'))
    or (v_kind = 'total' and new.period = 'total')
    or (v_kind = 'each' and new.period = 'each')
  ) then
    raise exception 'period % does not fit metric %', new.period, new.metric using errcode = '23514';
  end if;
  return new;
end;
$$;
create trigger plan_limits_period before insert or update on public.plan_limits
  for each row execute function public.check_limit_period();
create trigger user_limit_overrides_period before insert or update on public.user_limit_overrides
  for each row execute function public.check_limit_period();

create function public.check_plan_active() returns trigger
  language plpgsql set search_path = ''
as $$
begin
  if not exists (select 1 from public.plans p where p.id = new.plan_id and p.active) then
    raise exception 'plan % is not active', new.plan_id using errcode = '23514';
  end if;
  return new;
end;
$$;
create trigger user_plans_active before insert or update on public.user_plans
  for each row execute function public.check_plan_active();

-- Seed: the free beta ---------------------------------------------------------------------------
-- Sized from what the system can bear and what the AI costs (docs/usage.md has the arithmetic).

insert into public.plans (id, name, active, base_plan_id) values
  ('free_beta', 'Free beta', true, null),
  ('pro', 'Pro', false, 'free_beta'),
  ('enterprise', 'Enterprise', false, 'pro');

insert into public.usage_metrics (metric, kind, event_type, aggregate, unit, sort) values
  ('ai_requests', 'window', 'ai_completion', 'count', 'requests', 10),
  ('ai_tokens', 'window', 'ai_completion', 'sum', 'tokens', 20),
  ('analyses', 'window', 'analysis_run', 'count', 'runs', 30),
  ('reports', 'window', 'report', 'count', 'reports', 40),
  ('uploads', 'window', 'dataset_upload', 'count', 'files', 50),
  ('upload_bytes', 'window', 'dataset_upload', 'sum', 'bytes', 60),
  ('file_bytes', 'each', 'dataset_upload', 'sum', 'bytes', 70),
  ('projects', 'total', null, null, 'items', 80),
  ('datasets', 'total', null, null, 'items', 90);

insert into public.plan_limits (plan_id, metric, period, limit_value) values
  ('free_beta', 'ai_requests', 'day', 30),
  ('free_beta', 'ai_requests', 'month', 400),
  ('free_beta', 'ai_tokens', 'day', 200000),
  ('free_beta', 'ai_tokens', 'month', 2000000),
  ('free_beta', 'analyses', 'day', 300),
  ('free_beta', 'analyses', 'month', 5000),
  ('free_beta', 'reports', 'day', 10),
  ('free_beta', 'reports', 'month', 100),
  ('free_beta', 'uploads', 'day', 20),
  ('free_beta', 'uploads', 'month', 200),
  ('free_beta', 'upload_bytes', 'day', 209715200),
  ('free_beta', 'upload_bytes', 'month', 1073741824),
  ('free_beta', 'file_bytes', 'each', 26214400),
  ('free_beta', 'projects', 'total', 20),
  ('free_beta', 'datasets', 'total', 100);

insert into public.model_prices
  (provider, model, input_micros_per_mtok, output_micros_per_mtok, verified, source)
values
  ('openai', 'gpt-4.1', 2000000, 8000000, false,
   'List price noted 2026-12-20 from memory; not yet checked against the provider price list');

-- Row level security ----------------------------------------------------------------------------

alter table public.plans enable row level security;
alter table public.usage_metrics enable row level security;
alter table public.plan_limits enable row level security;
alter table public.user_plans enable row level security;
alter table public.user_limit_overrides enable row level security;
alter table public.limit_changes enable row level security;
alter table public.model_prices enable row level security;

revoke all on public.plans, public.usage_metrics, public.plan_limits, public.user_plans,
  public.user_limit_overrides, public.limit_changes, public.model_prices from anon, authenticated;

-- What a plan allows is not secret; a user may see plans and their own plan and overrides.
grant select on public.plans, public.usage_metrics, public.plan_limits to authenticated;
grant select on public.user_plans, public.user_limit_overrides to authenticated;
create policy plans_read on public.plans for select to authenticated using (true);
create policy usage_metrics_read on public.usage_metrics for select to authenticated using (true);
create policy plan_limits_read on public.plan_limits for select to authenticated using (true);
create policy user_plans_own on public.user_plans for select to authenticated
  using (user_id = (select auth.uid()));
create policy user_limit_overrides_own on public.user_limit_overrides for select to authenticated
  using (user_id = (select auth.uid()));
-- limit_changes: no grant and no policy for anyone but the functions below.

-- Prices are the operator's business: only the API's writer role reads them.
grant select on public.model_prices to dataanalix_writer;
create policy model_prices_read on public.model_prices for select to dataanalix_writer using (true);

grant select, insert, update, delete on public.plans, public.usage_metrics, public.plan_limits,
  public.user_plans, public.user_limit_overrides, public.limit_changes, public.model_prices
  to service_role;

-- Administrators ----------------------------------------------------------------------------------
-- The same list as the knowledge base for now (public.knowledge_admins); a general administrator
-- list belongs to the later admin phase.

create function public.is_usage_admin() returns boolean
  language sql stable security definer set search_path = ''
as $$
  select exists (select 1 from public.knowledge_admins where user_id = (select auth.uid()));
$$;
revoke all on function public.is_usage_admin() from public, anon;
grant execute on function public.is_usage_admin() to authenticated, dataanalix_writer;

-- Windows and limits ------------------------------------------------------------------------------

create function public.usage_period_start(p_period text, p_at timestamptz) returns timestamptz
  language sql immutable set search_path = ''
as $$
  select case p_period
    when 'day' then date_trunc('day', p_at at time zone 'utc') at time zone 'utc'
    when 'month' then date_trunc('month', p_at at time zone 'utc') at time zone 'utc'
  end;
$$;

create function public.usage_period_end(p_period text, p_at timestamptz) returns timestamptz
  language sql immutable set search_path = ''
as $$
  select case p_period
    when 'day' then (date_trunc('day', p_at at time zone 'utc') + interval '1 day') at time zone 'utc'
    when 'month' then (date_trunc('month', p_at at time zone 'utc') + interval '1 month') at time zone 'utc'
  end;
$$;

-- The limit that applies to a user: their override, else their plan, else the plan it is based on.
create function public.usage_limits_of(p_user uuid)
  returns table (metric text, period text, limit_value bigint, source text)
  language sql stable security definer set search_path = ''
as $$
  with recursive chain (plan_id, depth) as (
    select coalesce((select up.plan_id from public.user_plans up where up.user_id = p_user),
                    'free_beta'), 0
    union all
    select p.base_plan_id, c.depth + 1
    from chain c join public.plans p on p.id = c.plan_id
    where p.base_plan_id is not null and c.depth < 5
  ), candidates as (
    select o.metric, o.period, o.limit_value, 'override'::text as source, -1 as rank
    from public.user_limit_overrides o where o.user_id = p_user
    union all
    select l.metric, l.period, l.limit_value, 'plan'::text, c.depth
    from chain c join public.plan_limits l on l.plan_id = c.plan_id
  )
  select distinct on (cand.metric, cand.period)
    cand.metric, cand.period, cand.limit_value, cand.source
  from candidates cand
  order by cand.metric, cand.period, cand.rank;
$$;
revoke all on function public.usage_limits_of(uuid) from public, anon, authenticated;

create function public.usage_used(p_user uuid, p_metric text, p_period text, p_at timestamptz)
  returns bigint
  language plpgsql stable security definer set search_path = ''
as $$
declare
  m public.usage_metrics;
  v_start timestamptz;
  v_end timestamptz;
  v_used bigint;
begin
  select * into m from public.usage_metrics um where um.metric = p_metric;
  if m.kind = 'each' then
    return null;
  elsif m.kind = 'total' then
    if p_metric = 'projects' then
      select count(*) into v_used from public.projects p
        join public.workspaces w on w.id = p.workspace_id where w.owner_id = p_user;
    else
      select count(*) into v_used from public.datasets d
        join public.workspaces w on w.id = d.workspace_id where w.owner_id = p_user;
    end if;
    return v_used;
  end if;
  v_start := public.usage_period_start(p_period, p_at);
  v_end := public.usage_period_end(p_period, p_at);
  if m.aggregate = 'count' then
    select count(*) into v_used from public.usage_events e
    where e.user_id = p_user and e.event_type = m.event_type and e.state <> 'released'
      and e.created_at >= v_start and e.created_at < v_end;
  else
    select coalesce(sum(e.quantity), 0)::bigint into v_used from public.usage_events e
    where e.user_id = p_user and e.event_type = m.event_type and e.state <> 'released'
      and e.created_at >= v_start and e.created_at < v_end;
  end if;
  return v_used;
end;
$$;
revoke all on function public.usage_used(uuid, text, text, timestamptz)
  from public, anon, authenticated;

-- Reserve, settle, release ------------------------------------------------------------------------

-- Checks every limit of this kind of operation and, only if all pass, records the reservation.
-- The check and the insert happen under one lock per user, so parallel requests are counted one
-- after the other. A refusal records nothing. p_at exists so tests can place an operation in time.
create function public.usage_reserve(
  p_event_type text,
  p_quantity bigint,
  p_workspace uuid,
  p_metadata jsonb,
  p_global_limit bigint default null,
  p_at timestamptz default now()
) returns table (
  event_id uuid, allowed boolean, hit_metric text, hit_period text,
  hit_used bigint, hit_limit bigint, hit_resets_at timestamptz
)
  language plpgsql security definer set search_path = ''
as $$
declare
  v_user uuid := auth.uid();
  r record;
  v_used bigint;
  v_delta bigint;
  v_global bigint;
  v_id uuid;
begin
  if v_user is null then
    raise exception 'not signed in' using errcode = '42501';
  end if;
  if p_quantity < 0 then
    raise exception 'quantity must not be negative' using errcode = '22023';
  end if;
  if p_workspace is not null and not exists (
    select 1 from public.workspaces w where w.id = p_workspace and w.owner_id = v_user
  ) then
    raise exception 'workspace not found' using errcode = '42501';
  end if;

  -- The operator-wide ceiling first (always before the user lock, so the order is the same
  -- everywhere and cannot deadlock).
  if p_global_limit is not null and p_event_type = 'ai_completion' then
    perform pg_advisory_xact_lock(hashtextextended('usage:global:' || p_event_type, 0));
    select count(*) into v_global from public.usage_events e
    where e.event_type = p_event_type and e.state <> 'released'
      and e.created_at >= public.usage_period_start('day', p_at)
      and e.created_at < public.usage_period_end('day', p_at);
    if v_global >= p_global_limit then
      return query select null::uuid, false, 'ai_global'::text, 'day'::text, v_global,
        p_global_limit, public.usage_period_end('day', p_at);
      return;
    end if;
  end if;

  perform pg_advisory_xact_lock(hashtextextended('usage:' || v_user::text, 0));

  for r in
    select l.metric, l.period, l.limit_value, m.kind, m.aggregate
    from public.usage_limits_of(v_user) l
    join public.usage_metrics m on m.metric = l.metric
    where m.event_type = p_event_type and m.kind in ('window', 'each')
      and l.limit_value is not null
    order by m.sort, l.period
  loop
    if r.kind = 'each' then
      if p_quantity > r.limit_value then
        return query select null::uuid, false, r.metric, r.period, p_quantity, r.limit_value,
          null::timestamptz;
        return;
      end if;
    else
      v_delta := case r.aggregate when 'count' then 1 else p_quantity end;
      v_used := public.usage_used(v_user, r.metric, r.period, p_at);
      if v_used + v_delta > r.limit_value then
        return query select null::uuid, false, r.metric, r.period, v_used, r.limit_value,
          public.usage_period_end(r.period, p_at);
        return;
      end if;
    end if;
  end loop;

  insert into public.usage_events (user_id, workspace_id, event_type, quantity, metadata, state,
                                   created_at)
  values (v_user, p_workspace, p_event_type, p_quantity, coalesce(p_metadata, '{}'), 'reserved',
          p_at)
  returning id into v_id;
  return query select v_id, true, null::text, null::text, null::bigint, null::bigint,
    null::timestamptz;
end;
$$;
revoke all on function public.usage_reserve(text, bigint, uuid, jsonb, bigint, timestamptz)
  from public, anon, authenticated;
grant execute on function public.usage_reserve(text, bigint, uuid, jsonb, bigint, timestamptz)
  to dataanalix_writer;

-- Turns a reservation into what really happened. A reservation can be settled once; asking again
-- changes nothing and answers false. A NULL quantity keeps the reserved amount.
create function public.usage_settle(
  p_event uuid, p_quantity bigint, p_metadata jsonb,
  p_cost_micros bigint, p_cost_basis text, p_request_id text
) returns boolean
  language plpgsql security definer set search_path = ''
as $$
declare
  v_user uuid := auth.uid();
  v_rows integer;
begin
  if v_user is null then
    raise exception 'not signed in' using errcode = '42501';
  end if;
  begin
    update public.usage_events e
    set state = 'settled', quantity = coalesce(p_quantity, e.quantity),
        metadata = e.metadata || coalesce(p_metadata, '{}'),
        cost_micros = p_cost_micros, cost_basis = p_cost_basis,
        provider_request_id = p_request_id
    where e.id = p_event and e.user_id = v_user and e.state = 'reserved';
    get diagnostics v_rows = row_count;
  exception when unique_violation then
    -- The provider already reported this request id: keep one record of it.
    update public.usage_events e
    set state = 'settled', quantity = coalesce(p_quantity, e.quantity),
        metadata = e.metadata || coalesce(p_metadata, '{}') || '{"duplicate_request_id": true}',
        cost_micros = p_cost_micros, cost_basis = p_cost_basis
    where e.id = p_event and e.user_id = v_user and e.state = 'reserved';
    get diagnostics v_rows = row_count;
  end;
  return v_rows = 1;
end;
$$;
revoke all on function public.usage_settle(uuid, bigint, jsonb, bigint, text, text)
  from public, anon, authenticated;
grant execute on function public.usage_settle(uuid, bigint, jsonb, bigint, text, text)
  to dataanalix_writer;

-- The work never really started: the reservation stops counting (the row stays as a trace).
create function public.usage_release(p_event uuid, p_metadata jsonb) returns boolean
  language plpgsql security definer set search_path = ''
as $$
declare
  v_rows integer;
begin
  if auth.uid() is null then
    raise exception 'not signed in' using errcode = '42501';
  end if;
  update public.usage_events e
  set state = 'released', metadata = e.metadata || coalesce(p_metadata, '{}')
  where e.id = p_event and e.user_id = auth.uid() and e.state = 'reserved';
  get diagnostics v_rows = row_count;
  return v_rows = 1;
end;
$$;
revoke all on function public.usage_release(uuid, jsonb) from public, anon, authenticated;
grant execute on function public.usage_release(uuid, jsonb) to dataanalix_writer;

-- Limits on what exists (projects, datasets) --------------------------------------------------------
-- A trigger, so the Data API and the server are held to the same limit, one insert at a time.

create function public.enforce_total_limit() returns trigger
  language plpgsql security definer set search_path = ''
as $$
declare
  v_metric text := tg_argv[0];
  v_owner uuid;
  v_limit bigint;
  v_used bigint;
begin
  select w.owner_id into v_owner from public.workspaces w where w.id = new.workspace_id;
  if v_owner is null then
    return new;
  end if;
  perform pg_advisory_xact_lock(hashtextextended('usage-total:' || v_owner::text, 0));
  select l.limit_value into v_limit from public.usage_limits_of(v_owner) l
  where l.metric = v_metric and l.period = 'total';
  if v_limit is null then
    return new;
  end if;
  v_used := public.usage_used(v_owner, v_metric, 'total', now());
  if v_used >= v_limit then
    raise exception 'limit_reached:%:total:%:%', v_metric, v_used, v_limit using errcode = 'DL001';
  end if;
  return new;
end;
$$;
revoke all on function public.enforce_total_limit() from public, anon, authenticated;
create trigger projects_total_limit before insert on public.projects
  for each row execute function public.enforce_total_limit('projects');
create trigger datasets_total_limit before insert on public.datasets
  for each row execute function public.enforce_total_limit('datasets');

-- What a user (or an administrator, about anyone) may see ---------------------------------------------

create function public.usage_overview(p_user uuid default null, p_at timestamptz default now())
  returns jsonb
  language plpgsql stable security definer set search_path = ''
as $$
declare
  v_caller uuid := auth.uid();
  v_user uuid := coalesce(p_user, auth.uid());
  v_plan text;
  v_plan_name text;
  v_limits jsonb;
  v_ai jsonb;
  v_models jsonb;
  v_start timestamptz := public.usage_period_start('month', p_at);
  v_end timestamptz := public.usage_period_end('month', p_at);
begin
  if v_caller is null then
    raise exception 'not signed in' using errcode = '42501';
  end if;
  if v_user <> v_caller and not public.is_usage_admin() then
    raise exception 'not allowed' using errcode = '42501';
  end if;

  select coalesce(up.plan_id, 'free_beta') into v_plan
  from (select 1) one left join public.user_plans up on up.user_id = v_user;
  select p.name into v_plan_name from public.plans p where p.id = v_plan;

  select coalesce(jsonb_agg(jsonb_build_object(
      'metric', x.metric, 'period', x.period, 'kind', x.kind, 'unit', x.unit,
      'used', x.used, 'limit', x.limit_value,
      'remaining', case when x.limit_value is null or x.used is null then null
                        else greatest(x.limit_value - x.used, 0) end,
      'resets_at', case when x.kind = 'window' then public.usage_period_end(x.period, p_at) end,
      'source', x.source
    ) order by x.sort, array_position(array['day', 'month', 'total', 'each'], x.period)), '[]')
  into v_limits
  from (
    select l.metric, l.period, l.limit_value, l.source, m.kind, m.unit, m.sort,
           public.usage_used(v_user, l.metric, l.period, p_at) as used
    from public.usage_limits_of(v_user) l
    join public.usage_metrics m on m.metric = l.metric
  ) x;

  select jsonb_build_object(
    'period_start', v_start, 'resets_at', v_end,
    'requests', count(*) filter (where e.state = 'settled'),
    'failed', count(*) filter (where e.state = 'settled' and e.metadata->>'status' = 'error'),
    'input_tokens', coalesce(sum((e.metadata->>'input_tokens')::bigint), 0),
    'output_tokens', coalesce(sum((e.metadata->>'output_tokens')::bigint), 0),
    'without_usage', count(*) filter (
      where e.state = 'settled' and e.metadata->>'status' = 'ok'
        and e.metadata->>'input_tokens' is null),
    'cost_micros', coalesce(sum(e.cost_micros), 0),
    'cost_unknown', count(*) filter (where e.state = 'settled' and e.cost_basis = 'unknown'),
    'currency', 'USD', 'cost_basis', 'estimated'
  ) into v_ai
  from public.usage_events e
  where e.user_id = v_user and e.event_type = 'ai_completion'
    and e.created_at >= v_start and e.created_at < v_end;

  select coalesce(jsonb_agg(jsonb_build_object(
      'provider', g.provider, 'model', g.model, 'requests', g.requests,
      'input_tokens', g.input_tokens, 'output_tokens', g.output_tokens,
      'cost_micros', g.cost_micros) order by g.requests desc), '[]')
  into v_models
  from (
    select e.metadata->>'provider' as provider, e.metadata->>'model' as model,
           count(*) as requests,
           coalesce(sum((e.metadata->>'input_tokens')::bigint), 0) as input_tokens,
           coalesce(sum((e.metadata->>'output_tokens')::bigint), 0) as output_tokens,
           coalesce(sum(e.cost_micros), 0) as cost_micros
    from public.usage_events e
    where e.user_id = v_user and e.event_type = 'ai_completion' and e.state = 'settled'
      and e.created_at >= v_start and e.created_at < v_end
    group by 1, 2
  ) g;

  return jsonb_build_object(
    'plan', jsonb_build_object('id', v_plan, 'name', v_plan_name),
    'generated_at', p_at, 'limits', v_limits, 'ai', v_ai || jsonb_build_object('models', v_models));
end;
$$;
revoke all on function public.usage_overview(uuid, timestamptz) from public, anon;
grant execute on function public.usage_overview(uuid, timestamptz) to authenticated;

-- Administrators: inspect and adjust ---------------------------------------------------------------

create function public.usage_admin_set_plan_limit(
  p_plan text, p_metric text, p_period text, p_value bigint, p_reason text
) returns void
  language plpgsql security definer set search_path = ''
as $$
declare
  v_old public.plan_limits;
begin
  if not public.is_usage_admin() then
    raise exception 'only administrators can change limits' using errcode = '42501';
  end if;
  if p_reason is null or char_length(trim(p_reason)) < 3 then
    raise exception 'a reason is required' using errcode = '22023';
  end if;
  if not exists (select 1 from public.plans where id = p_plan) then
    raise exception 'unknown plan' using errcode = '22023';
  end if;
  select * into v_old from public.plan_limits
  where plan_id = p_plan and metric = p_metric and period = p_period;
  insert into public.plan_limits (plan_id, metric, period, limit_value)
  values (p_plan, p_metric, p_period, p_value)
  on conflict (plan_id, metric, period) do update set limit_value = excluded.limit_value;
  insert into public.limit_changes (actor_id, scope, plan_id, metric, period, action, before, after, reason)
  values (auth.uid(), 'plan', p_plan, p_metric, p_period, 'set',
          case when v_old.plan_id is null then null
               else jsonb_build_object('limit', v_old.limit_value) end,
          jsonb_build_object('limit', p_value), trim(p_reason));
end;
$$;

create function public.usage_admin_set_user_limit(
  p_user uuid, p_metric text, p_period text, p_value bigint, p_reason text
) returns void
  language plpgsql security definer set search_path = ''
as $$
declare
  v_old public.user_limit_overrides;
begin
  if not public.is_usage_admin() then
    raise exception 'only administrators can change limits' using errcode = '42501';
  end if;
  if p_reason is null or char_length(trim(p_reason)) < 3 then
    raise exception 'a reason is required' using errcode = '22023';
  end if;
  if not exists (select 1 from public.profiles where id = p_user) then
    raise exception 'unknown user' using errcode = '22023';
  end if;
  select * into v_old from public.user_limit_overrides
  where user_id = p_user and metric = p_metric and period = p_period;
  insert into public.user_limit_overrides (user_id, metric, period, limit_value, reason, set_by)
  values (p_user, p_metric, p_period, p_value, trim(p_reason), auth.uid())
  on conflict (user_id, metric, period) do update
    set limit_value = excluded.limit_value, reason = excluded.reason,
        set_by = excluded.set_by, set_at = now();
  insert into public.limit_changes (actor_id, scope, target_user_id, metric, period, action, before, after, reason)
  values (auth.uid(), 'user', p_user, p_metric, p_period, 'set',
          case when v_old.user_id is null then null
               else jsonb_build_object('limit', v_old.limit_value) end,
          jsonb_build_object('limit', p_value), trim(p_reason));
end;
$$;

create function public.usage_admin_clear_user_limit(
  p_user uuid, p_metric text, p_period text, p_reason text
) returns boolean
  language plpgsql security definer set search_path = ''
as $$
declare
  v_old public.user_limit_overrides;
begin
  if not public.is_usage_admin() then
    raise exception 'only administrators can change limits' using errcode = '42501';
  end if;
  if p_reason is null or char_length(trim(p_reason)) < 3 then
    raise exception 'a reason is required' using errcode = '22023';
  end if;
  delete from public.user_limit_overrides
  where user_id = p_user and metric = p_metric and period = p_period returning * into v_old;
  if v_old.user_id is null then
    return false;
  end if;
  insert into public.limit_changes (actor_id, scope, target_user_id, metric, period, action, before, after, reason)
  values (auth.uid(), 'user', p_user, p_metric, p_period, 'clear',
          jsonb_build_object('limit', v_old.limit_value), null, trim(p_reason));
  return true;
end;
$$;

create function public.usage_admin_changes(p_limit integer default 50) returns jsonb
  language plpgsql stable security definer set search_path = ''
as $$
begin
  if not public.is_usage_admin() then
    raise exception 'only administrators can read this' using errcode = '42501';
  end if;
  return coalesce((
    select jsonb_agg(to_jsonb(c) order by c.created_at desc)
    from (select * from public.limit_changes order by created_at desc
          limit least(greatest(p_limit, 1), 200)) c
  ), '[]');
end;
$$;

create function public.usage_admin_plans() returns jsonb
  language plpgsql stable security definer set search_path = ''
as $$
begin
  if not public.is_usage_admin() then
    raise exception 'only administrators can read this' using errcode = '42501';
  end if;
  return coalesce((
    select jsonb_agg(jsonb_build_object(
      'id', p.id, 'name', p.name, 'active', p.active, 'base_plan_id', p.base_plan_id,
      'limits', coalesce((
        select jsonb_agg(jsonb_build_object('metric', l.metric, 'period', l.period,
                                            'limit', l.limit_value)
                         order by l.metric, l.period)
        from public.plan_limits l where l.plan_id = p.id), '[]')
    ) order by p.created_at, p.id)
    from public.plans p), '[]');
end;
$$;

revoke all on function
  public.usage_admin_set_plan_limit(text, text, text, bigint, text),
  public.usage_admin_set_user_limit(uuid, text, text, bigint, text),
  public.usage_admin_clear_user_limit(uuid, text, text, text),
  public.usage_admin_changes(integer),
  public.usage_admin_plans()
from public, anon, authenticated;
grant execute on function
  public.usage_admin_set_plan_limit(text, text, text, bigint, text),
  public.usage_admin_set_user_limit(uuid, text, text, bigint, text),
  public.usage_admin_clear_user_limit(uuid, text, text, text),
  public.usage_admin_changes(integer),
  public.usage_admin_plans()
to dataanalix_writer;

-- Retention ----------------------------------------------------------------------------------------
-- Run by the operator (for example monthly). Events older than the cutoff go; a month window never
-- needs more than 31 days, so the cutoff cannot be shorter than 35.

create function public.usage_prune(p_keep interval default interval '400 days') returns bigint
  language plpgsql security invoker set search_path = ''
as $$
declare
  v_rows bigint;
begin
  if p_keep < interval '35 days' then
    raise exception 'keep at least 35 days' using errcode = '22023';
  end if;
  delete from public.usage_events where created_at < now() - p_keep and state <> 'reserved';
  get diagnostics v_rows = row_count;
  return v_rows;
end;
$$;
revoke all on function public.usage_prune(interval) from public, anon, authenticated;
