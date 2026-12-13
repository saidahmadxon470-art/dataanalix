-- Full name and preferred language, filled in from the sign-up form.

alter table public.profiles rename column display_name to full_name;
alter table public.profiles drop constraint profiles_display_name_check;
alter table public.profiles add constraint profiles_full_name_check
  check (char_length(btrim(full_name)) between 1 and 120);

-- Sign-up metadata is typed by the user. It is used here only to pre-fill the user's own
-- profile, after sanitising, and never to decide what anyone may access.
create or replace function private.create_profile() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  requested_locale text := new.raw_user_meta_data ->> 'locale';
begin
  insert into public.profiles (id, full_name, locale)
  values (
    new.id,
    nullif(btrim(left(btrim(new.raw_user_meta_data ->> 'full_name'), 120)), ''),
    case when requested_locale in ('uz', 'en') then requested_locale else 'uz' end
  )
  on conflict (id) do nothing;
  return new;
end
$$;
