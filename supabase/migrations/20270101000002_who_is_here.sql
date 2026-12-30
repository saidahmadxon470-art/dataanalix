-- Who is on the site now, by account: a visit made while signed in carries the account's id.

alter table public.site_visits add column user_id uuid references auth.users (id) on delete cascade;

create or replace function public.site_ping(p_visitor uuid) returns void
language plpgsql volatile security definer set search_path = '' as $$
declare
  v_day date := (now() at time zone 'Asia/Tashkent')::date;
begin
  -- The account comes from the session, never from the caller. Signing out keeps the day's mark.
  update public.site_visits set last_seen = now(), user_id = coalesce((select auth.uid()), user_id)
   where visitor = p_visitor and day = v_day;
  -- Anyone can call this, so a day's rows are capped.
  if not found and (select count(*) from public.site_visits where day = v_day) < 20000 then
    insert into public.site_visits (visitor, day, user_id)
    values (p_visitor, v_day, (select auth.uid()))
    on conflict do nothing;
  end if;
end;
$$;

-- Numbers, and who the people are: no file names and no file contents.
create or replace function public.admin_stats() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  v_today date := (now() at time zone 'Asia/Tashkent')::date;
  v_people jsonb;
  v_guests bigint;
begin
  if not public.is_usage_admin() then
    raise exception 'not allowed' using errcode = '42501';
  end if;

  select coalesce(jsonb_agg(to_jsonb(p) order by p.created_at desc), '[]'::jsonb) into v_people
  from (
    select
      coalesce(nullif(pr.full_name, ''), u.raw_user_meta_data ->> 'name',
               u.raw_user_meta_data ->> 'preferred_username') as name,
      u.email,
      u.raw_app_meta_data ->> 'provider' as provider,
      u.created_at,
      greatest(u.last_sign_in_at,
               (select max(v.last_seen) from public.site_visits v where v.user_id = u.id)) as seen_at,
      exists (select 1 from public.site_visits v
               where v.user_id = u.id and v.last_seen > now() - interval '5 minutes') as online,
      (select count(*) from public.datasets f
         join public.workspaces w on w.id = f.workspace_id
        where w.owner_id = u.id) as files,
      (select count(*) from public.reports r where r.owner_id = u.id) as reports
    from auth.users u
    left join public.profiles pr on pr.id = u.id
    order by u.created_at desc
    limit 200
  ) as p;

  -- Browsers here now that nobody has signed in on.
  select count(distinct visitor) into v_guests from public.site_visits
   where day >= v_today - 1 and last_seen > now() - interval '5 minutes' and user_id is null;

  return jsonb_build_object(
    'guests', v_guests,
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
    'people', v_people
  );
end;
$$;
