-- User settings: theme, notification preferences, avatar, account events, account deletion.
--
-- Reuses public.profiles (name and language already live there). Nothing here sends a
-- notification: the notification columns only record what the user wants once a channel exists.

-- Preferences ------------------------------------------------------------------
alter table public.profiles
  add column theme text not null default 'system' check (theme in ('system', 'light', 'dark')),
  add column notify_product boolean not null default false,
  add column notify_usage boolean not null default true,
  -- Set when an avatar is stored, null when there is none. The file is always at
  -- `<user id>/avatar`; this column only says whether it exists and when it last changed.
  add column avatar_updated_at timestamptz;

grant update (theme, notify_product, notify_usage, avatar_updated_at)
  on public.profiles to authenticated;

-- Avatars: a private bucket, one small image per user -------------------------
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('avatars', 'avatars', false, 1048576, array['image/png', 'image/jpeg', 'image/webp'])
on conflict (id) do update set
  public = excluded.public,
  file_size_limit = excluded.file_size_limit,
  allowed_mime_types = excluded.allowed_mime_types;

create policy avatar_read on storage.objects for select to authenticated
  using (bucket_id = 'avatars' and name = (select auth.uid())::text || '/avatar');
create policy avatar_write on storage.objects for insert to authenticated
  with check (bucket_id = 'avatars' and name = (select auth.uid())::text || '/avatar');
create policy avatar_remove on storage.objects for delete to authenticated
  using (bucket_id = 'avatars' and name = (select auth.uid())::text || '/avatar');

-- Account events ---------------------------------------------------------------
--
-- Security and deletion trail. Append-only, no personal data in it: `user_ref` is the SHA-256
-- of the user id, so the operator can find a deleted user's events from the id but the row
-- does not name anyone. `user_id` is cleared when the account is deleted.
create table public.account_events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users (id) on delete set null,
  user_ref text not null,
  event text not null check (event in (
    'password_change_requested', 'other_sessions_signed_out',
    'avatar_changed', 'avatar_removed', 'account_deleted'
  )),
  created_at timestamptz not null default now()
);

create index account_events_user_idx on public.account_events (user_id, created_at desc);
create index account_events_ref_idx on public.account_events (user_ref, created_at desc);

alter table public.account_events enable row level security;
revoke all on public.account_events from anon, authenticated, dataanalix_writer;
grant select on public.account_events to authenticated;
create policy account_events_select on public.account_events for select to authenticated
  using (user_id = (select auth.uid()));

-- The only way to add an event: a few events, always about the caller.
create function public.record_account_event(p_event text) returns void
language plpgsql security definer set search_path = '' as $$
declare
  me uuid := auth.uid();
begin
  if me is null then
    raise exception 'not signed in' using errcode = '42501';
  end if;
  insert into public.account_events (user_id, user_ref, event)
  values (me, encode(sha256(convert_to(me::text, 'utf8')), 'hex'), p_event);
end
$$;

revoke all on function public.record_account_event(text) from public;
grant execute on function public.record_account_event(text) to dataanalix_writer;

-- Account deletion -------------------------------------------------------------
--
-- The API first deletes the user's workspaces (which queues every stored file in
-- public.file_deletions) and removes those files, then calls this. It refuses while a file is
-- still queued, so a failure in storage can never leave a file behind with no owner. It deletes
-- the auth user; every table that belongs to the user cascades from there.
create function public.delete_my_account() returns void
language plpgsql security definer set search_path = '' as $$
declare
  me uuid := auth.uid();
begin
  if me is null then
    raise exception 'not signed in' using errcode = '42501';
  end if;
  if exists (select 1 from public.file_deletions where owner_id = me) then
    raise exception 'files_pending' using errcode = 'DL002';
  end if;
  if exists (select 1 from public.workspaces where owner_id = me) then
    raise exception 'workspaces_remain' using errcode = 'DL003';
  end if;
  insert into public.account_events (user_id, user_ref, event)
  values (me, encode(sha256(convert_to(me::text, 'utf8')), 'hex'), 'account_deleted');
  delete from auth.users where id = me;
end
$$;

revoke all on function public.delete_my_account() from public;
grant execute on function public.delete_my_account() to dataanalix_writer;
