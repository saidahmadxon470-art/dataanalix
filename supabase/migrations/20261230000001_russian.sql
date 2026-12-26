-- Russian beside English and Uzbek: for a person, a report, an article and a test question.

alter table public.profiles drop constraint profiles_locale_check;
alter table public.profiles add constraint profiles_locale_check
  check (locale in ('uz', 'en', 'ru'));

alter table public.reports drop constraint reports_language_check;
alter table public.reports add constraint reports_language_check
  check (language in ('en', 'uz', 'ru'));

alter table public.knowledge_sources drop constraint knowledge_sources_language_check;
alter table public.knowledge_sources add constraint knowledge_sources_language_check
  check (language in ('en', 'uz', 'ru'));

alter table public.knowledge_entries drop constraint knowledge_entries_language_check;
alter table public.knowledge_entries add constraint knowledge_entries_language_check
  check (language in ('en', 'uz', 'ru'));

alter table public.evaluation_results drop constraint evaluation_results_language_check;
alter table public.evaluation_results add constraint evaluation_results_language_check
  check (language in ('en', 'uz', 'ru'));

-- As before, with one more language to begin in.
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
    case when requested_locale in ('uz', 'en', 'ru') then requested_locale else 'en' end
  )
  on conflict (id) do nothing;
  return new;
end
$$;
