-- English is the default language. Only the default changes: rows that already exist keep
-- the language they have.

alter table public.profiles alter column locale set default 'en';

create or replace function private.create_profile() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  requested_locale text := new.raw_user_meta_data ->> 'locale';
begin
  insert into public.profiles (id, full_name, locale)
  values (
    new.id,
    nullif(btrim(left(btrim(new.raw_user_meta_data ->> 'full_name'), 120)), ''),
    case when requested_locale in ('uz', 'en') then requested_locale else 'en' end
  )
  on conflict (id) do nothing;
  return new;
end
$$;
