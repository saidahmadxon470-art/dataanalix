-- site_ping is open to anyone, so made-up visitors are slowed: at most 60 new browsers a minute,
-- besides the cap on a day's rows. A browser already counted today is not held back.

alter table public.site_visits add column first_seen timestamptz not null default now();
create index site_visits_first_seen on public.site_visits (first_seen);

create or replace function public.site_ping(p_visitor uuid) returns void
language plpgsql volatile security definer set search_path = '' as $$
declare
  v_day date := (now() at time zone 'Asia/Tashkent')::date;
begin
  -- The account comes from the session, never from the caller. Signing out keeps the day's mark.
  update public.site_visits set last_seen = now(), user_id = coalesce((select auth.uid()), user_id)
   where visitor = p_visitor and day = v_day;
  if not found
     and (select count(*) from public.site_visits
           where first_seen > now() - interval '1 minute') < 60
     and (select count(*) from public.site_visits where day = v_day) < 20000 then
    insert into public.site_visits (visitor, day, user_id)
    values (p_visitor, v_day, (select auth.uid()))
    on conflict do nothing;
  end if;
end;
$$;
