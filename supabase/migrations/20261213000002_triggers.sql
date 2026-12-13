-- Automatic profile creation, updated_at maintenance and the audit trail.
-- Functions live in a schema that the Data API does not expose.

create schema if not exists private;
revoke all on schema private from public;

create function private.set_updated_at() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.updated_at := now();
  return new;
end
$$;

-- Deliberately copies nothing from user metadata, which the user can edit.
create function private.create_profile() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.profiles (id) values (new.id) on conflict (id) do nothing;
  return new;
end
$$;

-- Records who changed which row, never the row's contents.
create function private.write_audit_log() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  changed jsonb := to_jsonb(case when tg_op = 'DELETE' then old else new end);
begin
  insert into public.audit_logs (actor_id, workspace_id, action, table_name, record_id)
  values (
    auth.uid(),
    coalesce(changed ->> 'workspace_id', changed ->> 'id')::uuid,
    lower(tg_op),
    tg_table_name,
    (changed ->> 'id')::uuid
  );
  return null;
end
$$;

revoke all on function
  private.set_updated_at(), private.create_profile(), private.write_audit_log()
from public;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function private.create_profile();

insert into public.profiles (id) select id from auth.users on conflict (id) do nothing;

do $$
declare
  t text;
begin
  foreach t in array array['profiles', 'workspaces', 'projects', 'datasets', 'analysis_runs', 'conversations'] loop
    execute format(
      'create trigger set_updated_at before update on public.%I for each row execute function private.set_updated_at()', t);
  end loop;
  foreach t in array array['workspaces', 'projects', 'datasets'] loop
    execute format(
      'create trigger write_audit_log after insert or update or delete on public.%I for each row execute function private.write_audit_log()', t);
  end loop;
end
$$;
