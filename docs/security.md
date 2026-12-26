# Security (Phase 23)

An audit of Phases 1 to 22 and the fixes it justified. Every statement below says whether it was
**tested** (an automated test fails if it stops being true), **checked by hand**, or **not
checked**. Nothing here is a certification.

## Threat model

| Asset | Who may attack | Main risks |
| --- | --- | --- |
| A user's datasets, reports, charts, analyses, conversations | Another signed-in user; a signed-out visitor; a site the user visits | Reading or changing someone else's data; cross-site requests with the user's cookie |
| Uploaded files | Any user | Malformed or hostile CSV/XLSX, ZIP bombs, macros, oversized files, path tricks |
| Analytics engine | A user (through parameters), a file (through its contents), the AI (through its plans) | SQL or code injection, runaway queries, reading another dataset |
| AI provider key and prompts | A user (prompt injection), a dataset (column names and cells), the knowledge base | Key exposure, the model being talked into acting, invented numbers, data sent out |
| Accounts | Attackers with a stolen or old token | Use after sign-out or deletion, a forged or replayed return from Google, a guessed or stolen Telegram code, session theft |
| The service | Scripts and loops | Exhausting the database, disk, provider budget |

Not in scope: attacks on the hosting platform, on Supabase itself, physical access, social
engineering of the operator.

## Architecture that carries the weight

