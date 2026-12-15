# Product roadmap

Phases 1 to 12 are done. **Phases 13 onward are a proposal**, ordered by what depends on what.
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
| 8 | Data profiling: missing values, duplicate rows, column statistics, quality findings (verified on the local stack) |
| 9 | Data cleaning: previewed, confirmed steps saved as a new version; the original is never changed; cleaning history (verified on the local stack) |
| 10 | Analytics engine: statistics, grouping, ranking, comparisons, trends, outliers, distribution and correlation, through the API with history (verified on the local stack; no screen yet) |
| 11 | Charts: eleven types, a builder with filters and preview, saved charts, PNG and SVG export (verified on the local stack, in one browser) |
| 12 | History and project management: rename and delete with confirmation, search, filters, sorting and paging of projects, datasets, runs and charts; reopening stored results; original and cleaned versions linked; a recent-activity feed (verified on the local stack) |

## Proposed

| Phase | Scope | Needs | Before it is finished |
| --- | --- | --- | --- |
| 13 | AI Mode: questions in natural language | 10, 11, 12 | A provider adapter; an evaluation set; usage limits and cost tracking; the data-sharing decision |
| 14 | More statistics; automated analytics | 10, 13 | Assumptions and caveats shown with every result |
| 15 | Code Studio: SQL, then Python | 10, 12 | An isolated sandbox, reviewed before any user code runs |
| 16 | Scheduled reports and alerts | 10, production foundations | Background jobs; retries; unsubscribe |
| 17 | Public API and SDK | 10, production foundations | API keys with scopes; rate limits; versioning; audit log |
| 18 | Embedded dashboards | 11, 17 | Short-lived, narrowly scoped access; allowed origins; a reviewed exception to the framing ban |
| 19 | MCP server | 17 | The same scopes as the public API; the user approves each client |
| 20 | Machine learning | 10, 14 | Honest evaluation; limits on compute |

## Recommended, waiting for approval

Not part of any phase until the owner says so. (The three small items recommended for before
Phase 10 were approved and built on 2026-12-15.) Reasons and ratings are in
[DECISIONS.md](DECISIONS.md).

| Idea | When |
| --- | --- |
| Suggested charts: a few ready charts per dataset, chosen by fixed rules | Next |
| Readable analysis results: tables and charts for a stored run instead of formatted data | Next, with suggested charts |
| Open a saved chart or analysis on another version (a cleaned copy), matching columns by name | After suggested charts |
| Typed columnar cache, so large files are parsed once | Before dashboards |
| Dashboards: saved charts together, with shared filters (planned for 11, not in its scope) | After the cache |
| A screen for analysis tables (planned for 11, not in its scope) | With dashboards |
| Saved cleaning recipes and saved analyses | After dashboards |
| Background jobs for heavy work | With scheduled reports, or before allowing larger files |

## Production foundations (needed before real users, not tied to one feature)

Deferred on purpose so far ([architecture](architecture.md#deferred-on-purpose)): CI,
structured logging and request IDs, rate limiting, background jobs and production
Dockerfiles. Also a hosted database with backups, email delivery and monitoring.
Recommended no later than the first release to people outside the team, and in any case
before Phases 16 to 19.

## Where each long-term capability lands

| Capability | Phase | Already in place |
| --- | --- | --- |
| Analytics engine | 10 (done) | `analysis-engine` operations; API endpoint; history in `analysis_runs` |
| Visualization and statistics | 11 (charts done), 14 | Chart builder and saved charts; analytics engine |
| Project and history management | 12 (done) | Searchable lists, stored results, activity feed; `conversations` belong to projects |
| AI Mode | 13 | Provider interface with no vendor code; `conversations`, `messages`, `usage_events` tables |
| Automated analytics | 14 | - |
| Code Studio | 15 | - |
| Scheduled reports and alerts | 16 | Emails in the user's language (sign-in emails only today) |
| Public API and SDK | 17 | Versioned `/api/v1`, stable error codes, types generated from OpenAPI, `audit_logs` table |
| Embedded dashboards | 18 | - (pages currently refuse to be framed) |
| MCP server | 19 | - |
| Machine learning | 20 | - |

A table or interface that exists is a starting point, not a working feature.

## Open decisions

- Who is the first target user, and which decisions are they trying to make? This should
  settle the order of Phases 13 to 15.
- May column names, sample values or computed results be sent to an AI provider? (Phase 13;
  today's default is that dataset contents are not sent.)
- Team workspaces: today it is one user per account. Business integrations (17 to 19) may
  need organisations, which is cheaper to add before API keys exist.
- Data residency requirements (before choosing hosting).
- Pricing, subscriptions and payments are not scheduled.
