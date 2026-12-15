-- Analytics Knowledge Base (Phase 17).
--
-- Three layers, kept apart:
--   knowledge_sources   where guidance comes from (metadata and attribution only; no copied text)
--   knowledge_entries   the identity of one piece of guidance (public, or one workspace's own)
--   knowledge_versions  the wording, immutable. Only status and review fields ever change.
-- Only an *approved* version that its entry points to (active_version_id) is ever retrieved.
--
-- Who may manage knowledge: the people listed in knowledge_admins. That list can be edited only
-- with database administrator rights (no API, no browser), so no user can make themselves one.
-- Everything is written by the API's writer role; users only read what they may see.
--
-- Reverse (development only): drop the tables, then both functions, in the reverse order.

create table public.knowledge_admins (
  user_id uuid primary key references auth.users (id) on delete cascade,
  created_at timestamptz not null default now()
);
alter table public.knowledge_admins enable row level security;
revoke all on public.knowledge_admins from anon, authenticated;
grant select on public.knowledge_admins to authenticated;
create policy knowledge_admins_own on public.knowledge_admins for select to authenticated
  using (user_id = (select auth.uid()));

create function public.is_knowledge_admin() returns boolean
  language sql stable security definer set search_path = ''
as $$
  select exists (select 1 from public.knowledge_admins where user_id = (select auth.uid()));
$$;
revoke all on function public.is_knowledge_admin() from public, anon;
grant execute on function public.is_knowledge_admin() to authenticated, dataanalix_writer;

create table public.knowledge_sources (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(name) between 1 and 200),
  kind text not null
    check (kind in ('official_docs', 'educational', 'internal', 'manual')),
  url text check (url is null or (url ~ '^https?://[^\s]+$' and char_length(url) <= 500)),
  author text check (author is null or char_length(author) <= 200),
  license text check (license is null or char_length(license) <= 200),
  usage_restrictions text check (usage_restrictions is null or char_length(usage_restrictions) <= 500),
  published_on date,
  retrieved_on date,
  language text not null check (language in ('en', 'uz')),
  created_by uuid,
  created_at timestamptz not null default now()
);

create table public.knowledge_entries (
  id uuid primary key default gen_random_uuid(),
  scope text not null default 'public' check (scope in ('public', 'workspace')),
  workspace_id uuid references public.workspaces (id) on delete cascade,
  -- Shared by the translations of one idea, so they are not returned twice.
  slug text not null check (slug ~ '^[a-z0-9][a-z0-9-]{0,78}$'),
  language text not null check (language in ('en', 'uz')),
  active_version_id uuid,
  archived_at timestamptz,
  created_by uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check ((scope = 'workspace') = (workspace_id is not null))
);
create unique index knowledge_entries_slug_idx on public.knowledge_entries
  (scope, coalesce(workspace_id, '00000000-0000-0000-0000-000000000000'::uuid), slug, language);
create index knowledge_entries_active_idx on public.knowledge_entries (language)
  where active_version_id is not null and archived_at is null;
create trigger set_updated_at before update on public.knowledge_entries
  for each row execute function private.set_updated_at();

create table public.knowledge_versions (
  id uuid primary key default gen_random_uuid(),
  entry_id uuid not null references public.knowledge_entries (id) on delete cascade,
  version_no integer not null check (version_no >= 1),
  status text not null default 'draft'
    check (status in ('draft', 'pending_review', 'approved', 'rejected', 'archived')),
  category text not null
    check (category in ('statistics', 'python', 'sql', 'visualization', 'business')),
  topic text not null check (char_length(topic) between 1 and 120),
  tags text[] not null default '{}' check (cardinality(tags) <= 12),
  difficulty text not null check (difficulty in ('beginner', 'intermediate', 'advanced')),
  title text not null check (char_length(title) between 1 and 200),
  summary text not null check (char_length(summary) between 1 and 600),
  body text not null check (char_length(body) between 1 and 8000),
  source_id uuid references public.knowledge_sources (id) on delete restrict,
  source_ref text check (source_ref is null or char_length(source_ref) <= 300),
  -- Findings of the checks made when it was written (injection, duplicates): see the API.
  flags jsonb not null default '[]' check (jsonb_typeof(flags) = 'array'),
  content_sha256 text not null check (char_length(content_sha256) = 64),
  change_note text check (change_note is null or char_length(change_note) <= 500),
  created_by uuid,
  created_at timestamptz not null default now(),
  reviewed_by uuid,
  reviewed_at timestamptz,
  review_note text check (review_note is null or char_length(review_note) <= 1000),
  unique (entry_id, version_no),
  check (status <> 'approved' or (source_id is not null and reviewed_by is not null))
);
create index knowledge_versions_entry_idx on public.knowledge_versions (entry_id, version_no desc);
create index knowledge_versions_hash_idx on public.knowledge_versions (content_sha256);
create index knowledge_versions_status_idx on public.knowledge_versions (status);
alter table public.knowledge_entries add foreign key (active_version_id)
  references public.knowledge_versions (id) on delete set null;

-- The wording never changes; a new wording is a new version. Status moves only along the
-- review workflow, and only to states a reviewer can reach.
create function public.knowledge_versions_guard() returns trigger
  language plpgsql
as $$
declare
  mutable text[] := array['status', 'reviewed_by', 'reviewed_at', 'review_note'];