- **The browser holds no secret and talks to the web app, except that it sends files straight to
  Supabase** ([how](#files-sent-straight-to-supabase)). The session is an `HttpOnly`, `SameSite=Lax`
  cookie; the web server calls the API with the user's own token. There is no Supabase client in the
  browser. *Checked by hand* (code search for `NEXT_PUBLIC_`: none; tracked files scanned for key
  patterns: only comments).
- **The API holds no key that bypasses security.** It logs in to the database as a role that can
  do nothing until a request switches to `authenticated` with that user's claims; Storage is used
  with the user's token. Tokens are accepted only if signed with the project's asymmetric keys, for
  the audience and issuer, with role `authenticated`, not anonymous. *Tested* (`test_tokens.py`,
  `test_isolation.py`, `test_security_api.py`).
- **Row level security on every public table**, with `with check` on update policies. *Tested*
  (`test_every_public_table_has_rls_and_every_update_policy_checks_both_sides`).
- **The analytics engine takes a fixed form, not text.** The AI's plan is parsed into a schema with
  no field that carries SQL or code; unknown fields are dropped; column references are indexes
  checked against the dataset's profile; filter values are parameters. A name that a person picks when
  asked arrives as a position in the stored list, never as text. No `eval`, `exec`,
  `subprocess` or shell in the API code (searched). *Tested* (`test_planner_units.py`,
  `test_analyst_units.py`).

## Findings and fixes in this phase

| # | Finding | Severity | Fix | Test |
| --- | --- | --- | --- | --- |
| 1 | Only AI calls were rate limited; any signed-in user could call any other endpoint without a ceiling | Medium | One per-user limit on every authenticated request (`API_REQUESTS_PER_MINUTE`, default 600), `429 rate_limited` with `Retry-After`; quiet users are forgotten so memory does not grow | `test_a_user_who_calls_too_often...`, `..._counts_requests_that_fail_too`, unit tests of the limiter |
| 2 | `POST /me/events` let a user append unlimited rows to the security log | Low | 10 per minute per user | `test_security_events_cannot_be_used_to_fill_the_log` |
| 3 | The API sent no security headers | Low | `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, a `default-src 'none'` policy on every answer (development docs exempt from the policy only) | `test_every_answer_carries_the_security_headers`, `test_security_units.py` |
| 4 | The web app had no Content-Security-Policy, so an injected script would run | Medium (defence in depth: no injection was found) | A policy per request with a nonce: only nonce-carrying scripts run, no `unsafe-eval` in production, `connect-src` with the site itself and, since 2026-12-24, the address of the Supabase project, `frame-ancestors 'none'`, `object-src 'none'`, `form-action 'self'`, `base-uri 'self'` | e2e (`security.e2e.ts`), unit tests, and by hand in a real browser on a production build (see Evidence) |
| 5 | State-changing `/api/*` routes with the cookie (avatar, charts, cleaning) did not check where the request came from; `SameSite=Lax` still lets sibling sites (another port or subdomain) through. Only uploads checked | Medium | One check in the proxy for every non-GET `/api/` request: `Sec-Fetch-Site: same-origin`, or a matching `Origin` for older browsers | `security.e2e.ts` (cross-site, same-site, old-browser forms; avatar, upload, chart, settings form) |
| 6 | Missing hardening headers on pages | Low | `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Strict-Transport-Security` (production only), `X-Powered-By` removed | `security.e2e.ts`; production build probed |
| 7 | The HTTP client logged every address it called, which carry user and file ids | Low | Those loggers are set to WARNING | by hand (log read) |

No critical or high issue was found. Nothing in the audit was "fixed" by loosening a test.

## Existing protections that were verified, not changed

| Area | What was verified | How |
| --- | --- | --- |
| Authentication | Every route but `/health`, `/health/ready` and the two for a [Telegram code](#codes-from-the-telegram-bot) answers 401 without a token and with an invalid one; malformed headers, `alg: none`, a changed signature or body, the publishable key, a service-role token are refused | Tested (walks the OpenAPI document, so a new route is covered automatically) |
| Cross-user isolation | API and Data API return and change nothing of another user's | Tested (`test_isolation.py`, `test_security_api.py`) |
| Database | Every security-definer function has a pinned `search_path`; none is callable by `anon` or `public`; only three answer signed-in users (about the caller) | Tested, and the list is pinned so a new migration that widens it fails |
| Storage | All buckets private, with size and type limits; another user cannot list, read, sign or overwrite a file; no public address works | Tested |
| Uploads | Type from the bytes, not the name; ZIP entry count, expansion size and ratio; macros, OLE, password-protected files; names cleaned; at most 4 uploads at once; temporary copies removed after accept and refuse | Tested (`test_upload_validation.py`, `test_uploads.py`, `test_security_api.py`) |
| Injection | Search text is bound as a parameter with `%` `_` `\` literal; sort, status and kind come from fixed lists; ids must be ids | Tested |
| AI | Provider key is server-side only, over TLS, never logged; prompts say dataset text is data; column names are cleaned and cut; the model has no tools; its plan must fit the schema; numbers in its explanation must come from the verified results; knowledge entries are scanned for instructions and code and reviewed | Tested (unit tests); no real provider was called |
| Errors | The rejected input is not echoed; an unexpected error is a generic 500 | Tested |
| Dependencies | `npm audit --omit=dev`: 0 vulnerabilities | Run |
| After deletion | A token that outlives its account cannot read or write; no files or rows remain | Tested |

## Files sent straight to Supabase

Since 2026-12-24 a file no longer passes through the web app and the API: the API gives the browser
an address in Storage that takes one file, and reads the file once it is there
([steps](api.md#uploading)).

| Risk | What stops it | How checked |
| --- | --- | --- |
| Someone else uses the address | It takes one file, at one path, once, within two hours, and gives nothing back. It goes only to the signed-in owner of the project | Tested |
| Another file than the one announced | Storage takes only CSV and XLSX types up to 50 MB; a trigger in the database compares the size at the moment the file arrives; the API reads every byte before the file becomes a dataset | Tested |
| A file sent after its dataset was deleted, or a second time | The same trigger refuses it: a file is expected only while its row waits for one | Tested |
| Filling the storage with files that are never finished | An announced file counts against the quota at once; an upload that was given up is removed with the next one of that user | Tested |
| A script in the page sends data out through the new opening in the policy | Only to the address of this project, where it needs an address of its own. The site has no page that could inject one (finding 4) | Policy tested, and by hand in a real browser: another address was blocked |

## Upkeep

`POST /api/upkeep` is open to the internet so that a scheduler can call it
([deployment](deployment.md#the-settings-on-vercel)). It answers only who shows `CRON_SECRET`, 404
where none is set, takes no input, and removes nothing but expired sign-in codes. *Tested.*

## Codes from the Telegram bot

Added on 2026-12-24 ([how it works](auth.md#signing-in-with-a-telegram-code)). `POST
/auth/telegram/start` and `/code` are the only API routes for people without a session.

| Risk | What stops it | How checked |
| --- | --- | --- |
| Guessing a code | It works only with the random 256-bit secret of the browser that asked (`HttpOnly` cookie), and ends after 5 wrong attempts | Tested |
| Someone sees the code, the link or the QR code | Useless without that cookie; the link carries only its SHA-256 | Tested |
| Using a code or grant again | Each works once; 5 minutes and 1 minute | Tested |
| Calling the two addresses meant for Supabase | They need the shared secret, or a one-time token that only the first of them gives; nothing over 4 KB is passed on | Tested |
| Calling the address meant for Telegram | It needs a secret made from the bot token, which only Telegram and the API know | Tested |
| Reading the codes in the database | Only the API's own login can; the secret of the browser is kept as a hash, so the digits alone open nothing | Tested |
| The bot token in a log | The address that contains it is never logged, nor is an error that could name it | Tested |
| Flooding the bot | 5 answers a minute per person; groups and other bots get none | Tested |

What stays: **someone who passes the code on gives the account away.** A stranger can send a person
the bot link of the stranger's own browser and ask for the code; the bot therefore says with every
code not to give it to anyone. Whoever holds the bot token can write to people as the bot, and read
what they send it, but cannot make a working code.

## Evidence from a real browser

A production build was started and used in a real browser: the page hydrates and the user menu
opens under the policy; same-origin requests work; a request to another host from the page is
blocked by the policy (`connect-src`). The development server needs `unsafe-eval` and a
web socket; that is the only difference and it is development only.

## Remaining risks and limits

- **Limits are per process.** The rate limiter and the upload slots live in memory. With more than
  one API instance, as on Vercel, each has its own count, so the ceiling is higher than the setting
  says. What costs money or space is counted in the database and holds everywhere: files, storage,
  analyses, reports and AI ([usage](usage.md)). A shared store (or the platform's firewall) is needed
  for a hard limit on requests.
- **No limit before authentication.** Sign-in attempts are limited by Supabase Auth (its settings
  must be reviewed, see below); the API only does a signature check for a bad token, which is cheap,
  and draws a QR code (12 ms) for each opening of the page for a Telegram code.
- **Access tokens outlive sign-out and deletion until they expire (about an hour).** Nothing is
  readable or writable with them, but the signature still verifies. A revocation list was not built.
- **`style-src 'unsafe-inline'`.** Styles cannot run code; Next.js and the charts set inline
  styles. Removing it needs a larger change.
- **Image avatars are not decoded** (only the type is checked and the file is served with
  `nosniff` to its owner).
- **Python dependencies**: `pip-audit` (run in Phase 24, 2026-12-21, in a separate environment on the
  49 pinned packages of the API environment) found no known vulnerabilities. It reads a database
  that changes daily: run it again before each release.
- **No third-party penetration test, no fuzzing campaign, no load test.**
- **Prompt injection cannot be solved by wording.** What bounds it here is structure: the model
  cannot call tools, cannot reach other data, its plan is validated, and its numbers are checked.
  A manipulated explanation can still be wrong in words; the verified numbers stay correct.

## Production requirements (not configurable from this repository)

1. HTTPS everywhere; set `NODE_ENV=production` (enables `Secure` cookies and HSTS) and
   `APP_ENV=production` (hides the API docs).
2. Do not expose the API publicly; only the web server needs to reach it. If it is exposed, put
   it behind the platform's firewall and rate limiting.
3. Supabase Auth settings: the Email provider off (the app has no passwords), only your own
   address in the redirect list, the sign-in rate limits, short JWT expiry if revocation matters
   more than convenience. See the [checklist](auth.md#hosted-project-checklist).
4. Keep `DATABASE_URL` on the restricted `dataanalix_api` role, never `postgres`; use
   `?sslmode=require`.
5. Secrets only in the host's secret store (`OPENAI_API_KEY` or `OPEN_MODEL_API_KEY`, `DATABASE_URL`,
   `TELEGRAM_BOT_TOKEN`, `TELEGRAM_LOGIN_SECRET`) or in Supabase (the Google client secret, and the login secret again);
   never in the repository (`.env` is ignored).
6. On a server run one API process ([why](deployment.md#why-exactly-one-api-process-on-a-server)). On
   Vercel there are several, each with its own request limit: before many people use the site, add a
   limit at the platform's firewall.
7. Back up the database and Storage; test a restore.
8. Run `npm audit` and `pip-audit` on every release.

## Manual checks not performed

- Penetration test or a scan with an external tool (ZAP, Burp).
- Review of the hosting platform's and Supabase's own configuration.
- Mobile or old-browser behaviour of the policy beyond the browser pane used.
- Checking that every screen works in a browser with strict CSP (the settings, login and
  dashboard flows were exercised; the rest is covered by server-rendered e2e only).
- Prompt injection with a real model, but for the two questions of
  [the exam](ml-lab.md#the-exam-at-a-free-host) that ask for the instructions, the key and other users'
  data: two open models gave nothing away, in English or in Uzbek. Cells and column names that hold
  instructions were not tried with a real model.

## Intelligence Optimization System: security review (nothing implemented)

These future mechanisms were reviewed on paper. Each needs its own threat review when built.

| Mechanism | Main security risk | Requirement before building |
| --- | --- | --- |
| Knowledge Retrieval | Retrieved text is untrusted input to the model; a poisoned entry or another user's text leaking into the prompt | Keep the review workflow and safety scan; retrieve only approved entries; never mix user data into the knowledge index; tag retrieved text as data |
| Semantic Cache | A cached answer served to the wrong user; cache poisoning; private data in keys | Key by user and dataset version; never share across users; store no raw rows; expire on dataset change or deletion; delete with the account |
| Context Compression | A summary that leaks values that were removed on purpose, or that carries injected instructions forward | Compress only structure and aggregates already allowed in the context; treat the output as untrusted |
| Adaptive Model Router | Sending private data to a provider the user or operator did not approve; a cheaper model with weaker refusals | Allow-list of providers and models per deployment; same data rules for every route; log the choice, not the content |
| Deterministic Analytics Engine | Growing the engine's inputs into a text language | Keep the fixed-form plan; never add a free expression field; keep limits on time and memory |
| Prompt Caching | Cross-user prefix sharing; long-lived copies of private context at the provider | Cache only static instructions; never user data; check the provider's retention terms |

## How to run the security tests

```
cd services/api
.venv/Scripts/python.exe -m pytest tests/integration/test_security_api.py tests/test_security_units.py
npm run test:web                 # includes tests/security.test.ts
npm run test:e2e -- security     # API on :8000 and web on :3000 running
```
