# DATAANALIX

AI-powered data analytics platform. **Current state: Phase 1 (foundation).** There is no
authentication, database, file upload, analytics feature or AI integration yet.

## Layout

| Path | Contents |
| --- | --- |
| `apps/web` | Next.js, React, TypeScript, Tailwind CSS |
| `services/api` | FastAPI backend and the AI provider interface |
| `analysis-engine` | Deterministic analytics (contracts only) |
| `packages/shared-types` | TypeScript types generated from the API schema |
| `supabase/migrations` | Future database migrations |
| `infrastructure` | Docker Compose and development Dockerfiles |
| `docs` | [PRD](docs/PRD.md), [architecture](docs/architecture.md), [database](docs/database.md), [API](docs/api.md) |

## Requirements (Windows)

- Node.js 22 or newer
- Python 3.12 or newer. Use the `py` launcher: plain `python` may only open the Microsoft Store.
- Git
- Docker Desktop (only for the Docker route)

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

Calling the virtual environment's `python.exe` directly means you never need to activate it,
so PowerShell's script execution policy does not get in the way.

Optional configuration:

```powershell
Copy-Item .env.example .env
```

## Run

Terminal 1, API (http://127.0.0.1:8000, interactive docs at `/docs`):

```powershell
services\api\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir services\api --reload --reload-dir services\api\app
```

The API reads `.env` from the repository root, if there is one.

Terminal 2, web app (http://localhost:3000):

```powershell
npm run dev:web
```

The home page shows whether it can reach the API.

### With Docker instead

```powershell
docker compose -f infrastructure/compose.yaml up --build --watch
```

To read `.env` from the repository root, add `--env-file .env` before `up`. Stop with Ctrl+C, then:

```powershell
docker compose -f infrastructure/compose.yaml down
```

## Test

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

## After changing an API model

```powershell
npm run generate:types
```

A backend test fails if you forget.

## Note on OneDrive

This folder is inside OneDrive, which syncs `node_modules`, `.venv` and `.next`. That can make
installs and first runs very slow and can lock files. A folder outside OneDrive, such as
`C:\dev\dataanalix`, with Git as the backup, avoids this.
