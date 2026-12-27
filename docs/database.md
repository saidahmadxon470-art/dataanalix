# Database

Supabase PostgreSQL 17. Schema: [`supabase/migrations`](../supabase/migrations).

## Tables

```
auth.users 1-1 profiles 1-* workspaces 1-* projects 1-* datasets 1-* analysis_runs
                                              projects 1-* conversations 1-* messages
datasets 1-0..1 dataset_profiles
datasets 1-* datasets   (parent_id: cleaned versions, same workspace)
profiles 1-* usage_events        audit_logs (no foreign keys, append-only)
```

Deleting a user or workspace cascades to everything inside it. `usage_events` keep their rows
with an empty workspace; `audit_logs` keep their rows unchanged.

Every table inside a workspace also stores `workspace_id`, and links to its parent with a
composite foreign key `(parent_id, workspace_id)`. A row therefore cannot point into another
workspace, and every policy is the same simple test: is this workspace mine?

## Access rules

RLS is on for all tables (the reports table and its private `reports` bucket are described in [reports.md](reports.md)). `anon` has no access at all. For a signed-in user (own rows only):

| Table | Read | Create | Change | Delete |
| --- | --- | --- | --- | --- |
| profiles | yes | by trigger | full_name, locale | with the auth user |
| workspaces | yes | name | name | yes |
| projects | yes | name, description | name, description | yes |
| datasets | yes | metadata | name, description | yes |
| reports | yes | no (system only) | no (system only, while generating) | yes |
| file_deletions | no | no | no | no |
| conversations | yes | title | title | yes |
| messages | yes | role `user` only | no | yes |
| analysis_runs | yes | no (API writer only) | no | with the dataset |
| result_verifications | yes | no (API writer only) | never (a trigger refuses updates) | with the dataset |
| charts | yes | name, config | name, config | yes, and with the dataset |
| usage_events, audit_logs | yes | no | no | no |

"No" is enforced by missing grants, which is stricter than a policy. Dataset `owner_id`,
`status`, `storage_path`, `content_sha256`, `uploaded_at`, `column_names`, `row_count` and
`column_count` are system-written for the same reason, as is `parent_id`. The last three are filled when a file
is first previewed, from its first sheet. `owner_id` is set by a trigger from the
workspace, so it cannot be chosen by anyone. `desk_choice` is what the owner set right on the desk
(the sheet, and the column of each role with its name): the API writes it after checking that the columns can
be used that way. `day_notes`, what the owner wrote about certain days, is written the same way.
`combined_from` (id and name of each file that a [combined](combining.md) one was made from) is set once, when it is
made. It is text and not a key: the new file stays when one of them is deleted.

## Roles

