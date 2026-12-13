# DATAANALIX

AI-powered data analytics platform. **Current state: Phase 2 (database and backend).**
There is a Postgres schema with row level security and a CRUD API. There is no sign-in
screen, file upload, analytics feature or AI integration yet.

## Layout

| Path | Contents |
| --- | --- |
| `apps/web` | Next.js, React, TypeScript, Tailwind CSS |
| `services/api` | FastAPI backend and the AI provider interface |
| `analysis-engine` | Deterministic analytics (contracts only) |
| `packages/shared-types` | TypeScript types generated from the API schema |
| `supabase` | Local stack config and SQL migrations |
| `infrastructure` | Docker Compose and development Dockerfiles |
| `docs` | [PRD](docs/PRD.md), [architecture](docs/architecture.md), [database](docs/database.md), [API](docs/api.md) |

## Requirements (Windows)

- Node.js 22 or newer
- Python 3.12 or newer. Use the `py` launcher: plain `python` may only open the Microsoft Store.
- Git
- Docker Desktop, running (the local database needs it)

## Install

Run in PowerShell from the repository root.

```powershell
npm install
```

```powershell
py -m venv services\api\.venv
```

```powershell
services\api\.venv\Scripts\python.exe -m pip install -c services\api\constraints.txt -e "services\api[dev]" -e analysis-engine
```

```powershell
Copy-Item .env.example .env
```

Calling the virtual environment's `python.exe` directly means you never need to activate it.

## Run

Start the database (ports 55321 and 55322; other Supabase projects are not affected).
The first start applies the migrations.

```powershell
npm run db:start
```

Terminal 1, API (http://127.0.0.1:8000, interactive docs at `/docs`):

```powershell
services\api\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir services\api --reload --reload-dir services\api\app
```

Terminal 2, web app (http://localhost:3000):

```powershell
npm run dev:web
```

Stop the database when you are done:

```powershell
npm run db:stop
```

### API and web in Docker instead

With the database started:

```powershell
docker compose -f infrastructure/compose.yaml up --build --watch
```

```powershell
docker compose -f infrastructure/compose.yaml down
```

## Try the API

There is no sign-in screen yet, so create a test user by hand. Get the local publishable key:

```powershell
$key = (npx supabase status -o json 2>$null | ConvertFrom-Json).PUBLISHABLE_KEY
```

```powershell
$token = (Invoke-RestMethod -Method Post http://127.0.0.1:55321/auth/v1/signup -Headers @{apikey=$key} -ContentType application/json -Body (@{email="me@example.test"; password="local-test-password"} | ConvertTo-Json)).access_token
```

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/v1/workspaces -Headers @{Authorization="Bearer $token"} -ContentType application/json -Body '{"name":"Sales"}'
```

A second signup with the same email fails; use `/auth/v1/token?grant_type=password` to sign in again.

## Test

With the database started (without it, the database tests are **skipped**):

```powershell
services\api\.venv\Scripts\python.exe -m pytest services\api
```

```powershell
services\api\.venv\Scripts\python.exe -m pytest analysis-engine
```

```powershell
services\api\.venv\Scripts\python.exe -m ruff check services\api analysis-engine
```

```powershell
npm run test:web
```

```powershell
npm run lint
```

```powershell
npm run typecheck
```

```powershell
npm run build
```

## Changing the database

Add a new file in `supabase/migrations/` (never edit an applied one once it is shared), then
rebuild the local database, which **deletes its data**:

```powershell
npm run db:reset
```

## After changing an API model

```powershell
npm run generate:types
```

A backend test fails if you forget.

## Note on OneDrive

This folder is inside OneDrive, which syncs `node_modules`, `.venv` and `.next`. That can make
installs and first runs very slow and can lock files. A folder outside OneDrive, such as
`C:\dev\dataanalix`, with Git as the backup, avoids this.