begin
  if (to_jsonb(new) - mutable) <> (to_jsonb(old) - mutable) then
    raise exception 'knowledge wording cannot be changed; write a new version'
      using errcode = 'insufficient_privilege';
  end if;
  if new.status <> old.status and not (
       (old.status = 'draft' and new.status in ('pending_review', 'archived'))
    or (old.status = 'pending_review' and new.status in ('approved', 'rejected', 'draft'))
    or (old.status = 'rejected' and new.status in ('archived', 'draft'))
    or (old.status = 'approved' and new.status = 'archived')
  ) then
    raise exception 'a % version cannot become %', old.status, new.status
      using errcode = 'check_violation';
  end if;
  return new;
end;
$$;
create trigger knowledge_versions_guard before update on public.knowledge_versions
  for each row execute function public.knowledge_versions_guard();

-- The trail of who did what, written by the database itself so no code path can skip it.
create table public.knowledge_events (
  id uuid primary key default gen_random_uuid(),
  entry_id uuid not null,
  version_id uuid,
  action text not null,
  actor_id uuid,
  note text,
  created_at timestamptz not null default now()
);
create index knowledge_events_entry_idx on public.knowledge_events (entry_id, created_at desc);

create function public.knowledge_record_version() returns trigger
  language plpgsql security definer set search_path = ''
as $$
begin
  if tg_op = 'INSERT' then
    insert into public.knowledge_events (entry_id, version_id, action, actor_id, note)
    values (new.entry_id, new.id, 'created', (select auth.uid()), new.change_note);
  elsif new.status <> old.status then
    insert into public.knowledge_events (entry_id, version_id, action, actor_id, note)
    values (new.entry_id, new.id, new.status, (select auth.uid()), new.review_note);
  end if;
  return null;
end;
$$;
create trigger knowledge_record_version after insert or update on public.knowledge_versions
  for each row execute function public.knowledge_record_version();

create function public.knowledge_record_entry() returns trigger
  language plpgsql security definer set search_path = ''
as $$
begin
  if new.archived_at is distinct from old.archived_at then
    insert into public.knowledge_events (entry_id, action, actor_id)
    values (new.id, case when new.archived_at is null then 'restored' else 'entry_archived' end,
            (select auth.uid()));
  end if;
  return null;
end;
$$;
create trigger knowledge_record_entry after update on public.knowledge_entries
  for each row execute function public.knowledge_record_entry();
revoke all on function public.knowledge_record_version(), public.knowledge_record_entry(),
  public.knowledge_versions_guard() from public, anon, authenticated;

-- Access ---------------------------------------------------------------------------------------
alter table public.knowledge_sources enable row level security;
alter table public.knowledge_entries enable row level security;
alter table public.knowledge_versions enable row level security;
alter table public.knowledge_events enable row level security;
revoke all on public.knowledge_sources, public.knowledge_entries, public.knowledge_versions,
  public.knowledge_events from anon, authenticated;
grant select on public.knowledge_sources, public.knowledge_entries, public.knowledge_versions,
  public.knowledge_events to authenticated;

-- Users see only what production retrieval may use: an approved version that its live entry
-- points to, public or in a workspace they own. Administrators see everything.
create policy knowledge_entries_select on public.knowledge_entries for select to authenticated
  using (
    (select public.is_knowledge_admin())
    or (
      archived_at is null and active_version_id is not null
      and (scope = 'public' or workspace_id in (
        select w.id from public.workspaces w where w.owner_id = (select auth.uid())))
    )
  );
create policy knowledge_versions_select on public.knowledge_versions for select to authenticated
  using (
    (select public.is_knowledge_admin())
    or (status = 'approved' and exists (
      select 1 from public.knowledge_entries e
      where e.id = knowledge_versions.entry_id and e.active_version_id = knowledge_versions.id))
  );
create policy knowledge_sources_select on public.knowledge_sources for select to authenticated
  using (
    (select public.is_knowledge_admin())
    or exists (select 1 from public.knowledge_versions v where v.source_id = knowledge_sources.id)
  );
create policy knowledge_events_select on public.knowledge_events for select to authenticated
  using ((select public.is_knowledge_admin()));

grant insert (name, kind, url, author, license, usage_restrictions, published_on, retrieved_on,
  language, created_by) on public.knowledge_sources to dataanalix_writer;
grant select on public.knowledge_sources to dataanalix_writer;
grant insert (scope, workspace_id, slug, language, created_by) on public.knowledge_entries
  to dataanalix_writer;
grant update (active_version_id, archived_at) on public.knowledge_entries to dataanalix_writer;
grant select on public.knowledge_entries, public.knowledge_versions to dataanalix_writer;
grant insert (entry_id, version_no, category, topic, tags, difficulty, title, summary, body,
  source_id, source_ref, flags, content_sha256, change_note, created_by)
  on public.knowledge_versions to dataanalix_writer;
grant update (status, reviewed_by, reviewed_at, review_note) on public.knowledge_versions
  to dataanalix_writer;

create policy knowledge_sources_writer on public.knowledge_sources for all to dataanalix_writer
  using ((select public.is_knowledge_admin())) with check ((select public.is_knowledge_admin()));
create policy knowledge_entries_writer on public.knowledge_entries for all to dataanalix_writer
  using ((select public.is_knowledge_admin())) with check ((select public.is_knowledge_admin()));
create policy knowledge_versions_writer on public.knowledge_versions for all to dataanalix_writer
  using ((select public.is_knowledge_admin())) with check ((select public.is_knowledge_admin()));
