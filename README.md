# DATAANALIX

AI-powered data analytics platform. **Current state: Phase 5 (English and Uzbek).**
Users can register and sign in, create workspaces and projects, and browse their datasets
and analysis history. There is no file upload, analytics feature or AI integration yet; the
analyst screen is a layout for them.

![Dashboard](docs/screenshots/dashboard-en.jpg)

Records in the screenshots are test data.

## Layout

| Path | Contents |
| --- | --- |
| `apps/web` | Next.js, React, TypeScript, Tailwind CSS |
| `services/api` | FastAPI backend and the AI provider interface |
| `analysis-engine` | Deterministic analytics (contracts only) |
| `packages/shared-types` | TypeScript types generated from the API schema |
| `supabase` | Local stack config and SQL migrations |
| `infrastructure` | Docker Compose and development Dockerfiles |
| `docs` | [PRD](docs/PRD.md), [architecture](docs/architecture.md), [database](docs/database.md), [API](docs/api.md), [authentication](docs/auth.md) |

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

Then write the web app's local settings (`apps/web/.env.local`; run once, or again after
the Supabase keys change):

```powershell
npm run setup:env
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
docker compose --env-file .env -f infrastructure/compose.yaml up --build --watch
```

```powershell
docker compose --env-file .env -f infrastructure/compose.yaml down
```

## Try it

Open http://localhost:3000/signup. Local emails are not sent anywhere: read them at
http://127.0.0.1:55324 and open the link from there. How it works:
[authentication](docs/auth.md).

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

End-to-end sign-in tests, with the database, API and web app all running (they create and
remove their own test users):

```powershell
npm run test:e2e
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
