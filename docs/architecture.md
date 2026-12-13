# Architecture

```
Browser --> Next.js (apps/web) --HTTP--> FastAPI (services/api)
                                              |-- AI provider interface (app/ai)
                                              |-- analysis-engine   (future)
                                              `-- Supabase Postgres (future)
```

## Decisions

| Decision | Reason |
| --- | --- |
| npm workspaces, no monorepo build tool | One JS app and one types package do not need one. |
| Browser talks to Next.js; Next.js server calls the API | No CORS setup, and the API address and future keys stay server-side. Revisit for large uploads, which should go straight to storage. |
| Types generated from OpenAPI | Pydantic models are the single source of truth; a test detects drift. |
| Analytics in a separate package | Testable without the web server; can move to a worker later. |
| AI behind a `Protocol` | No vendor SDK outside its adapter. The default provider refuses rather than faking output. |
| Health check is liveness only | There are no dependencies to probe yet. Add readiness with the database. |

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

Authentication, CI, structured logging and request IDs, rate limiting, background jobs,
production Dockerfiles.
