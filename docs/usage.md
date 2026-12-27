# Usage and limits (Phase 21)

What the product measures, what it limits, how a limit is enforced and what it costs. Everything
here is enforced by the API and the database; the web app only shows it.

## What is measured

One row in `usage_events` per operation. Rows never hold prompts, answers or file content.

| Metric | Counted when | Unit | Windows |
| --- | --- | --- | --- |
| `ai_requests` | an AI call is made (`event_type = ai_completion`) | calls | day, month |
| `ai_tokens` | same row, `quantity` = tokens | tokens | day, month |
| `analyses` | an analysis run, an analyst question, an analyst plan run (`analysis_run`) | runs | day, month |
| `reports` | a report is generated (`report`) | reports | day, month |
| `uploads` | a file upload is stored (`dataset_upload`) | files | day, month |
| `upload_bytes` | same row, `quantity` = file size | bytes | day, month |
| `file_bytes` | checked per file, not summed | bytes | each |
| `projects` | counted live from the table | items | total |
| `datasets` | counted live from the table | items | total |

Not metered (known limitation): charts, cleaning previews and cleaning saves, profiling and
previews. A dataset made by cleaning still counts toward the `datasets` total.

## How an operation is recorded

`reserved -> settled | released`, in one row (`usage_events.state`).

1. **Reserve** before any work: under a per-user advisory lock the API checks every window, then
   inserts the row. If a limit would be passed, nothing is inserted and the call is refused
   with HTTP 429 and a code `limit_<metric>`.
2. **Settle** when the work is done, with the real numbers (tokens from the provider, file size).
3. **Release** if the work never started. A released row counts for nothing.

Because the check and the insert happen under one lock, parallel requests cannot all pass the
last free unit (tested: 16 parallel reservations against a limit of 5 give exactly 5).

AI calls reserve an estimate of tokens (`ceil(characters / 3)` of the input, plus the output
ceiling) so a call that could pass the token limit is refused up front. After the call the
quantity becomes what the provider reported.

### What counts when things go wrong

| Situation | Counted? | Tokens | Cost |
| --- | --- | --- | --- |
| Refused by a limit, validation, size, busy slot, per-minute limiter, no provider configured | no (nothing reserved or released) | - | - |
| Provider could not process it: `ai_unavailable`, `ai_misconfigured`, `ai_bad_request`, `ai_rate_limited` | no (released) | - | - |
| Provider may have worked: `ai_timeout`, `ai_bad_response`, `ai_failed`, adapter errors, client cancelled | yes, as one request | 0 (never invented) | unknown |
| Success, provider reported usage | yes | provider's numbers | estimated |
| Success, provider reported **no** usage | yes | the reserved estimate stays in the quota (`tokens_estimated = true`); input/output are `null` | unknown |
| Analysis not executed (still "preparing", or analyst answer neither answered nor no_result) | no (released) | - | - |
| Report that raised an error | no (released) | - | - |
| Upload that failed any check or storage step | no (released) | - | - |

A cancelled request is recorded even though the client left: the finish step is shielded from
cancellation.

## Windows and time zones

Days and months are **UTC**, cut from the time the operation was reserved (`created_at`). The
API tells the web app the exact reset instant. The web app tells it by the clock of the product's home,
like every other time ("Starts again on Dec 28, 2026, 5:00 AM"; midnight UTC is 05:00 in Tashkent). A server in another time zone gives
the same windows (tested with Asia/Tashkent and Pacific/Kiritimati).

## Configuration

Limits are rows, not code:

- `plans` and `plan_limits`: the numbers per plan; a missing limit inherits from `base_plan`.
- `user_limit_overrides`: a limit for one user; wins over the plan.
- `NULL` limit means unlimited, `0` means switched off.
- `usage_metrics` lists the metrics and their kind (`window`, `total`, `each`).
- `AI_GLOBAL_DAILY_REQUESTS` (default 2000) is an operator-wide ceiling for AI calls per UTC day,
  to bound spend whatever the per-user limits are. Over it, users see `limit_ai_global`, which
  reveals no numbers. It serialises AI reservations (one global lock), which is fine at this size.

### Plans

`free_beta` is the only active plan and every user is on it. `pro` and `enterprise` exist as
definitions (`active = false`, inheriting from `free_beta` until they get their own rows) so a
later phase can switch them on without a migration. A trigger refuses to assign an inactive plan.
There are no payments, subscriptions or checkout.

### Free beta numbers

| Metric | Day | Month |
| --- | --- | --- |
| AI requests | 30 | 400 |
| AI tokens | 200,000 | 2,000,000 |
| Analyses | 300 | 5,000 |
| Reports | 10 | 100 |
| Uploads | 20 | 200 |
| Uploaded bytes | 200 MiB | 1 GiB |
| One file | 25 MiB (platform maximum stays 50 MB) | |
| Projects | 20 in total | |
| Datasets | 100 in total | |

