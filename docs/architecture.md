# Architecture

```
Browser --> Next.js (apps/web) --HTTP--> FastAPI (services/api)
                                              |-- Supabase Postgres (RLS)
                                              |-- AI provider interface (app/ai)
                                              `-- analysis-engine   (profiling, cleaning rules)
Supabase Auth issues tokens; the API verifies them with the public keys.
```

## Decisions

| Decision | Reason |
| --- | --- |
| npm workspaces, no monorepo build tool | One JS app and one types package do not need one. |
| Browser talks to Next.js; Next.js server calls the API | No CORS setup, and the API address, tokens and keys stay server-side. Uploads are streamed the same way: the API must see the bytes to check them, and files are at most 50 MB. Revisit (direct, signed uploads plus a checking job) before raising that limit. |
| Types generated from OpenAPI | Pydantic models are the single source of truth; a test detects drift. |
| Preview reads a per-file SQLite index, built on first view | Paging, search and sorting without holding a file in memory, using what ships with Python. It is a disposable cache on the API server, so several API servers would each build their own. DuckDB or Polars can replace it behind `app/preview/index.py`. |
| Profiling runs on the preview index and is stored per dataset | One column's distinct values at a time, so memory follows the largest column rather than the file. Pandas would hold the whole file in memory and adds compiled libraries, which Windows Smart App Control can block. |
| Cleaning rewrites a throwaway copy of the preview index | Preview and apply run the same code, so what was confirmed is what is saved. The original file and its index are only read. No Pandas, for the reasons above; the cell rules are in `analysis-engine`. |
| A cleaned version is a new dataset, saved as CSV | Every existing feature and rule applies to it at once. Excel formatting and other sheets are not carried over. |
| Analytics in a separate package | Testable without the web server; can move to a worker later. |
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

- Design tokens (colour, radius) are in `apps/web/src/app/globals.css`. Light theme with a
  dark sidebar.
- Shared components are in `apps/web/src/components`; the frame around signed-in pages is
  `components/shell`. Pages are Server Components; client code is limited to forms, the
  dialog, the menus and the retry button.
- Menus and the mobile drawer use the browser's `popover`, the dialog uses `<dialog>`, icons
  are inline SVG. No UI or icon package.
- Text is in `apps/web/messages`, in English and Uzbek ([i18n.md](i18n.md)).

## AI and analytics strategy

- **Providers:** add an adapter in `services/api/app/ai/` and register it in `registry.py`.
  An OpenAI adapter is the first candidate. Streaming and structured output are added to the
  interface when a feature needs them.
- **Division of work:** the AI may propose which operation to run and describe its result. The
  `analysis-engine` computes every number. Do not execute model-generated code without a sandbox.
- **Knowledge base (future):** versioned, reviewed notes on methods (when a test applies, its
  assumptions, common mistakes), supplied to the model as context.
- **Evaluation (future):** a fixed set of datasets and questions with known answers, run on every
  change to prompts, models or operations. Build it together with the first AI feature, not after.
- **GPU:** not needed for these features with a hosted model. For later experiments, use free
  Kaggle, Google Colab or Hugging Face notebooks with public or synthetic data only, never customer
  data. Put any remote GPU service behind its own adapter. Free tiers have changing limits and are
  not suitable for serving production traffic.

## Deferred on purpose

CI, structured logging and request IDs, rate limiting, background jobs,
production Dockerfiles.
