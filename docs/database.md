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

RLS is on for all eleven tables. `anon` has no access at all. For a signed-in user (own rows only):

| Table | Read | Create | Change | Delete |
| --- | --- | --- | --- | --- |
| profiles | yes | by trigger | full_name, locale | with the auth user |
| workspaces | yes | name | name | yes |
| projects | yes | name, description | name, description | yes |
| datasets | yes | metadata | name, description | yes |
| file_deletions | no | no | no | no |
| conversations | yes | title | title | yes |
| messages | yes | role `user` only | no | yes |
| analysis_runs | yes | no (API writer only) | no | with the dataset |
| charts | yes | name, config | name, config | yes, and with the dataset |
| usage_events, audit_logs | yes | no | no | no |

"No" is enforced by missing grants, which is stricter than a policy. Dataset `owner_id`,
`status`, `storage_path`, `content_sha256`, `uploaded_at`, `column_names`, `row_count` and
`column_count` are system-written for the same reason, as is `parent_id`. The last three are filled when a file
is first previewed, from its first sheet. `owner_id` is set by a trigger from the
workspace, so it cannot be chosen by anyone.

## Roles

- `dataanalix_api`: the backend's login. No privileges of its own; per request it switches to
  `authenticated` and sets the verified user id, so RLS also applies to the backend.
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
| write | the API has just registered that path (the row is `uploading`) |
| replace | never (no update policy) |
| remove | own folder, and no dataset refers to the file |

Deleting a dataset, project or workspace adds its files to `file_deletions` in the same
transaction. The API then removes them; if Storage is down they stay queued and are retried on
the user's next deletion.

Not handled yet: files of an account that an administrator deletes stay in the bucket (nobody
is left to remove them), and so does the queue until a deletion by the same user. Both need the
background job planned under production foundations.

## Hosted project (not set up yet)

1. `npx supabase link`, then `npx supabase db push` (do not pass `--include-seed`).
2. `alter role dataanalix_api with password '<strong password>';`
3. Point `DATABASE_URL` at the pooler as `dataanalix_api.<project-ref>` with `?sslmode=require`.
4. Use asymmetric JWT signing keys; the API does not accept HS256.
5. Give the API `SUPABASE_PUBLISHABLE_KEY`; check that the `datasets` bucket is private.
   The upload migration has only been run on the local stack.
6. In Auth settings keep anonymous sign-ins off and require email confirmation.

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

Each analysis is stored once it has finished: `operation`, `operation_version`, `parameters`
(with filters and sheet), `status`, `result` (the data, the columns used and the source file's
checksum), `warnings` (codes) and `error_message` (a code). Results quote values from the
file; only the owner can read them, and they are removed with the dataset. Nothing removes old
runs yet.

## Charts

`charts` holds a name and a `config` (JSON, at most 64 KB) for one dataset, never values. Its
project is the dataset's. The composite key `(dataset_id, workspace_id)` stops a chart from
pointing at another workspace's dataset. Changes are recorded in `audit_logs`.
