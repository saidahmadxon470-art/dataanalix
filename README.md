# DATAANALIX

AI-powered data analytics platform. **Current state: Phase 20 (reports).**
Users sign in with Google or a Telegram code, create workspaces and projects, upload CSV and Excel files,
browse their rows with search and sorting, see a profile of each file (missing values, duplicate
rows, column statistics, quality findings), clean them into new versions (the original is never
changed), and download or delete them. Files are read the way shops write them: titles, totals,
`52 000,00 so'm`, a sheet for each month ([how](docs/reading-files.md)). They can draw charts from them (bar, line, area, pie,
scatter, histogram, box plot, correlation and more), save those and export them as PNG or SVG
([charts](docs/charts.md)). The API also calculates analyses (statistics, grouping, trends,
outliers, correlation; see [API](docs/api.md#analysis)); tables of those have no screen yet.
Projects can be renamed and deleted (after a confirmation that says what goes with them),
and projects, datasets, charts and the analysis history can be searched, filtered, sorted and
paged; every stored result can be reopened, and the dashboard shows recent activity
([workspace](docs/workspace.md)). The server can connect to an AI provider (OpenAI, or an open model at a host of your choice) behind a provider-neutral adapter,
with limits and usage records, and Settings shows its state and can test it
([AI](docs/ai.md)). Users can ask a dataset questions in English or Uzbek: the AI chooses the calculations, the
analytics engine runs them, and the answer shows the verified numbers apart from the AI's
explanation ([analyst](docs/analyst.md)). It needs a configured provider. Two open
models have answered its 90 test questions ([results](docs/ml-lab.md#the-exam-at-a-free-host)); no
customer's question yet. The AI can also quote reviewed guidance about methods, with its source and version, from a knowledge base that only administrators manage ([knowledge base](docs/knowledge-base.md)). An [evaluation system](docs/evaluation.md) measures the analytical workflows on fixed cases, with a scripted model or a real one. [Reports](docs/reports.md) turn a sales file into a PDF and Excel report in English or Uzbek, with every number labelled verified, partly verified or unverified. [Security](docs/security.md) covers the threat model, protections, tests and production requirements. A [Settings page](docs/settings.md) manages profile, picture, language, theme, notification preferences (nothing is sent yet), security and account deletion. A [Usage screen](docs/usage.md) shows each user's limits and what is left; limits are enforced by the server and AI cost is only ever an estimate. [Deployment](docs/deployment.md) describes the two ways prepared to host it (Vercel, free, or one small server; both with hosted Supabase), every production setting, smoke tests, backups, rollback and what is still pending; nothing has been deployed. [Production testing](docs/production-testing.md) records the local production-like tests of Phase 27 and why the app is not yet ready for a beta. The [limited beta](docs/beta.md) is prepared (invitations, Help, feedback) but not launched. [Performance](docs/performance.md) records what was measured and sped up in Phase 25, with benchmark commands and the configurable limits for heavy jobs. [Testing](docs/testing.md) lists the suites, how to run them, coverage and what is not tested. There are no dashboards of charts yet.

![Dashboard](docs/screenshots/dashboard-en.jpg)

![Upload](docs/screenshots/upload-en.jpg)

![Data preview](docs/screenshots/preview-en.jpg)

![Data profile](docs/screenshots/profile-en.jpg)

![Cleaning preview](docs/screenshots/cleaning-preview-en.jpg)

Records in the screenshots are test data.

## Layout

| Path | Contents |
| --- | --- |
| `apps/web` | Next.js, React, TypeScript, Tailwind CSS |
| `services/api` | FastAPI backend and the AI provider interface |
| `analysis-engine` | Deterministic analytics (profiling, cleaning, analysis operations); the API depends on it |
| `packages/shared-types` | TypeScript types generated from the API schema |
| `supabase` | Local stack config and SQL migrations |
| `infrastructure` | Docker Compose and development Dockerfiles |
| `docs` | [PRD](docs/PRD.md), [vision](docs/PRODUCT_VISION.md), [roadmap](docs/PRODUCT_ROADMAP.md), [decisions](docs/DECISIONS.md), [languages](docs/i18n.md), [architecture](docs/architecture.md), [database](docs/database.md), [API](docs/api.md), [how files are read](docs/reading-files.md), [authentication](docs/auth.md), [knowledge base](docs/knowledge-base.md), [evaluation](docs/evaluation.md), [ML lab](docs/ml-lab.md), [usage and limits](docs/usage.md), [settings](docs/settings.md) |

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

Start the database and file storage (ports 55321 and 55322; other Supabase projects are not
affected). The first start applies the migrations. It also says whether signing in with Google and
Telegram is ready.

```powershell
npm run db:start
```

If the database already existed, apply new migrations without losing data:

```powershell
npx supabase migration up --local
```

Then write the local settings: `apps/web/.env.local`, and the publishable key in `.env`, which
the API needs for files (run once, or again after the Supabase keys change):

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

### Always on, on this computer

To use the site rather than develop it. One command starts the database, the API with the Telegram
bot, and the web app (http://localhost:3000) as one set in Docker:

```powershell
npm run site:start
```

They need no open terminal, start again after a crash, and come back whenever Docker starts. Run the
command again after changing the code: it rebuilds first. AI stays off. This stops the site and its
bot, and leaves the database on:

```powershell
npm run site:stop
```

- Stop it before developing or running e2e: it uses the same ports, and Telegram gives the messages
  of a bot to one program at a time.
- For the site to come back after the computer restarts, switch on **Start Docker Desktop when you
  sign in to your computer** (Docker Desktop, Settings, General).
- While the computer is off or asleep, the site and the bot are off. Always on in the full sense
  needs a host: [Vercel and hosted Supabase](docs/deployment.md#vercel-and-hosted-supabase).

## Try it

Open http://localhost:3000/login and choose Google or a Telegram code; the first sign-in creates the
account. Until their keys are in `.env` the page answers "not set up yet": see
[how to get them](docs/auth.md#setting-it-up-on-your-machine).

## Upload settings

| Variable (`.env`) | Default | Meaning |
| --- | --- | --- |
| `SUPABASE_PUBLISHABLE_KEY` | written by `setup:env` | without it, uploads answer 503 |
| `MAX_UPLOAD_MB` | 50 | largest file; 50 is also the ceiling |
| `USER_STORAGE_QUOTA_MB` | 500 | total stored files per user |
| `PREVIEW_CACHE_DIR` | system temp folder | where paged copies of files are kept; contains user data |
| `PREVIEW_CACHE_MB` | 1024 | size of that folder; unused copies are also dropped after a day |
| `ANALYSIS_MAX_SECONDS` | 60 | an analysis running longer is stopped |
| `ANALYSIS_MEMORY_MB` | 384 | memory DuckDB may use for one analysis |
| `KNOWLEDGE_ENABLED` | true | give the AI reviewed guidance from the knowledge base; false answers without it |
| `KNOWLEDGE_SELF_APPROVAL` | false | true lets the author of a knowledge version also approve it (single-administrator setups only) |

After pulling a change to the Python dependencies, run the `pip install` line above again.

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

End-to-end sign-in, language, upload, preview, profile and cleaning tests, with the database, API and web app all running (they create and
remove their own test users):

```powershell
npm run test:e2e
```

The AI evaluation (scripted model, no paid calls; from `services/api`):

```powershell
.venv\Scripts\python.exe -m app.evaluation run
```

Model experiments (separate from the app; see [docs/ml-lab.md](docs/ml-lab.md) for the downloads, which need Docker):

```powershell
services\api\.venv\Scripts\python.exe experiments\lab\run.py --summary experiments\results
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
