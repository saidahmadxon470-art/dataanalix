-- An account that is deleted in several places at the same moment.
--
-- The event of a deletion refers to the user's row and so holds on to it. Two deletions at once
-- both held it that way, and each then waited for the other to let go before it could delete the
-- row: the database ended one of them with an error, and the page said that the server had failed.
-- Now a deletion takes the whole row before anything else. The next one waits, finds that the
-- account is gone, and has nothing left to do.
create or replace function public.delete_my_account() returns void
language plpgsql security definer set search_path = '' as $$
declare
  me uuid := auth.uid();
begin
  if me is null then
    raise exception 'not signed in' using errcode = '42501';
  end if;
  perform 1 from auth.users where id = me for update;
  if not found then
    return;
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
