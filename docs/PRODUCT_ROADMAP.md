# Product roadmap

Phases 1 to 19 are done (19 only as a lab: two open models took the baseline on 2026-12-25, OpenAI's is blocked, and there is no GPU run or training yet). **The *Proposed* table below (its own numbering) is a proposal**, ordered by what depends on what.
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
| 13 | AI integration foundation: provider adapter (OpenAI first, others pluggable), secure server-side key, limits, retries, usage records in `usage_events`, a connection check in Settings. No chat, planner or analyst. Tested against fake servers only; **no real provider call has been made** |
| 14 | AI Data Analyst (the owner's numbering, see below): conversations about one dataset, original or cleaned; the AI plans, the analytics engine calculates, an explanation is written and checked for invented numbers; answers and history saved per user; English and Uzbek. Tested with scripted model answers; **no real model has been used** |
| 15 | AI Analysis Planner (the owner's numbering, see below): a typed, versioned analysis plan (objective, dataset and version, columns, up to five ordered steps with their engine operation, expected output, assumptions, limits and the checks run on the data), validated against the dataset before anything is calculated; shown for confirmation when asked, when long or when partly impossible; the same code path runs it once confirmed. Tested with scripted model answers; **no real model has been used** |
| 16 | Verified Results workflow (the owner's numbering): an independent verifier recalculates every answer step from the file and records `verified`, `partially_verified`, `unverified` or `failed`; see [verification.md](verification.md). Tested with scripted model answers only |
| 17 | Analytics Knowledge Base (the owner's numbering): versioned, reviewed guidance in five categories (statistics, Python, SQL, visualization, business) in English and Uzbek, with sources, a review workflow, audit trail, keyword retrieval, a management screen for administrators and quoted, cited use by the analyst and planner; see [knowledge-base.md](knowledge-base.md). 42 starter entries; **not reviewed by a domain expert or native Uzbek editor; no real model has used it** |
| 18 | AI Evaluation System (the owner's numbering): 186 versioned synthetic cases in English and Uzbek with independently calculated expected values, a runner over the real planner, engine, verifier, retrieval and safety code, metrics with intervals and regression floors, comparison of runs, stored history and a screen for administrators; see [evaluation.md](evaluation.md). **Scripted model only: no real model has been evaluated** |
| 19 | GPU and ML Lab (the owner's numbering): experiments kept apart from the product with pinned models, hash checks, resumable runs and a resource monitor; two open models measured on CPU (Qwen2.5 0.5B 2/90 cases, 1.5B 0/30); Colab and Kaggle notebook written; fine-tuning judged not justified yet; see [ml-lab.md](ml-lab.md). **Not done: the real-provider baseline (attempted; the OpenAI account has no credit), any GPU run, any training** |

## Proposed

| Phase | Scope | Needs | Before it is finished |
| --- | --- | --- | --- |
| 13 (done) | AI integration foundation (see above). The user-facing AI Mode listed here earlier continues in the phases named below | - | - |
| 14 | More statistics; automated analytics | 10, 13 | Assumptions and caveats shown with every result |
| 15 | Code Studio: SQL, then Python | 10, 12 | An isolated sandbox, reviewed before any user code runs |
| 16 | Scheduled reports and alerts | 10, production foundations | Background jobs; retries; unsubscribe |
| 17 | Public API and SDK | 10, production foundations | API keys with scopes; rate limits; versioning; audit log |
| 18 | Embedded dashboards | 11, 17 | Short-lived, narrowly scoped access; allowed origins; a reviewed exception to the framing ban |
| 19 | MCP server | 17 | The same scopes as the public API; the user approves each client |
| 20 | Machine learning | 10, 14 | Honest evaluation; limits on compute |

## Phases named in the Phase 13 brief

The Phase 13 brief refers to later phases by number. They are recorded here **as the owner named
them, without removing or renumbering anything above**:

| Phase named | Meaning | Note |
| --- | --- | --- |
| 14 (done) | AI Data Analyst conversations | Built in Phase 14. The "AI Mode" idea above is covered by it |
| 15 (done) | AI Analysis Planner | Built in Phase 15 on `analyst/plan.py` and `analyst/planner.py`. Not built: a planner that chains steps on each other's results, and plans over several datasets |
| 16 (done) | Verified Results workflow | Built in Phase 16: see [verification.md](verification.md). Not built: second calculations for crosstab, ratio, outliers, series, points, boxplot and rows; a separate engine for cell parsing; an exportable audit trail |
| 17 (done) | Analytics Knowledge Base | Built in Phase 17 (keyword retrieval, no vector database). Not built: embeddings, an import screen, a screen for workspace-private entries, retrieval evaluation |
| 18 (done) | AI Evaluation System (the Phase 17 brief called it AI Evaluation Library) | Built in Phase 18: see [evaluation.md](evaluation.md). Not built: a real-model run, a grader for explanation usefulness, cases for multi-step plans, Excel and large files |
| 19 (done as a lab) | GPU and ML Lab | Built in Phase 19: see [ml-lab.md](ml-lab.md). Not done: real-provider baseline (attempted 2026-12-18, blocked by an empty account balance), GPU notebook run, fine-tuning (not justified yet) |
| 20 (done) | Reports | Built in Phase 20: see [reports.md](reports.md). Not built: scheduled and e-mailed reports, team sharing, logo and templates, a screen to pick runs, background generation. The real-provider baseline of Phase 19 is still separate and blocked |
| 29 | Continuous Learning and Expert Workflow Learning | Named in the Phase 17 brief. Not started; see the rules for future knowledge updates in [knowledge-base.md](knowledge-base.md#future-phases) |
| 21 (done) | Cost tracking (the Phase 21 brief called it Usage & Limits) | Built in Phase 21: see [usage.md](usage.md). Usage reserve/settle accounting, configurable server-side limits, estimated cost, plan definitions (paid plans inactive), a Usage screen, minimal admin API. Not built: payments, a limits admin screen, metering of charts and cleaning, confirmed provider billing. Still open from earlier phases: the Phase 19 real-provider baseline, real-provider validation of the Phase 20 AI summary, the Phase 20 large-file and 1 MiB boundary tests |
| 22 (done) | User Settings | Built in Phase 22: see [settings.md](settings.md). Profile with picture, language and theme saved on the account, notification preferences (nothing is sent yet), security (sign out of other devices, activity record), account deletion that removes data and files. Not built: notification delivery, a session list (Supabase Auth does not offer one), a deletion grace period, data export. Still open from earlier phases: the Phase 19 real-provider baseline, real-provider validation of the Phase 20 AI summary, the Phase 20 large-file and 1 MiB boundary tests |
| 23 (done) | Security | Built in Phase 23: see [security.md](security.md). Audit of Phases 1 to 22, per-user request limit, API and page security headers, a Content-Security-Policy with a nonce, a same-site rule for every state-changing web route, and security tests. No critical issue found. Not done in Phase 23 (the dependency audit was done in Phase 24): penetration test, a shared rate-limit store for several instances, token revocation. Still open from earlier phases: the Phase 19 real-provider baseline, real-provider validation of the Phase 20 AI summary, the Phase 20 large-file and 1 MiB boundary tests |
| 24 (done) | Comprehensive testing | Built in Phase 24: see [testing.md](testing.md). Coverage measured (API 94 %, engine 96 %, web unit 82 % of the files they import), 18 unusual files through the whole chain, simultaneous requests, exact upload limit, a 13 MB file, every main page in both languages and themes, expired and altered sessions, and the API-down state. Two defects fixed: a report between the app's and the database's size limit failed with a wrong message; the dashboard showed a disabled "Coming soon" button and "Not tracked yet". Done from earlier phases: Phase 20 large-file and 1 MiB boundary tests, Phase 23 Python dependency audit (no known vulnerabilities), Phase 21 price check (gpt-4.1 matches the public page; flag left unverified). Still open: the Phase 19 real-provider baseline, real-provider validation of the Phase 20 AI summary (both need a funded account and approval), a browser-driven e2e for client components and mobile, penetration test, shared rate-limit store, token revocation |
| 25 (done) | Performance optimization | Built in Phase 25: see [performance.md](performance.md). Profiled first; type detection, cleaning, verifier parsing and the database session were the measured bottlenecks. On the same machine: index of a 13 MB / 300,000-row file 4.4 → 2.3 s, a report 37 → 14 s, a 50 MiB file indexed 14.7 → 7.2 s and cleaned 30.6 → 22.6 s, a request's database session 7.2 → 2.1 ms; results are byte-identical (checked). Heavy-job limits are now settings. Benchmarks and performance tests added. Not done: any real-provider call, several API processes or a shared rate-limit store, production hardware, a 50 MiB XLSX, browser Lighthouse, a prepared-statement cache (LATER, behind a flag), per-route message loading (LATER). The Dashboard Builder and the Intelligence Optimization System stay separate roadmap extensions and were not started. Still open from earlier phases: the Phase 19 real-provider baseline and the real-provider validation of the Phase 20 AI summary |
| 26 (prepared, not deployed) | Deployment | Prepared in Phase 26: see [deployment.md](deployment.md). Recommended: one small Linux server running three containers (Caddy for HTTPS, the web app, the API as one process) plus a hosted Supabase project (Free for staging, Pro for production). Production Dockerfiles, a production Compose file, an environment template, startup checks that refuse an incomplete production configuration, JSON logs, a smoke-test script, a GitHub CI workflow, a backup script, a tested restore drill and rollback steps. A shared rate-limit store was evaluated and not built (the preview cache and heavy-job slots are per process too; one process measured sufficient). **Nothing was deployed, no account was created, nothing was bought.** Pending: choosing a host and domain, creating the Supabase project, the first staging deploy, running CI on GitHub, sign-in and a 50 MB upload against hosted services, a Storage backup. Vercel was found unsuitable for the web app (4.5 MB request body limit against 50 MB uploads). Still open from earlier phases: the Phase 19 real-provider baseline and the Phase 20 AI summary validation |
| 27 (local only; staging blocked) | Production testing | See [production-testing.md](production-testing.md). The production images were tested on one laptop against the local Supabase: end-to-end, a 52 MB upload, restarts and a frozen database, a security probe, database and Storage restore drills. Two defects fixed. **Decision: not ready for beta** until staging is deployed and tested. Still open: the Phase 19 real-provider baseline and the Phase 20 AI summary validation |
| 28 (prepared, not launched) | Beta launch | See [beta.md](beta.md). Built: invitation-only registration with a maximum, first-use guide, Help, feedback, metrics from existing data, runbook and success criteria. Since 2026-12-24 people sign in with Google or a Telegram code only, see [auth.md](auth.md). **Decision: not ready to invite**: no deployment, Google and Telegram keys, backups or monitoring. Nobody was invited |

**Numbering conflict, to be settled by the owner.** The table above (Phases 14 to 20) differs
from the numbers in the brief. In Phase 12 this file was renumbered (AI Mode moved from 12 to
13 and later phases by one) because that phase was chosen first. I do not have the original
Phase 0 to 30 master roadmap, so I cannot restore it. Nothing was deleted; please supply or
confirm the master list and the two will be reconciled in one edit. The Phase 17 brief repeats the names 18 (AI Evaluation), 19 (GPU and ML Lab) and 29 (Continuous Learning), which differ from the *Proposed* table's 18 (Embedded dashboards) and 19 (MCP server); both are kept as written.

## Recommended, waiting for approval

Not part of any phase until the owner says so. (The three small items recommended for before
Phase 10 were approved and built on 2026-12-15.) Reasons and ratings are in
[DECISIONS.md](DECISIONS.md).

| Idea | When |
| --- | --- |
| Wrong totals and wrong conclusions in the sales report, and local shop files read as they are | Approved and built on 2026-12-25 ([reading-files.md](reading-files.md)) |
| Names in a question looked for in the table, and asked about when they are not there; since 2026-12-26 also when the table has them in another language | Approved and built on 2026-12-25 ([analyst](analyst.md#names-in-a-question)) |
| An exam of a shop owner's questions, in both Uzbek alphabets and Russian | Approved and built on 2026-12-26 ([the exam](ml-lab.md#the-exam-of-a-shop-owners-questions)); all three models have taken it ([results](ml-lab.md#how-far-it-is)) |
| What was counted, in one line above each result of an AI answer | Approved and built on 2026-12-27 ([analyst](analyst.md#what-was-counted)) |
| The numbers of an AI answer in plain words, instead of our engine's "totals" and "column 5" | Built on 2026-12-27, on the page of an answer and in the calculation log |
| A word of the question that the table has and the plan forgot: the person is asked | After that |
| Two or three real files of shop owners, with permission and without customers' names | Now, by the owner |
| The sales report right after an upload, and profit | Built on 2026-12-27 as [the desk](dashboard.md), which has the profit; a report is one press from it |
| A new site: one desk in plain words, glass, Russian, reports for chosen days | Asked for by the owner and built on 2026-12-27 ([decisions](DECISIONS.md#2026-12-27-a-new-site-one-desk-glass-russian-and-ai-switched-on)); no shop owner has seen it yet |
| One product in three alphabets (column names in the new letters are done) | Now; the law takes effect on 2027-04-22 |
| An open model connected and measured with the 90 cases, then trained on our own checked examples | Next; training after the measurement ([lab](ml-lab.md#an-open-model-of-our-own-proposed-2026-12-24)) |
| A file sent to the Telegram bot, the desk and the report back in the chat | After the first owners have used the site |
| A new file added to an old one, so that the months become one history | After that |
| Suggested charts: a few ready charts per dataset, chosen by fixed rules | Built on 2026-12-27: [the desk](dashboard.md) |
| Readable analysis results: tables and charts for a stored run instead of formatted data | Built on 2026-12-27, in the calculation log |
| Open a saved chart or analysis on another version (a cleaned copy), matching columns by name | Later |
| Typed columnar cache, so large files are parsed once | When big shops come: the desk of 200,000 rows takes half a minute |
| Dashboards: saved charts together, with shared filters (planned for 11, not in its scope) | The desk has shared filters. A board that people build themselves: to be rejected ([why](DECISIONS.md#2026-12-27-a-new-site-one-desk-glass-russian-and-ai-switched-on)) |
| A screen for analysis tables (planned for 11, not in its scope) | Partly: the desk and the log show them. No form to ask for one by hand |
| Saved cleaning recipes and saved analyses | Later |
| Background jobs for heavy work | With scheduled reports, or before allowing larger files |
| Real-provider baseline: open models took it on 2026-12-25 ([results](ml-lab.md#the-exam-at-a-free-host)); then a host that may see real files | Next, before real users |
| Embeddings for the knowledge base (the retrieval test set exists since Phase 18) | When more synonym misses than the one known appear |
| One small real-model evaluation run, kept as the baseline | **Done 2026-12-25** with two open models |
| Run the scripted evaluation in CI | With CI (production foundations) |
| Knowledge import screen and private (per workspace) knowledge screen | When the first team asks for its own guidance |
| Reviewer groups instead of one administrators list | Before more than a few people review |

## Production foundations (needed before real users, not tied to one feature)

Deferred on purpose so far ([architecture](architecture.md#deferred-on-purpose)): CI,
structured logging and request IDs, rate limiting, background jobs and production
Dockerfiles. Also a hosted database with backups and monitoring.
Recommended no later than the first release to people outside the team, and in any case
before Phases 16 to 19.

## Where each long-term capability lands

| Capability | Phase | Already in place |
| --- | --- | --- |
| Analytics engine | 10 (done) | `analysis-engine` operations; API endpoint; history in `analysis_runs` |
| Visualization and statistics | 11 (charts done), 14 | Chart builder and saved charts; analytics engine |
| Project and history management | 12 (done) | Searchable lists, stored results, activity feed; `conversations` belong to projects |
| AI integration | 13 (done) | OpenAI adapter, service with limits, `usage_events` records; no user-facing AI yet |
| AI Mode / AI Data Analyst | 14 (done) | Analyst service over the engine; `conversations`, `messages`, `usage_events` |
| Automated analytics | 14 | - |
| Code Studio | 15 | - |
| Scheduled reports and alerts | 16 | The user's language is saved; nothing is sent today. Telegram accounts have no email |
| Public API and SDK | 17 | Versioned `/api/v1`, stable error codes, types generated from OpenAPI, `audit_logs` table |
| Embedded dashboards | 18 | - (pages currently refuse to be framed) |
| MCP server | 19 | - |
| Machine learning | 20 | - |

A table or interface that exists is a starting point, not a working feature.

## Open decisions

- Who is the first target user, and which decisions are they trying to make? This should
  settle the order of Phases 13 to 15.
  Proposed on 2026-12-24: an owner who keeps sales in Excel or 1C and has nobody to analyse them.
- May column names, sample values or computed results be sent to an AI provider? (Before the
  first AI feature that reads data. Phase 13 sends none: only a fixed connection check.) Decided on
  2026-12-27 for the owner's own site: names of columns and calculated results go to Google's free
  service, sample values and rows do not ([ai.md](ai.md#googles-free-service)). For other people's files
  it stays open, and needs a host with a no-training agreement.
- Team workspaces: today it is one user per account. Business integrations (17 to 19) may
  need organisations, which is cheaper to add before API keys exist.
- Data residency requirements (before choosing hosting).
- Pricing, subscriptions and payments are not scheduled.