- `dataanalix_api`: the backend's login. Per request it switches to `authenticated` and sets the
  verified user id, so RLS also applies to the backend. By itself it can use one table, the
  [sign-in codes](#sign-in-codes), because nobody has signed in yet at that moment.
- `dataanalix_writer`: what the backend switches to for the few statements that record an
  upload. Same row level security as the user, plus the file columns and the deletion queue.
  Only `dataanalix_api` can assume it; the Data API cannot.
- The `service_role`/secret key bypasses RLS. Nothing in this repository uses it.
- A background worker (not built) would need a role of its own.

## Files

Originals are kept unchanged in the private Storage bucket `datasets`
(`<owner>/<project>/<dataset>/original.<csv|xlsx>`), created by the migration.

| Storage action with a user's token | Allowed when |
| --- | --- |
| read, sign | the path is in the user's own folder |
| write | the API has just registered that path (the row is `uploading`), and the file has the size that was announced there |
| replace | never (no update policy) |
| remove | own folder, and no dataset refers to the file |

The browser sends a file straight to Storage, with an address that works for two hours. Storage asks
the policies when the address is made, not when the file arrives, so a trigger on `storage.objects`
(`check_dataset_file`, migration `20261229000002`) asks again at that moment: is this file still
expected, and does it have the announced size? The API then reads the file, and only what it accepts
becomes `ready`.

Deleting a dataset, project or workspace adds its files to `file_deletions` in the same
transaction. The API then removes them; if Storage is down they stay queued and are retried on
the user's next deletion.

Not handled yet: files of an account that an administrator deletes stay in the bucket (nobody
is left to remove them), and so does the queue until a deletion by the same user. Both need the
background job planned under production foundations.

## Sign-in codes

Migration `20261229000001`: `private.sign_in_codes` holds the codes and one-time tickets of a
[Telegram sign-in](auth.md#signing-in-with-a-telegram-code) for the minutes they work. The secret of
the browser and the tickets are kept only as SHA-256, so a copy of the table signs nobody in; it does
show who was signing in (Telegram's number, name and username) and the 6 digits, which work only
together with that browser. Only `dataanalix_api` can use the table: the Data API does not reach the
schema, and no other role has rights. Whoever makes a new code removes the expired ones, and so does
`/upkeep`, which a scheduler calls ([deployment](deployment.md#the-settings-on-vercel)).

## Hosted project (created 2026-12-24, still empty)

1. `npx supabase link`, then `npx supabase db push` (do not pass `--include-seed`).
2. `alter role dataanalix_api with password '<strong password>';`
3. Point `DATABASE_URL` at the pooler as `dataanalix_api.<project-ref>` with `?sslmode=require`: in
   transaction mode (port 6543) from Vercel. The direct address answers only over IPv6 on the free
   plan.
4. Use asymmetric JWT signing keys; the API does not accept HS256.
5. Give the API `SUPABASE_PUBLISHABLE_KEY`; check that the `datasets` bucket is private.
   The upload migration has only been run on the local stack.
6. In Auth settings keep anonymous sign-ins and the Email provider off, and set up Google and
   Telegram: [checklist](auth.md#hosted-project-checklist).

## Notes

- Another local Supabase stack on this machine uses ports 54321/54322; this project uses 553xx.
  Do not run `supabase stop --all`.
- Uploaded files live in object storage, not in table rows.
- DuckDB is for running analysis over files, not for application data.

## Dataset profiles

`dataset_profiles` holds what profiling found, with the rules' version and the file's checksum.
Owners can read it; only the API's writer role can write it. It quotes some values from the
file and is removed with the dataset.

## Cleaned versions

A cleaned version is an ordinary `datasets` row with its own file, plus `parent_id`, so preview,
profile, download, quota and deletion work the same way. Deleting a dataset deletes the versions
made from it (and theirs); their files are queued for removal like any other. The history is in
`analysis_runs`: the steps in `parameters`, the counts and new dataset in `result`. It belongs to
the source dataset and is removed with it. `dataanalix_writer` may insert runs for the user's own
workspaces; users can only read them.

## Analysis runs

Each analysis is stored once it has finished: `operation`, `operation_version` (of the engine and of the
rules that files are read by, such as `5.6`), `parameters` (with filters and sheet), `status`,
`result` (the data, the columns used and the source file's checksum), `warnings` (codes) and
`error_message` (a code). Results quote values from the file; only the owner can read them, and they
are removed with the dataset. Nothing removes old runs yet.

## Charts

`charts` holds a name and a `config` (JSON, at most 64 KB) for one dataset, never values. Its
project is the dataset's. The composite key `(dataset_id, workspace_id)` stops a chart from
pointing at another workspace's dataset. Changes are recorded in `audit_logs`.

## History and workspace screens

Phase 12 added no tables. Lists, history and the activity feed read `projects`, `datasets`,
`analysis_runs` and `charts`, so a screen cannot disagree with the record it shows and nothing
is kept twice. The migration `20261218000001` only adds indexes that match how they are read:
`(workspace_id, updated_at desc)` on projects, `(workspace_id, created_at desc)` on datasets,
analysis runs and charts, `(workspace_id, status, created_at desc)` on analysis runs (failed
and completed are listed apart), and uploads of originals by `uploaded_at`. It replaces the
two single-column `workspace_id` indexes they supersede.

Deleting is by the existing foreign keys, in one transaction: a project takes its datasets,
conversations, and through the datasets their charts, runs and cleaned versions; a dataset
takes its cleaned versions (`parent_id`), charts and runs. Each deleted file is queued in
`file_deletions` by the existing trigger. Nothing is left pointing at a deleted row; the audit
trail (`audit_logs`: who, which table, which record, never contents) is kept. A cleaning run
keeps the id of the version it made inside its result; when that version is deleted the
history says so instead of linking.

Search is `ilike` on names inside the caller's own rows (row level security narrows first).
No trigram index: one user's rows are few. Add one if a single account grows to tens of
thousands of rows.

## AI usage records

Migration `20261219000001` lets the API's writer role insert into `usage_events` (a policy
requires `user_id` to be the caller and the workspace to be theirs), so users cannot add or hide
usage; they still read only their own. Each AI call stores `event_type = 'ai_completion'`,
`quantity` = total tokens and metadata (provider, model, purpose, status, error code, tokens,
latency, provider request id). Never prompts or answers. It also adds an index on
`(user_id, event_type, created_at desc)` for reading usage later.

## Usage and limits (Phase 21)

Migration `20261225000001`: `usage_events` gains `state` (reserved, settled, released),
`cost_micros`, `cost_basis`, `provider_request_id` (unique per user); the writer role loses plain
insert and uses `usage_reserve`, `usage_settle`, `usage_release`. New tables `plans`,
`usage_metrics`, `plan_limits`, `user_plans`, `user_limit_overrides`, `limit_changes`
(append-only audit), `model_prices`. Triggers cap projects and datasets (SQLSTATE `DL001`).
`usage_overview` returns what the Usage screen shows; `usage_admin_*` change limits;
`usage_prune` is the retention job. Windows are UTC. Details: [usage.md](usage.md).

## User settings (Phase 22)

Migration `20261226000001`: `profiles` gains `theme` (check: system, light, dark),
`notify_product`, `notify_usage` and `avatar_updated_at`, all updatable by their owner. Private
bucket `avatars` (1 MB, png/jpeg/webp) whose policies allow only `<user id>/avatar` to its
owner. `account_events` (append-only, `user_ref` = SHA-256 of the user id, `user_id` cleared on
deletion) written only by `record_account_event`. `delete_my_account()` refuses while the user's
files are queued (`DL002`) or a workspace remains (`DL003`), records the event and deletes the
auth user. Since `20261229000003` it takes the user's row before anything else, so deletions at the
same moment go one after another, and one that finds the account gone does nothing. Both functions
are executable by the API's writer role only. See [settings.md](settings.md).

## Analyst conversations

Migration `20261220000001` adds `conversations.dataset_id` (composite key with the workspace,
deleted with the dataset) and `sheet`, and `messages.metadata` (JSON object, at most 64 KB).
The API's writer role gets insert grants and policies (own workspace only) so that answers
are written by the server; the browser's role can still insert only `user` messages with
content, and cannot set `metadata` or `role`. Users read and delete their own through the
existing policies. Indexes: `(dataset_id, updated_at desc)` and `(workspace_id, updated_at desc)`
on conversations.

Phase 15 needs no migration. A plan is stored in `messages.metadata.plan` of the assistant message
(status `plan` while it waits, later answers hold `plan_message_id`). The plan holds the dataset's
content hash; it is not a security boundary (only the writer role can insert messages) but it stops
a plan running on a changed file.

## Knowledge base

Migration `20261222000001`. Tables: `knowledge_admins` (who may manage; read-only for users, no
write policy for any role the API or browser uses), `knowledge_sources` (attribution only),
`knowledge_entries` (identity: `scope` public or workspace, `slug`, `language`,
`active_version_id`, `archived_at`), `knowledge_versions` (wording, status, review fields,
`flags`, `content_sha256`) and `knowledge_events` (append-only trail written by triggers).

- Users (`authenticated`) can **select** only: live entries and their approved live versions
  (public, or in a workspace they own), and the sources of those. Administrators see everything.
  No browser role can insert, update or delete.
- The API's writer role can insert and update only the columns the workflow needs, and every
  policy requires `public.is_knowledge_admin()`.
- A trigger on `knowledge_versions` refuses any change except `status` and the review fields, and
  any status move outside the workflow (for example `approved` back to `draft`). A check refuses
  `approved` without a source and a reviewer.
- `knowledge_events` is filled by `security definer` triggers from `auth.uid()`, so the trail
  holds ids and notes but never text.
- Deleting a workspace deletes its private entries; public entries are unaffected.

## Evaluation

Migration `20261223000001`. `evaluation_runs` (provenance and summary) and `evaluation_results`
(one row per case). Synthetic cases only; no customer data. Both are readable only by knowledge
administrators, and the API's writer role may only insert (own runs); there is no update or delete
grant, so history is append-only through the application. To undo:
`drop table public.evaluation_results, public.evaluation_runs;`
