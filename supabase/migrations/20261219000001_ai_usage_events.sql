-- AI calls are recorded in usage_events: who, which workspace, which provider and model, how
-- many tokens, how long and whether it worked. Never the prompt or the answer.
--
-- Users can read their own events (existing policy). Only the API's writer role can add them,
-- so a user cannot invent or hide usage. The metadata is the basis for cost tracking later.

grant insert on public.usage_events to dataanalix_writer;

create policy usage_events_insert on public.usage_events for insert to dataanalix_writer
  with check (
    user_id = (select auth.uid())
    and (
      workspace_id is null
      or workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
    )
  );

-- Reading a user's usage by kind and time (a later cost screen) without scanning everything.
create index usage_events_user_type_idx on public.usage_events (user_id, event_type, created_at desc);
