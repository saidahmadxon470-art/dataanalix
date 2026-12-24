# Supabase

- `config.jsonc`: local stack settings (project `dataanalix`, ports 553xx). Start it with
  `npm run db:start`, which also hands it the Google keys from `.env`.
- `migrations/`: the schema. See [docs/database.md](../docs/database.md).
- `seed.sql`: local-only database password for the API role.
