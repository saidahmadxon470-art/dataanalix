-- The owner's admin panel (a separate app) and the visit counter it reads.

-- One row per browser per day. The id is random and made in the browser: no address, no name,
-- no page. Only the two functions below touch the table.
create table public.site_visits (
  visitor uuid not null,
  day date not null,
  last_seen timestamptz not null default now(),
  primary key (visitor, day)
);
create index site_visits_day on public.site_visits (day, last_seen);
alter table public.site_visits enable row level security;
revoke all on public.site_visits from anon, authenticated;

create function public.site_ping(p_visitor uuid) returns void
language plpgsql volatile security definer set search_path = '' as $$
declare
  v_day date := (now() at time zone 'Asia/Tashkent')::date;
begin
  update public.site_visits set last_seen = now() where visitor = p_visitor and day = v_day;
  -- Anyone can call this, so a day's rows are capped.
  if not found and (select count(*) from public.site_visits where day = v_day) < 20000 then
    insert into public.site_visits (visitor, day) values (p_visitor, v_day)
    on conflict do nothing;
  end if;
end;
$$;
revoke all on function public.site_ping(uuid) from public;
grant execute on function public.site_ping(uuid) to anon, authenticated;

-- Numbers only, plus who signed up and how much each uses: no file names and no file contents.
create function public.admin_stats() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  v_today date := (now() at time zone 'Asia/Tashkent')::date;
begin
  if not public.is_usage_admin() then
    raise exception 'not allowed' using errcode = '42501';
  end if;
  return jsonb_build_object(
    'online', (select count(distinct visitor) from public.site_visits
               where day >= v_today - 1 and last_seen > now() - interval '5 minutes'),
    'visitors_today', (select count(*) from public.site_visits where day = v_today),
    'users', (select count(*) from auth.users),
    'files', (select count(*) from public.datasets),
    'reports', (select count(*) from public.reports),
    'days', (
      select jsonb_agg(jsonb_build_object(
        'day', d.day,
        'visitors', (select count(*) from public.site_visits v where v.day = d.day),
        'signups', (select count(*) from auth.users u
                    where (u.created_at at time zone 'Asia/Tashkent')::date = d.day),
        'files', (select count(*) from public.datasets f
                  where (f.created_at at time zone 'Asia/Tashkent')::date = d.day)
      ) order by d.day desc)
      from (select v_today - n as day from generate_series(0, 13) as n) as d
    ),
    'people', coalesce((
      select jsonb_agg(to_jsonb(p) order by p.created_at desc)
      from (
        select u.email, u.created_at, u.last_sign_in_at,
          (select count(*) from public.datasets f
             join public.workspaces w on w.id = f.workspace_id
            where w.owner_id = u.id) as files,
          (select count(*) from public.reports r where r.owner_id = u.id) as reports
        from auth.users u
        order by u.created_at desc
        limit 200
      ) as p
    ), '[]'::jsonb)
  );
end;
$$;
revoke all on function public.admin_stats() from public, anon;
grant execute on function public.admin_stats() to authenticated;
