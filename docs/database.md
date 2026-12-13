# Database

Supabase PostgreSQL 17. Schema: [`supabase/migrations`](../supabase/migrations).

## Tables

```
auth.users 1-1 profiles 1-* workspaces 1-* projects 1-* datasets 1-* analysis_runs
                                              projects 1-* conversations 1-* messages
profiles 1-* usage_events        audit_logs (no foreign keys, append-only)
```

Deleting a user or workspace cascades to everything inside it. `usage_events` keep their rows
with an empty workspace; `audit_logs` keep their rows unchanged.

Every table inside a workspace also stores `workspace_id`, and links to its parent with a
composite foreign key `(parent_id, workspace_id)`. A row therefore cannot point into another
workspace, and every policy is the same simple test: is this workspace mine?

## Access rules

RLS is on for all nine tables. `anon` has no access at all. For a signed-in user (own rows only):

| Table | Read | Create | Change | Delete |
| --- | --- | --- | --- | --- |
| profiles | yes | by trigger | full_name, locale | with the auth user |
| workspaces | yes | name | name | yes |
| projects | yes | name, description | name, description | yes |
| datasets | yes | metadata | name, description | yes |
| conversations | yes | title | title | yes |
| messages | yes | role `user` only | no | yes |
| analysis_runs | yes | no | no | with the dataset |
| usage_events, audit_logs | yes | no | no | no |

"No" is enforced by missing grants, which is stricter than a policy. Dataset `status`,
`storage_path`, `row_count` and `column_count` are system-written for the same reason.

## Roles

- `dataanalix_api`: the backend's login. No privileges of its own; per request it switches to
  `authenticated` and sets the verified user id, so RLS also applies to the backend.
- The `service_role`/secret key bypasses RLS. Nothing in this repository uses it.
- The analytics worker (a later phase) needs a separate role to write analysis results and dataset status.

## Hosted project (not set up yet)

1. `npx supabase link`, then `npx supabase db push` (do not pass `--include-seed`).
2. `alter role dataanalix_api with password '<strong password>';`
3. Point `DATABASE_URL` at the pooler as `dataanalix_api.<project-ref>` with `?sslmode=require`.
4. Use asymmetric JWT signing keys; the API does not accept HS256.
5. In Auth settings keep anonymous sign-ins off and require email confirmation.

## Notes

- Another local Supabase stack on this machine uses ports 54321/54322; this project uses 553xx.
  Do not run `supabase stop --all`.
- Uploaded files will live in object storage, not in table rows.
- DuckDB is for running analysis over files, not for application data.
