-- The AI analyst reuses `conversations` and `messages`.
--
-- A conversation is about one dataset (an original or a cleaned version is a dataset of its
-- own) and one sheet. Deleting the dataset deletes its conversations, like its charts and runs.
-- An assistant message keeps `metadata`: which calculations were run (ids into analysis_runs,
-- where the numbers live), what was asked and what could not be done. Never prompts.

alter table public.conversations
  add column dataset_id uuid,
  add column sheet integer not null default 0 check (sheet between 0 and 49),
  add foreign key (dataset_id, workspace_id)
    references public.datasets (id, workspace_id) on delete cascade;

alter table public.messages
  add column metadata jsonb not null default '{}'::jsonb
    check (jsonb_typeof(metadata) = 'object' and pg_column_size(metadata) <= 65536);

create index conversations_dataset_idx on public.conversations (dataset_id, updated_at desc)
  where dataset_id is not null;
create index conversations_updated_idx on public.conversations (workspace_id, updated_at desc);

-- Only the API's writer role adds analyst conversations and answers: a user cannot write an
-- answer in the assistant's name. Users keep reading and deleting their own.
grant insert (workspace_id, project_id, dataset_id, sheet, title) on public.conversations
  to dataanalix_writer;
grant update (updated_at) on public.conversations to dataanalix_writer;
grant insert (workspace_id, conversation_id, role, content, metadata, created_at)
  on public.messages
  to dataanalix_writer;

create policy conversations_writer_insert on public.conversations for insert
  to dataanalix_writer
  with check (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
create policy conversations_writer_update on public.conversations for update
  to dataanalix_writer
  using (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  )
  with check (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );
create policy messages_writer_insert on public.messages for insert to dataanalix_writer
  with check (
    workspace_id in (select w.id from public.workspaces w where w.owner_id = (select auth.uid()))
  );

-- Users could write assistant-looking messages with the browser's own role before; the
-- original policy already limits them to role = 'user'. Their `metadata` stays empty:
revoke insert on public.messages from authenticated;
grant insert (workspace_id, conversation_id, content) on public.messages to authenticated;
