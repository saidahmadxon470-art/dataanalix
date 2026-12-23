-- The limited beta: invitation-only registration with a maximum number of users, and feedback.
--
-- Registration is enforced here, on auth.users, because the publishable key lets anyone call
-- Supabase Auth directly: a check in the web app alone would not hold. It is OFF until the
-- operator turns it on (docs/beta.md), so development and tests are not affected.

-- Settings and invitations -----------------------------------------------------
-- In the private schema: no API role and no browser can read or change them.
create table private.beta_settings (
  id boolean primary key default true check (id),
  invite_only boolean not null default false,
  max_users integer not null default 10 check (max_users between 0 and 10000)
);
insert into private.beta_settings default values;

create table private.beta_invites (
  email text primary key check (email = lower(btrim(email)) and char_length(email) between 3 and 320),
  invited_at timestamptz not null default now()
);

create function private.enforce_beta_access() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  beta private.beta_settings;
begin
  -- The row lock makes simultaneous sign-ups take turns, so the maximum cannot be passed.
  select * into beta from private.beta_settings for update;
  if not beta.invite_only then
    return new;
  end if;
  if not exists (select 1 from private.beta_invites i where i.email = lower(new.email)) then
    raise exception 'beta_not_invited' using errcode = '42501';
  end if;
  -- Every account counts, confirmed or not, the operator's own included.
  if (select count(*) from auth.users) >= beta.max_users then
    raise exception 'beta_full' using errcode = '42501';
  end if;
  return new;
end
$$;
revoke all on function private.enforce_beta_access() from public;

create trigger enforce_beta_access
  before insert on auth.users
  for each row execute function private.enforce_beta_access();

-- What the sign-up page may know: only whether an invitation is needed.
create function public.beta_invite_only() returns boolean
language sql stable security definer set search_path = '' as $$
  select invite_only from private.beta_settings
$$;
revoke all on function public.beta_invite_only() from public;
grant execute on function public.beta_invite_only() to anon, authenticated;

-- Feedback ---------------------------------------------------------------------
-- Written by the user, voluntarily. Deleted with the account.
create table public.feedback (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  category text not null check (category in (
    'onboarding', 'usability', 'accuracy', 'missing_feature', 'reliability', 'problem', 'other'
  )),
  message text not null check (char_length(btrim(message)) between 1 and 2000),
  may_contact boolean not null default false,
  created_at timestamptz not null default now()
);
create index feedback_user_idx on public.feedback (user_id, created_at desc);

alter table public.feedback enable row level security;
revoke all on public.feedback from anon, authenticated;
grant select on public.feedback to authenticated;
grant insert (category, message, may_contact) on public.feedback to authenticated;
create policy feedback_select on public.feedback for select to authenticated
  using (user_id = (select auth.uid()));
create policy feedback_insert on public.feedback for insert to authenticated
  with check (user_id = (select auth.uid()));

-- At most 20 a day per person, also for calls that go around the app.
create function private.limit_feedback() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if (select count(*) from public.feedback f
      where f.user_id = new.user_id and f.created_at > now() - interval '1 day') >= 20 then
    raise exception 'feedback_limit' using errcode = 'DA420';
  end if;
  return new;
end
$$;
revoke all on function private.limit_feedback() from public;

create trigger limit_feedback
  before insert on public.feedback
  for each row execute function private.limit_feedback();
