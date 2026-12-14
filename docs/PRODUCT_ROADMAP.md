# Product roadmap

Phases 1 to 5 are done. **Phases 6 onward are a proposal**, ordered by what depends on what.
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

## Proposed

| Phase | Scope | Needs | Before it is finished |
| --- | --- | --- | --- |
| 6 | CSV upload to object storage, validation, data preview | - | Per-user storage rules; size and format limits; uploads go straight to storage |
| 7 | Analytics engine and worker: first operations, descriptive statistics, run history | 6 | A worker database role; choose DuckDB, Pandas or Polars per operation; known-answer tests |
| 8 | Charts and dashboards | 7 | Accessible charts; numbers formatted by language |
| 9 | AI Mode: questions in natural language | 7 (8 for charts) | A provider adapter; an evaluation set; usage limits and cost tracking; the data-sharing decision |
| 10 | More statistics; automated analytics | 7, 9 | Assumptions and caveats shown with every result |
| 11 | Code Studio: SQL, then Python | 7 | An isolated sandbox, reviewed before any user code runs |
| 12 | Scheduled reports and alerts | 7, production foundations | Background jobs; retries; unsubscribe |
| 13 | Public API and SDK | 7, production foundations | API keys with scopes; rate limits; versioning; audit log |
| 14 | Embedded dashboards | 8, 13 | Short-lived, narrowly scoped access; allowed origins; a reviewed exception to the framing ban |
| 15 | MCP server | 13 | The same scopes as the public API; the user approves each client |
| 16 | Machine learning | 7, 10 | Honest evaluation; limits on compute |

## Production foundations (needed before real users, not tied to one feature)

Deferred on purpose so far ([architecture](architecture.md#deferred-on-purpose)): CI,
structured logging and request IDs, rate limiting, background jobs and production
Dockerfiles. Also a hosted database with backups, email delivery and monitoring.
Recommended no later than the first release to people outside the team, and in any case
before Phases 12 to 15.

## Where each long-term capability lands

| Capability | Phase | Already in place |
| --- | --- | --- |
| Analytics engine | 7 | Separate `analysis-engine` package with operation contracts; `analysis_runs` table |
| Visualization and statistics | 8, 10 | Workspace layout; locale-aware formats |
| AI Mode | 9 | Provider interface with no vendor code; `conversations`, `messages`, `usage_events` tables |
| Automated analytics | 10 | - |
| Code Studio | 11 | - |
| Scheduled reports and alerts | 12 | Emails in the user's language (sign-in emails only today) |
| Public API and SDK | 13 | Versioned `/api/v1`, stable error codes, types generated from OpenAPI, `audit_logs` table |
| Embedded dashboards | 14 | - (pages currently refuse to be framed) |
| MCP server | 15 | - |
| Machine learning | 16 | - |

A table or interface that exists is a starting point, not a working feature.

## Open decisions

- Who is the first target user, and which decisions are they trying to make? This should
  settle the order of Phases 8 to 11.
- May column names, sample values or computed results be sent to an AI provider? (Phase 9;
  today's default is that dataset contents are not sent.)
- Team workspaces: today it is one user per account. Business integrations (13 to 15) may
  need organisations, which is cheaper to add before API keys exist.
- Data residency requirements (before choosing hosting).
- Pricing, subscriptions and payments are not scheduled.
