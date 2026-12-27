# Architecture

```
Browser --> Next.js (apps/web) --HTTP--> FastAPI (services/api)
                                              |-- Supabase Postgres (RLS)
                                              |-- AI provider interface (app/ai)
                                              `-- analysis-engine   (profiling, cleaning, analytics)
Supabase Auth issues tokens; the API verifies them with the public keys.
```

## Decisions

| Decision | Reason |
| --- | --- |
| npm workspaces, no monorepo build tool | One JS app and one types package do not need one. |
| Browser talks to Next.js; Next.js server calls the API | No CORS setup, and the API address, tokens and keys stay server-side. |
| Only uploaded files go from the browser straight to Supabase Storage | With a one-time address, so the token stays server-side. A request to a serverless host carries 4.5 MB at most, files are up to 50 MB. The API reads the file once it has arrived, and only then is it a dataset ([steps](api.md#uploading)). |
| No process has to stay on between requests | The site can run on Vercel, where nothing does. A request can wait for its own preview index, Telegram can bring the bot's messages, sign-in codes are in the database, and a database connection that was idle is not trusted. On a server or your computer the older way stays: work goes on in the background, and the bot asks Telegram. |
| Types generated from OpenAPI | Pydantic models are the single source of truth; a test detects drift. |
| Preview reads a per-file SQLite index, built on first view | Paging, search and sorting without holding a file in memory, using what ships with Python. It is a disposable cache on the API server, so several API servers would each build their own. DuckDB or Polars can replace it behind `app/preview/index.py`. |
| How a file is written is understood in one place, when the index is made | Money such as `52 000,00`, dates, titles, totals and month sheets are settled once, so the table, analyses, reports and the check cannot disagree. Each conclusion is kept as a note that people see. The rules are in `analysis-engine`; see [reading-files.md](reading-files.md). |
| Profiling runs on the preview index and is stored per dataset | One column's distinct values at a time, so memory follows the largest column rather than the file. |
| Cleaning rewrites a throwaway copy of the preview index | Preview and apply run the same code, so what was confirmed is what is saved. The original file and its index are only read. The cell rules are in `analysis-engine`. |
| A cleaned version is a new dataset, saved as CSV | Every existing feature and rule applies to it at once. Excel formatting and other sheets are not carried over. |
| Analytics in a separate package | Testable without the web server; can move to a worker later. |
| Analysis uses Pandas, and DuckDB from 1,000,000 cells (rows x columns read) | Both get the same typed values and give the same answers (tested). Measured on 800,000 rows: similar speed, DuckDB needs less memory and can work on disk. |
| Analysis parses the preview index on each request | One set of rules for reading values. It is most of the time on large files; a typed columnar cache would remove it. |
| Analysis runs inside the request, two at a time, 60 s at most | Enough for files up to 50 MB; no worker or job table to maintain yet. |
| Analysis operations are fixed functions with checked settings | Nothing a user or a model sends is run as code or SQL; DuckDB gets no access to other files and no extensions. |
| Reports reuse analysis runs and their verification records, withhold failed numbers, and are immutable snapshots of aggregates in a private bucket | A report must never show a number the verifier rejected, and must not recalculate what exists. See [reports.md](reports.md). |
| Verification is a second implementation in plain Python, stored as insert-only records | A check that reuses the engine's own code would repeat its mistakes. The AI never sets a status; a result that cannot be checked is `unverified`, not `verified`. See [verification.md](verification.md). |
| AI behind a `Protocol` | No vendor SDK outside its adapter. The default provider refuses rather than faking output. |
| `/health` is liveness, `/health/ready` checks the database | A database outage should not restart healthy processes. |
| Backend talks SQL to Postgres, not the Data API | Real transactions, and testable with the same RLS rules. |
| RLS applies to the backend | A forgotten filter in code cannot leak another user's rows. |
| No ORM | The SQL migrations are the only schema definition. |
| pg8000 driver (pure Python) | Windows Smart App Control blocked psycopg's native library on the development machine. |
| All auth on the Next.js server, `httpOnly` cookies | Scripts in the browser cannot read tokens. See [authentication](auth.md). |
| No `cacheComponents` / partial prefetching | Every page depends on the signed-in user, so nothing is worth prerendering and private content is never cached. |
| Routes, services, `db` | Routes handle HTTP, services hold rules, `db` holds SQL. |

## Web interface

- Design tokens (colour, radius, translucent panes) are in `apps/web/src/app/globals.css`, with a
  light and a dark set.
- Five places in the menu, in the words of a shop: Home, Files, AI assistant, Reports, Settings. What an
  analyst needs besides (chart builder, calculation log, knowledge base, exams, usage) is folded under
  "For analysts", and is a tap away on the page of a file.
- Shared components are in `apps/web/src/components`; the frame around signed-in pages is
  `components/shell`. Pages are Server Components; client code is limited to forms, the
  dialog, the menus and the retry button.
- Menus and the mobile drawer use the browser's `popover`, the dialog uses `<dialog>`, icons
  are inline SVG. No UI or icon package.
- Text is in `apps/web/messages`, in Uzbek, Russian and English ([i18n.md](i18n.md)).
- List pages keep their search, filters and page in the address (a plain GET form), so they
  work without a script and can be reloaded; the API checks every value
  ([workspace.md](workspace.md)).
- Charts are drawn with Apache ECharts from values the API calculated; a saved chart stores
  only its description ([charts.md](charts.md)).

## AI and analytics strategy

- **Providers:** add an adapter in `services/api/app/ai/` and register it in `registry.py`.
  There is one for OpenAI and one for hosts of open models ([ai.md](ai.md)); callers use `AIService`,
  which adds input limits, a per-user request guard and usage records. Structured (JSON schema)
  output is supported; streaming is added when a feature needs it.
- **Analyst (Phase 14):** `app/analyst/` turns a question into at most three engine operations
  chosen by the model in a fixed form, runs them through the existing analysis service, then
  has the model explain the results and rejects an explanation with numbers the engine did not
  produce. See [analyst.md](analyst.md).
- **Planner (Phase 15):** `app/analyst/planner.py` builds a typed analysis plan from the model's form and
  checks every step against the dataset's column types and profile before any calculation; the
  service then executes the plan through the same engine path. Planning, confirmation and execution
  are separate functions (`make_plan`, `execute`, `confirm`) so a verification step can sit between
  them later. `app/analyst/matching.py` writes the names in a plan as the table has them, or makes the
  plan wait for the person; the model is not shown the names.
- **Division of work:** the AI may propose which operation to run and describe its result. The
  `analysis-engine` computes every number. Do not execute model-generated code without a sandbox.
- **Knowledge base (Phase 17):** versioned, reviewed notes on methods in `app/knowledge/`
  (sources, entries, versions, review workflow, keyword retrieval, safety scan), supplied to the
  analyst and planner as quoted reference data with source and version. See
  [knowledge-base.md](knowledge-base.md).
- **Evaluation (future):** a fixed set of datasets and questions with known answers, run on every
  change to prompts, models or operations. Build it together with the first AI feature, not after.
- **GPU:** not needed for these features with a hosted model. For later experiments, use free
  Kaggle, Google Colab or Hugging Face notebooks with public or synthetic data only, never customer
  data. Put any remote GPU service behind its own adapter. Free tiers have changing limits and are
  not suitable for serving production traffic.

## Evaluation

The evaluation runner calls the same planner, engine, verifier, explanation check and retrieval
functions as the application; only the model is replaced (a script, or the configured provider).
Expected values come from code that does not use the engine. See [evaluation.md](evaluation.md).

## ML lab

`experiments/` is outside the application: nothing in `services/` or `apps/` imports it and no
experimental model is registered as a provider. It reuses the Phase 18 runner through the same
`AIProvider` protocol, so any model can be measured without changing production code. See
[ml-lab.md](ml-lab.md).

## Usage and limits

Every metered operation is reserved before it runs, under a per-user lock in the database, and
settled or released after. Limits and plans are rows, windows are UTC, and the web Usage screen
only displays what `GET /usage` says. See [usage.md](usage.md).

## User settings

Preferences live on `profiles` and are read by the server for every request, so language and
theme follow the user and the first paint is right. Account deletion is ordered (rows, then
files, then the auth user) so that a failure leaves a retryable account instead of orphaned
files; the API still holds no key that bypasses security. See [settings.md](settings.md).

## Security

Layers, outermost first: the page policy and same-site rule in the web proxy; the signed-in
user's own token on every call; a per-user request limit; the API's authorization; row level
security and storage policies. Each layer is tested alone. See [security.md](security.md).

## Deferred on purpose

Request IDs, a shared rate-limit store, background jobs, a typed columnar cache for analysis.
Structured logs, production Dockerfiles and a CI file were added in Phase 26 (see [deployment.md](deployment.md)).
