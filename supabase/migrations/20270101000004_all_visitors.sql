-- The admin panel also shows everyone who has ever come: how many browsers, and the last 200.
-- A browser nobody has signed in on stays nameless.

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
    -- A browser counts once however many days it came on.
    'visitors_total', (select count(distinct visitor) from public.site_visits),
    'counted_from', (select min(day) from public.site_visits),
    'visitors', (
      select coalesce(jsonb_agg(to_jsonb(b) order by b.seen_at desc), '[]'::jsonb)
      from (
        select
          left(v.visitor::text, 4) as tag,
          (select coalesce(nullif(pr.full_name, ''), u.raw_user_meta_data ->> 'name',
                           u.raw_user_meta_data ->> 'preferred_username', u.email)
             from auth.users u
             left join public.profiles pr on pr.id = u.id
            where u.id = (array_agg(v.user_id order by v.last_seen desc)
                            filter (where v.user_id is not null))[1]) as name,
          min(v.day) as first_day,
          max(v.last_seen) as seen_at,
          count(*) as days
        from public.site_visits v
        group by v.visitor
        order by max(v.last_seen) desc
        limit 200
      ) as b
    ),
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
