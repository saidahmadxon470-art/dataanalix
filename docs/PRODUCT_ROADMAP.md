# Product roadmap

Phases 1 to 7 are done. **Phases 8 onward are a proposal**, ordered by what depends on what.
The owner sets the scope of each phase when it starts, and may reorder them. No dates are
promised. The goal behind them is in [PRODUCT_VISION.md](PRODUCT_VISION.md).

## Done

| Phase | Delivered |
| --- | --- |
| 1 | Repository, web and API skeletons, tests, Docker |
| 2 | Database schema, row level security, CRUD API |
| 3 | Authentication and profiles |
| 4 | Main interface and the layout of the analyst workspace |
| 5 | English and Uzbek |
| 6 | CSV and Excel upload: private storage, validation, dataset list, details, download and deletion (verified on the local stack; no hosted deployment yet) |
| 7 | Data preview: paged table, search, sorting, detected column types, Excel sheets (verified on the local stack) |

## Proposed

| Phase | Scope | Needs | Before it is finished |
| --- | --- | --- | --- |
| 8 | Data profiling: statistics per column; stored types | 7 | Known-answer tests; row and column counts and names are already recorded by the preview |
| 9 | Analytics engine and worker: first operations, descriptive statistics, run history | 8 | A worker database role; choose DuckDB, Pandas or Polars per operation; known-answer tests |
| 10 | Charts and dashboards | 9 | Accessible charts; numbers formatted by language |
| 11 | AI Mode: questions in natural language | 9 (10 for charts) | A provider adapter; an evaluation set; usage limits and cost tracking; the data-sharing decision |
| 12 | More statistics; automated analytics; data cleaning | 9, 11 | Assumptions and caveats shown with every result |
| 13 | Code Studio: SQL, then Python | 9 | An isolated sandbox, reviewed before any user code runs |
| 14 | Scheduled reports and alerts | 9, production foundations | Background jobs; retries; unsubscribe |
| 15 | Public API and SDK | 9, production foundations | API keys with scopes; rate limits; versioning; audit log |
| 16 | Embedded dashboards | 10, 15 | Short-lived, narrowly scoped access; allowed origins; a reviewed exception to the framing ban |
| 17 | MCP server | 15 | The same scopes as the public API; the user approves each client |
| 18 | Machine learning | 9, 12 | Honest evaluation; limits on compute |

## Production foundations (needed before real users, not tied to one feature)

Deferred on purpose so far ([architecture](architecture.md#deferred-on-purpose)): CI,
structured logging and request IDs, rate limiting, background jobs and production
Dockerfiles. Also a hosted database with backups, email delivery and monitoring.
Recommended no later than the first release to people outside the team, and in any case
before Phases 14 to 17.

## Where each long-term capability lands

| Capability | Phase | Already in place |
| --- | --- | --- |
| Analytics engine | 9 | Separate `analysis-engine` package with operation contracts; `analysis_runs` table |
| Visualization and statistics | 10, 12 | Workspace layout; locale-aware formats |
| AI Mode | 11 | Provider interface with no vendor code; `conversations`, `messages`, `usage_events` tables |
| Automated analytics | 12 | - |
| Code Studio | 13 | - |
| Scheduled reports and alerts | 14 | Emails in the user's language (sign-in emails only today) |
| Public API and SDK | 15 | Versioned `/api/v1`, stable error codes, types generated from OpenAPI, `audit_logs` table |
| Embedded dashboards | 16 | - (pages currently refuse to be framed) |
| MCP server | 17 | - |
| Machine learning | 18 | - |

A table or interface that exists is a starting point, not a working feature.

## Open decisions

- Who is the first target user, and which decisions are they trying to make? This should
  settle the order of Phases 10 to 13.
- May column names, sample values or computed results be sent to an AI provider? (Phase 11;
  today's default is that dataset contents are not sent.)
- Team workspaces: today it is one user per account. Business integrations (15 to 17) may
  need organisations, which is cheaper to add before API keys exist.
- Data residency requirements (before choosing hosting).
- Pricing, subscriptions and payments are not scheduled.
