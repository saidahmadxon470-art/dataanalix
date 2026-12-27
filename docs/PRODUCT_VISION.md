# Product vision

What DATAANALIX is meant to become. **None of this is a commitment to build now**: what is
built is in [PRD.md](PRD.md), the order in [PRODUCT_ROADMAP.md](PRODUCT_ROADMAP.md).

DATAANALIX is an AI-powered data analytics platform. Tagline: *Turn Data Into Decisions.*

## Principles

The principles in [PRD.md](PRD.md#principles) apply to every capability below:

1. Numbers come from deterministic code. AI helps choose analyses and explain results.
2. Every result is reproducible and states its caveats.
3. The AI vendor is replaceable.
4. Secrets stay on the server.

## Long-term capabilities

| Capability | What it gives the user |
| --- | --- |
| AI Mode | Ask questions about data in natural language; get computed, explained answers |
| Code Studio | Python and SQL editors over the user's own datasets |
| Analytics engine | Operations built on Pandas, NumPy, DuckDB, Polars and other libraries where justified |
| Guided analysis | Suggests what is worth asking of a dataset, for people who do not know where to start. Begun on 2026-12-27: [the desk](dashboard.md) tells what matters in a sales file before anything is asked |
| Statistics and visualization | Descriptive and inferential methods with their assumptions; charts |
| Machine learning | Later: forecasting, classification, clustering, with honest evaluation |
| Public API and SDK | Use DATAANALIX from other websites and business systems |
| Embedded dashboards | Show DATAANALIX dashboards inside a customer's own product |
| MCP server | Let compatible AI assistants work with a user's data, with their permission |
| Automation | Repeat saved preparation steps on new files; scheduled analyses and reports; alerts when something changes |

## What every capability must keep

These follow from decisions already made. A future design that breaks one of them needs an
explicit decision first.

- **One set of rules for access.** The web app, Code Studio, public API, embedded views, MCP
  server and scheduled jobs all act as a specific user (or an access grant made by one) and
  are limited by row level security. None of them uses the secret key that bypasses it.
- **One way to compute.** Each of them calls the same `analysis-engine` operations, so a
  number is the same wherever it appears.
- **Data is never changed silently.** A change is previewed and confirmed, and the original is
  kept. AI may suggest changes; it does not apply them on its own.
- **Code is never trusted.** Code written by a user or a model runs only in an isolated
  sandbox with no network, no secrets, and limits on time and memory. DuckDB or a Python
  process on the API server is not a sandbox.
- **Data stays put by default.** Dataset contents are not sent to an AI provider
  ([PRD.md](PRD.md#phase-2-working-defaults)). Changing that needs the owner's decision and
  must be visible to users.
- **Libraries earn their place.** A library is added with the first feature that needs it.
- **Languages.** New interface text is translated from the start ([i18n.md](i18n.md)). Codes
  and data in APIs stay language-neutral.
