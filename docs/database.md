# Database (planned)

Nothing is connected yet. Target: Supabase PostgreSQL.

- Schema changes are SQL migrations in `supabase/migrations/`, named
  `YYYYMMDDHHMMSS_description.sql`.
- Enable row level security on every table exposed through Supabase, with explicit policies.
- The secret (service role) key bypasses row level security: server-side only.
- Uploaded files belong in object storage, not in table rows. Store metadata in Postgres.
- DuckDB is for running analysis over files, not for application data.
- Another local Supabase stack on this machine already uses the default ports (54321, 54322).
  Give this project its own ports in `supabase/config.toml` before running `supabase start`,
  and never stop or reset the other stack.