The box for a new file tells the largest file that this person may send: the smaller of the two.

Worst case AI spend per user per month: 2,000,000 tokens. At the seeded gpt-4.1 list price
(2.00 / 8.00 USD per million input / output tokens) all-output would be 2 x 8 = **16 USD**, all-input
2 x 2 = 4 USD; a realistic 3:1 input-to-output mix is about 0.75 x 2 + 0.25 x 8 = 3.5 USD per
million, so about **7 USD**. The monthly request limit (400) keeps typical use well below that.
These numbers were chosen for a beta, not measured from real users; expect to change them.

## Cost

`model_prices` holds the price per million input and output tokens per provider and model, with
`effective_from`, `verified` and `source`. `cost_micros = (in x price_in + out x price_out + 500,000) / 1,000,000`
(millionths of a US dollar, rounded).

- A model is matched exactly, or after removing a dated suffix (`gpt-4.1-2025-04-14` is
  `gpt-4.1`). Never by prefix: `gpt-4.1-mini` has no price and its cost is **unknown**.
- `cost_basis`: `estimated` (tokens reported by the provider x our price), `unknown` (no usage
  reported, or no price, or a failed call), `confirmed` (reserved for a future import of the
  provider's own billing, matched by `provider_request_id`; not built).
- Open models have no price here yet. Until a migration adds a row with the provider `open_model` and the
  model's name as the host returns it, their cost is **unknown**, and the operator's ceilings on
  requests are what holds the bill.
- The seeded price is **not verified** (`verified = false`). It was compared on 2026-12-21 (Phase 24)
  with OpenAI's public pricing page: gpt-4.1 at 2.00 USD per million input tokens and 8.00 USD per
  million output tokens matches the seed (the page also lists gpt-4.1-mini at 0.40 / 1.60, which has
  no row here on purpose). The page carries no date and it was one source, so the flag stays false;
  set it with a migration after comparing against a real invoice.
- The UI says "estimated" and shows how many requests could not be priced. Unknown costs are not
  added to the total and not guessed.
- A provider request id is unique per user: the same provider request cannot be recorded twice.

## Administration

Reuses the existing `knowledge_admins` list through `is_usage_admin()`; a general admin list
belongs to a later admin phase. API only, no screen.

| Call | Does |
| --- | --- |
| `GET /api/v1/admin/usage/users/{user_id}` | the same overview a user sees |
| `GET /api/v1/admin/usage/plans` | plans and their limits |
| `GET /api/v1/admin/usage/changes?limit=` | the audit trail |
| `PUT /api/v1/admin/usage/plans/{plan_id}/limits` | set a plan limit |
| `PUT /api/v1/admin/usage/users/{user_id}/limits` | set a user override |
| `DELETE /api/v1/admin/usage/users/{user_id}/limits/{metric}/{period}?reason=` | clear an override |

Every change needs a reason (3 characters or more) and writes an append-only row to
`limit_changes` (who, what, before, after). Non-admins get 403 from the API; the database
functions check again, and are executable only by the API's writer role.

## Security

- RLS on every table. Users read their own usage, plan and overrides and the public plan
  definitions; nobody can write them from the Data API. The writer role no longer has plain
  `insert` on `usage_events`: it goes through `usage_reserve / usage_settle / usage_release`.
- `usage_overview(user)` for someone else's id fails with 42501.
- `limit_changes` and `model_prices` are not readable by users.
- Projects and datasets limits are BEFORE INSERT triggers, so they hold for the Data API too.

## Retention

`public.usage_prune(interval default 400 days)` deletes settled and released rows older than the
interval (at least 35 days, so the monthly window is never touched) and keeps open reservations.
It is not scheduled: the operator runs it. Indexes: `(user_id, event_type, created_at desc)`,
`(event_type, created_at)` and the unique `(user_id, provider_request_id)`.

## Tests

`services/api/tests/test_usage_units.py` (no database) and
`services/api/tests/integration/test_usage_api.py` (real local database, fake providers, no
network and no cost). Web: `apps/web/tests/usage-view.test.tsx`, `apps/web/e2e/usage.e2e.ts`.

## Known limitations

- Prices are seeded and unverified; no import of confirmed provider billing.
- Charts, cleaning and previews are not metered.
- Admin is API-only.
- The global ceiling serialises AI reservations.
- `usage_prune` has to be run by hand or by a scheduler that does not exist yet.
- The token estimate (characters / 3) is conservative, so near a limit a call can be refused that
  would have fitted.
- Sizes in the UI stop at MB (1 GiB shows as `1,024 MB`).
- Not done in this phase and still open: the Phase 19 real-provider baseline, real-provider
  validation of the Phase 20 AI summary, and the Phase 20 large-file and 1 MiB boundary tests.
