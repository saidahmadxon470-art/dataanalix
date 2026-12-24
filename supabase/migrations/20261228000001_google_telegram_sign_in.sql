-- People sign in with Google or Telegram; there are no passwords and no sign-up form.
-- Telegram gives no email address, so nothing here may rely on one.

-- A new profile takes the name the provider gives (Google: full_name; Telegram: name). It only
-- pre-fills the user's own profile and never decides what anyone may access.
create or replace function private.create_profile() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  given_name text := coalesce(
    nullif(btrim(new.raw_user_meta_data ->> 'full_name'), ''),
    new.raw_user_meta_data ->> 'name'
  );
  requested_locale text := new.raw_user_meta_data ->> 'locale';
begin
  insert into public.profiles (id, full_name, locale)
  values (
    new.id,
    nullif(btrim(left(btrim(given_name), 120)), ''),
    case when requested_locale in ('uz', 'en') then requested_locale else 'en' end
  )
  on conflict (id) do nothing;
  return new;
end
$$;

-- Invitations: an email address (Google) or @username (Telegram).
alter table private.beta_invites rename column email to invitee;
alter table private.beta_invites drop constraint beta_invites_email_check;
alter table private.beta_invites add constraint beta_invites_invitee_check check (
  char_length(invitee) <= 320
  and invitee = lower(invitee)
  and (invitee ~ '^@[a-z0-9_]{4,32}$' or invitee ~ '^[^@\s]+@[^@\s]+$')
);

create or replace function private.enforce_beta_access() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  beta private.beta_settings;
  -- Supabase Auth writes the provider and what the provider said; the visitor cannot. Someone
  -- without a Telegram username has nothing to be invited by and is refused.
  invitee_name text := case
    when new.raw_app_meta_data ->> 'provider' = 'custom:telegram'
      then '@' || lower(new.raw_user_meta_data ->> 'preferred_username')
    else lower(new.email)
  end;
begin
  -- The row lock makes simultaneous sign-ups take turns, so the maximum cannot be passed.
  select * into beta from private.beta_settings for update;
  if not beta.invite_only then
    return new;
  end if;
  if not exists (select 1 from private.beta_invites i where i.invitee = invitee_name) then
    raise exception 'beta_not_invited' using errcode = '42501';
  end if;
  -- Every account counts, the operator's own included.
  if (select count(*) from auth.users) >= beta.max_users then
    raise exception 'beta_full' using errcode = '42501';
  end if;
  return new;
end
$$;
