# DATAANALIX

A site that reads a sales file and says in plain words how the business is doing, in Uzbek, Russian and
English. It is made for the owner of a shop who has never opened a chart, and has the tools of a data
analyst one step further.

| | |
| --- | --- |
| ![The desk](docs/screenshots/desk-uz.jpg) | ![The desk on a phone, dark](docs/screenshots/desk-ru-phone.jpg) |

The shop in the pictures is invented.

## What it does

- **Reads files the way shops write them**: CSV and Excel, titles above the table, totals under it,
  `52 000,00 so'm`, a sheet for each month ([how](docs/reading-files.md)).
- **[The desk](docs/dashboard.md)**: sales, profit, growing or falling, the best goods, goods sold at a loss,
  goods that stopped selling, the best day of the week, the week to come. Without AI, for every file.
- **[Why it changed](docs/dashboard.md#why-it-changed)**: a fall or a rise split into receipts, prices, pieces and
  goods, with the holidays and the owner's own notes about those days beside it.
- **[Several files in one](docs/combining.md)**: months under one another, or the costs of a price list added to the
  sales. Repeated rows and names that were not found are told before anything is saved.
- **[AI assistant](docs/analyst.md)**: a question in the person's own words. The model only plans and words;
  our engine calculates, a second calculation checks it, and one line says what was counted. It needs a
  provider: [several models in turn](docs/ai.md), also open ones and free ones
  ([how well each does](docs/ml-lab.md)).
- **[Reports](docs/reports.md)** as a page, a PDF and an Excel file: for the whole file, a month or own dates,
  beside the time before. Each number is labelled verified, partly verified or not verified.
- **For analysts**: a [chart builder](docs/charts.md), a table with search and sorting, statistics of each
  column, [cleaning](docs/cleaning.md) into a new version (the original is never changed), folders, and
  the history of every calculation.
- **Accounts**: people [sign in](docs/auth.md) with Google or with a code from a Telegram bot. They have
  [settings](docs/settings.md), [limits](docs/usage.md), and can delete everything they have here.

For administrators there are reviewed guidance for the AI ([knowledge base](docs/knowledge-base.md)) and
fixed cases that measure it ([evaluation](docs/evaluation.md)).

## Where it stands

It runs [on the owner's computer](#always-on-on-this-computer). It is **not published**, and nobody but the
owner uses it. Ready for later: [two ways to host it](docs/deployment.md) and a
[small beta](docs/beta.md). What is still open is in the [roadmap](docs/PRODUCT_ROADMAP.md) and the
[decisions](docs/DECISIONS.md); how it is tested, and what is not, in [testing](docs/testing.md);
threats and protections in [security](docs/security.md); speed in [performance](docs/performance.md).

## Layout

| Path | Contents |
| --- | --- |
| `apps/web` | Next.js, React, TypeScript, Tailwind CSS |
| `services/api` | FastAPI backend and the AI provider interface |
| `analysis-engine` | Deterministic analytics (profiling, cleaning, analysis operations); the API depends on it |
| `packages/shared-types` | TypeScript types generated from the API schema |
| `supabase` | Local stack config and SQL migrations |
| `infrastructure` | Docker Compose and development Dockerfiles |
| `docs` | [PRD](docs/PRD.md), [vision](docs/PRODUCT_VISION.md), [roadmap](docs/PRODUCT_ROADMAP.md), [decisions](docs/DECISIONS.md), [languages](docs/i18n.md), [the desk](docs/dashboard.md), [architecture](docs/architecture.md), [database](docs/database.md), [API](docs/api.md), [how files are read](docs/reading-files.md), [cleaning](docs/cleaning.md), [authentication](docs/auth.md), [knowledge base](docs/knowledge-base.md), [evaluation](docs/evaluation.md), [ML lab](docs/ml-lab.md), [usage and limits](docs/usage.md), [settings](docs/settings.md) |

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
command again after changing the code: it rebuilds first.

AI is on there with the owner's free Google key (`EXAM_GOOGLE_KEY` in `.env`). Google may read what is sent
to its free service: the question, the names of the columns, and the calculated results, never the rows
([what is sent](docs/ai.md)). To switch AI off, or when you have no such key, write `HOME_AI=none` in
`infrastructure/home.env` before starting the site.

This stops the site and its bot, and leaves the database on:

```powershell
npm run site:stop
```

- Stop it before developing or running e2e: it uses the same ports, and Telegram gives the messages
  of a bot to one program at a time.
- For the site to come back after the computer restarts, switch on **Start Docker Desktop when you
  sign in to your computer** (Docker Desktop, Settings, General).
- `npm run site:old` starts the site as it looked before the redesign of 2026-12-27, from saved images, on
  the same data. It opens what the new one made; Russian becomes Uzbek there, and it has no AI.
  `npm run site:start` brings the new one back.
- If starting or stopping hangs for minutes, often after the electricity was off and the Wi-Fi came back, the
  network inside Docker is stuck. Restart Docker Desktop (every project in it stops for that time), then
  `npm run site:start`.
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
