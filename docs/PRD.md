# Product requirements (draft)

Status: draft for review. It records only what has been decided; open questions are listed
rather than guessed.

## Product

DATAANALIX is an AI-powered data analytics platform. Where it is going:
[PRODUCT_VISION.md](PRODUCT_VISION.md) and [PRODUCT_ROADMAP.md](PRODUCT_ROADMAP.md).

## Principles

1. Numbers come from deterministic code. AI helps choose analyses and explain results.
2. Every result is reproducible and states its caveats.
3. The AI vendor is replaceable.
4. Secrets stay on the server.

## Phase 1 (this repository)

In scope: monorepo, web and API skeletons, health checks, tests, Docker, documentation.
Out of scope: authentication, real AI calls, file uploads, analytics features, production
deployment, model training, paid GPUs.

## Phase 2 scope (done)

Database schema, row level security, token verification and CRUD API for workspaces,
projects and dataset metadata, plus analysis history. Sign-in screens moved to Phase 3 and
CSV upload to a later one; analytics and AI features come after it.

## Phase 3 scope (done)

Registration, email verification, login, logout, password reset, protected pages, profile
(name, language) and workspace creation, in Uzbek and English. Out of scope: payments,
subscriptions, social login, file uploads and AI features.

Changed on 2026-12-24 at the owner's request: people sign in with Google or a Telegram code only.
Registration, email verification and passwords are gone. See [auth.md](auth.md).

## Phase 4 scope (done)

Main interface: sidebar and responsive navigation, dashboard with real counts and recent
items, projects, datasets, analysis history, settings, and the layout of the analyst
workspace. Out of scope: file upload, analysis, AI, payments, advanced dashboards.

## Phase 5 scope (done)

English (default) and Uzbek across the interface and emails, a visible language selector,
and locale-aware formatting. See [i18n.md](i18n.md). Russian was added on 2026-12-27.

## Phase 2 working defaults

Chosen by the lead engineer at the owner's request. Change them here if they are wrong.

| Question | Default |
| --- | --- |
| Accounts | One user per account; no team workspaces yet |
| Sign-in | Supabase Auth with Google or a Telegram code (first planned with email and password) |
| Files | CSV and Excel (.xlsx), up to 50 MB each, 500 MB per user |
| Interface languages | English (default) and Uzbek since Phase 5 (first planned as Uzbek first), Russian since 2026-12-27; keep UI text out of components |
| Privacy | Each user sees only their own data; dataset contents are not sent to any AI provider |
| Where Phase 2 is developed | Local Supabase first; no hosted project or paid plan without the owner's approval |

## Still open

- Who is the first target user, and which decisions are they trying to make?
- Are there data residency requirements?
