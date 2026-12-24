-- People sign in to Telegram accounts with a code from our own bot (docs/auth.md). Supabase Auth
-- knows our sign-in service as "keycloak" and keeps the username in another place, so the check
-- of invitations reads it there. Nothing else in the function changes.

create or replace function private.enforce_beta_access() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  beta private.beta_settings;
  -- Supabase Auth writes the provider and what the provider said; the visitor cannot. Someone
  -- without a Telegram username has nothing to be invited by and is refused.
  invitee_name text := case
    when new.raw_app_meta_data ->> 'provider' = 'keycloak'
      then '@' || lower(new.raw_user_meta_data -> 'custom_claims' ->> 'preferred_username')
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
