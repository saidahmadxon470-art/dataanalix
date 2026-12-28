# Deployment (Phase 26)

How to put DATAANALIX on the internet cheaply and safely. **Nothing has been deployed.** Nothing was
bought and no real AI provider was called; the free hosted Supabase project, opened on 2026-12-24, is
still empty. Everything below marked *tested* was run on this machine against a local stack with
placeholder values; everything marked *pending* needs the real accounts and your approval.

Two roads are prepared:

- [Vercel and hosted Supabase](#vercel-and-hosted-supabase): the owner's choice of 2026-12-24. Free of
  charge, and no server to look after.
- [One server](#one-server) with Docker Compose, for when the limits or the terms of the free plans
  no longer fit.

## Vercel and hosted Supabase

```
 visitor ──https──▶ web (Next.js) ──private──▶ api (FastAPI)
    │                 ▲                            │
    │                 │ Telegram's messages,       ▼
    │                 │ Supabase's questions   hosted Supabase:
    │                 │ about codes,           Postgres, Auth, Storage
    │                 │ the scheduler                       ▲
    └── uploaded files, with a one-time address ────────────┘
```

Both parts are one Vercel project ([Services](https://vercel.com/docs/services), beta on all plans)
in Sydney (`syd1`), where the database of the chosen project is. Only the web app has a public address.

### What changed for it

No program stays on between requests there, a request carries 4.5 MB at most, and copies of the API
share nothing. All of it was built on 2026-12-24 and [tested on the owner's
computer](testing.md#the-site-the-way-vercel-runs-it), not on Vercel.

| What could not stay | What happens now |
| --- | --- |
| Files passed through the web app and the API | The browser sends them straight to Supabase, then the API reads and checks them ([steps](api.md#uploading)) |
| Sign-in codes in the memory of the API | They are in the database ([where](database.md#sign-in-codes)) |
| The bot asks Telegram for messages | With `TELEGRAM_WEBHOOK_URL` Telegram brings them ([how](auth.md#how-messages-reach-the-bot)) |
| A file is prepared for its preview in the background | With `PREVIEW_WAIT_SECONDS` the request waits for it. Another copy of the API prepares it again |
| A database connection is trusted for ever | One that nobody used for a minute is replaced |
| The web app gives the API 5 seconds to answer | 20 seconds, because the first request wakes it up. The home page does not wait |

The first two are the same everywhere. The settings switch the next two, so at home and on a server
the bot and the previews work as before.

| File | Purpose |
| --- | --- |
| `vercel.json` | The two parts, what is public, the region, and a clean-up every six hours |
| `.vercelignore` | The only things `vercel deploy` sends from a computer. The command does not read `.gitignore`: without this file the real `.env` would go along |
| `services/api/pyproject.toml`, `[tool.uv]` | The tested package versions, where Vercel's installer reads them |
| `infrastructure/compose.vercel-way.yaml` | The [rehearsal](testing.md#the-site-the-way-vercel-runs-it) on this computer |

### What fits

| Limit | Free plan | Here |
| --- | --- | --- |
| Size of the Python part | [500 MB](https://vercel.com/docs/functions/runtimes/python) | 330 MB installed (measured in the image) |
| Memory and time of one call | [2 GB, 300 s](https://vercel.com/docs/functions/limitations) | up to 425 MB, tens of seconds |
| Scratch disk | [500 MB](https://vercel.com/docs/functions/runtimes) | 165 MB for a 50 MB file and its preview index (measured) |
| File size | [50 MB in Supabase](https://supabase.com/docs/guides/storage/uploads/file-limits) | 50 MB |
| Use in a month | [1,000,000 calls, 4 hours of CPU, 360 GB-hours of memory, 100 GB of traffic](https://vercel.com/docs/plans/hobby); Supabase [500 MB of data, 1 GB of files, 5 GB of traffic](https://supabase.com/docs/guides/platform/billing-on-supabase) | enough for a few people |

### The settings on Vercel

**Secrets** are marked 🔒. Vercel keeps variables for the whole project, so the web app could read
those of the API too; on a server it cannot.

| Variable | Value |
| --- | --- |
| `APP_ENV`, `LOG_FORMAT` | `production`, `json` |
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | Of the project (Connect) |
| `DATABASE_URL` 🔒 | The transaction pooler (port 6543) from *Connect*, as `dataanalix_api.<ref>` with its own password and `?sslmode=require` |
| `DATABASE_POOL_SIZE` | `5` |
| `TELEGRAM_BOT_TOKEN` 🔒, `TELEGRAM_LOGIN_SECRET` 🔒 | As [below](#environment-variables) |
| `TELEGRAM_WEBHOOK_URL` | `https://<site>/auth/telegram/updates`. Without it the bot stays silent there |
| `CRON_SECRET` 🔒 | At least 16 random characters. Vercel shows it when it calls `/api/upkeep`, which forgets expired sign-in codes |
| `PREVIEW_WAIT_SECONDS` | `20` |
| `PREVIEW_CACHE_MB` | `150`: the scratch disk is small |
| `PREVIEW_WORKERS`, `ANALYSIS_PARALLEL`, `VERIFICATION_PARALLEL`, `REPORT_PARALLEL`, `CLEANING_PARALLEL`, `UPLOAD_PARALLEL` | `1` each: one copy has 1 CPU and 2 GB |
| `USER_STORAGE_QUOTA_MB` | `100`: the project has 1 GB for everyone |
| `AI_PROVIDER` | `none` until you approve the cost |
| `SUPPORT_EMAIL` | Optional: shown on the login and Help pages |

`API_URL` comes from Vercel itself (the binding in `vercel.json`).

### The first time (pending)

Each step changes something outside this computer, so each needs the owner's yes.

1. Supabase: apply the migrations, give `dataanalix_api` a password, set up sign-in
   ([checklist](#supabase-project-checklist-pending-needs-your-project)).
2. Vercel: a project from the root of the repository, with the settings above. Its production address
   must be open to everyone: Telegram, Supabase and the scheduler call it.
3. Sign-in needs that address, so now: the site and redirect addresses and the Keycloak provider in
   Supabase, Supabase's address in the Google client, `TELEGRAM_WEBHOOK_URL` on Vercel
   ([list](auth.md#hosted-project-checklist)). Deploy again.
4. The [smoke test](#smoke-tests-production-read-only), a sign-in with Google and one with a code, a
   small file and one near 50 MB.
5. The bot now belongs to that site. Before `npm run site:start` at home, give `.env` a bot of its own:
   two sites cannot share one ([why](auth.md#how-messages-reach-the-bot)).

What only the first build can show: whether Vercel accepts `services` and `schedules` as written here
(both are beta and were only read about), how long the first request takes after a quiet time, and how
the pooler behaves.

### What it does not promise

- Vercel's free plan is ["for your personal or non-commercial use"](https://vercel.com/legal/terms).
  Before the product earns money it needs the paid plan.
- Over a monthly limit the site is [paused](https://vercel.com/docs/errors/deployment_paused),
  usually for 30 days. Nothing is charged.
- A free Supabase project is [paused after a week of little use](https://supabase.com/docs/guides/platform/free-project-pausing),
  with an e-mail a week before. A few requests a day are usually enough to prevent it, and the
  clean-up makes four.
- The free plan allows [two active projects](https://supabase.com/docs/guides/platform/billing-on-supabase).
  To make room the owner had one of theirs paused on 2026-12-24; its data stays, and it can be resumed
  within a year.
- No automatic backups on the free plan: make them [yourself](#backups-and-restore).
- Request limits per minute are counted by each copy of the API ([security](security.md#remaining-risks-and-limits)).

## One server

```
 visitor ──https──▶ Caddy (80/443, automatic certificate)
                      │
                      ▼
                    web  (Next.js, port 3000, private)
                      │  server-side only: session cookie → bearer token
                      ▼
                    api  (FastAPI, ONE process, port 8000, private)
                      │                │
                      ▼                ▼
        hosted Supabase Postgres   hosted Supabase Storage / Auth
```

One small Linux server running `infrastructure/compose.prod.yaml` (three containers), plus a hosted
Supabase project. Only Caddy is published. The browser never talks to the API; it sends uploaded
files straight to Supabase.

### The alternatives (facts checked 2026-12-22 on the providers' own pages)

| Option | Finding | Verdict |
| --- | --- | --- |
| Web on Vercel | Vercel Functions accept request bodies up to 4.5 MB (a 20 MiB beta needs a Pro plan, 4 GB functions and a flag). Uploads here are up to 50 MB. | **Chosen**: files go from the browser straight to Supabase ([how](#vercel-and-hosted-supabase)) |
| API on Vercel (serverless) | The API keeps per-file preview indexes on local disk, runs jobs of tens of seconds using about 360 MB, and holds limits in process memory. Functions are stateless and short. | **Chosen**, after [changes](#what-changed-for-it) |
| Container platform per service (Render, Fly.io) | Fits technically. Render: 2 GB web service is "$25/month" (1 CPU), no 1 GB size listed. Fly.io: Machine `shared-cpu-1x` 1 GB "$6.70/month", `shared-cpu-2x` 2 GB "$13.39/month" (two apps, a private network and a volume to set up). | **Valid alternative**, more moving parts; no files prepared for it |
| One VM running Compose + Caddy | Simplest: one bill, private network between containers, automatic HTTPS, same files used locally. Hetzner Cloud lists a 2 vCPU / 4 GB server (CX23) "from € 5.99 per month, excl. VAT" but marked *currently unavailable* when read, so availability and price must be confirmed in their console. | **Recommended** when paying (any provider's 2–4 GB Linux VM) |
| Oracle Cloud Always Free, one Arm VM (read 2026-12-24) | Free of charge: [2 Arm OCPUs and 12 GB of memory in all, 200 GB of disk, 10 TB of traffic out a month](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm), enough for the same Compose files. [Signing up](https://docs.oracle.com/en-us/iaas/Content/GSG/Tasks/signingup_topic-Sign_Up_for_Free_Oracle_Cloud_Promotion.htm) asks for a Visa or Mastercard that needs no PIN, and the home region cannot be changed later. No promise that it stays: a new machine can be refused for lack of room, and an idle one (under 20% of CPU, network and memory for 7 days) may be taken back, which a small site has to expect. Unknown: whether it is offered in Uzbekistan; our images on Arm. | Free, but with a card and no promise |
| Supabase Free | 500 MB database, 1 GB files, 50 MB file limit (matches our bucket), **paused after one week of inactivity, no automatic backups**, 2 active projects. | **Staging only** |
| Supabase Pro | "$25/month": 8 GB database, 100 GB files, never paused, daily backups kept 7 days (point-in-time recovery is a paid add-on, "$100 per month per 7 days retention"), Micro compute with 200 pooler connections included. | **Production** |

Estimated monthly cost, only from figures above: Supabase Pro **$25** plus one server. If the Hetzner
4 GB server is available at the listed price, about **€ 6 + VAT**; a Fly.io 2 GB Machine for the API
is **$13.39** plus a small one for the web app. Domain name, e-mail sending, error monitoring and AI
usage are not priced here (not verified). Prices change; check the pages before buying.

### The free server from Oracle (set aside 2026-12-24 for Vercel)

- **Accepts Uzbekistan**: the country is in the list of the [sign-up form](https://signup.oraclecloud.com/).
- **Home region: Germany Central (Frankfurt)**, offered by the form. It cannot be changed later, and
  free servers exist only there. Fastest from the owner's computer (142 ms to connect; Stockholm
  144, Paris 149, London 157, Zurich 171, Mumbai 276). It has
  [three availability domains](https://docs.oracle.com/en-us/iaas/Content/General/Concepts/regions.htm),
  Stockholm and Paris have one, and trying another one is Oracle's own advice when there is no free
  capacity. All EU countries are on Uzbekistan's list of states with adequate protection of personal
  data ([Kursiv](https://uz.kursiv.media/opinions/dannye-klientov-mozhno-hranit-za-rubezhom-chto-kompanii-proverit-do-perenosa/)),
  India and the UAE are not
  ([a law firm's note](https://vakhidovlaw.com/images/files/260825_vp_uz_alert_list_of_foreign_states_pd_rus.pdf)).
  The same note says that its use by private companies is not settled: ask a lawyer before others
  use the site.
- **Runs on Arm**: the base images, every web package with machine code, all 47 pinned Python
  packages and the six Supabase images of the local stack are published for Arm. Looked up, not run.
- **Why Oracle refuses a sign-up**, in the form's own words: prepaid cards, a masked location or
  identity, incomplete or inaccurate details. So: a normal browser, no VPN, a real Visa or
  Mastercard, the address the bank knows.
- **Not promised**: free Arm servers can be out of stock for days, in Frankfurt too, and an idle one
  (CPU, network and memory all under 20% for 7 days) may be taken back. Moving to "Pay As You Go"
  puts a $100 hold on the card and allows real charges.
- **Free accounts get closed**: on Oracle's own forum people report it without warning or reason
  ([January](https://community.oracle.com/customerconnect/discussion/840035/my-always-free-account-was-terminated-without-notice-or-reason),
  [February](https://community.oracle.com/customerconnect/discussion/842370/my-always-free-account-was-terminated-without-any-reason-or-information) and
  [May 2025](https://community.oracle.com/customerconnect/discussion/875400/free-tier-instance-terminated-without-warning-need-urgent-help-recovering-data);
  the last one lost a database that had no copy). How often is unknown. So before real data goes
  there: a daily copy outside Oracle, and a tested way back to the owner's computer.
- **Open**: Supabase on the same server instead of a hosted project. Nothing has to be paused and
  nothing pauses by itself; backups and updates become our work. The whole set uses about 0.5 GB of
  memory when idle.

### Why exactly one API process on a server

A shared rate-limit store was evaluated and not built. The brief asks whether to share rate limits between instances. It is **not justified** now:

- Rate limits are not the only thing that lives in the process. The **preview index** of every
  uploaded file is a SQLite file on that process's disk, and the **heavy-job slots** (analyses,
  reports, cleaning, uploads) are per process by design. A second instance would not share either,
  so a shared limiter alone would not make a second instance correct.
- One process is enough: Phase 25 measured 100 to 144 requests per second on a laptop with 32
  clients and no errors (see [performance.md](performance.md)). The limit that matters is memory
  for heavy jobs, which scales by size of the server, not by count.
- The expensive resource is already shared: the AI **daily ceiling** (`AI_GLOBAL_DAILY_REQUESTS`) and
  the per-user quotas are counted in the database. Only the per-minute request limits are local.
- A shared store would add a service (Redis or a table written on every request) to operate and
  pay for. That is the kind of infrastructure the brief says not to add without measured need.

When one server is not enough, scale **up** first. Several processes give right answers since
2026-12-24 (Vercel runs it that way), but each prepares its own previews and counts its own limits.
They need `PREVIEW_WAIT_SECONDS` and `TELEGRAM_WEBHOOK_URL`; a shared limiter and preview store would
be their own phase with their own measurements.

## Files

| File | Purpose | Status |
| --- | --- | --- |
| `infrastructure/docker/api.prod.Dockerfile` | API image: non-root, no reload, one worker, JSON logs, health check | built, run: tested |
| `infrastructure/docker/web.prod.Dockerfile` | Web image: two stages, production dependencies only, secrets read at run time | built, run: tested (1.16 GB; see Limits) |
| `infrastructure/compose.prod.yaml` | Caddy + web + api; only 80/443 published; memory limits; read-only web; log rotation | validated and run locally: tested |
| `infrastructure/compose.rehearsal.yaml`, `home.env` | The same images on the owner's computer with the local Supabase: `npm run site:start`, always on while the computer is ([README](../README.md#always-on-on-this-computer)). Not a deployment | run there: [tested](production-testing.md#always-on-on-one-computer-2026-12-24) |
| `infrastructure/caddy/Caddyfile` | HTTPS, Host passthrough, 5 MB body cap (files go around it), JSON access log | run locally with a local certificate: tested |
| `.env.production.example` | Every setting, with placeholders | documented |
| `scripts/smoke-test.mjs` | Read-only checks of a live deployment | run against the local stack; the two sign-in checks can pass only with real Google keys and a real bot |
| `infrastructure/scripts/backup-db.sh` | Extra logical backup | restore procedure tested locally; script itself not run against a hosted project |
| `.github/workflows/ci.yml` | Lint, tests, types, build, image builds, audits | written, YAML parsed; **not run on GitHub** (no remote) |
| `services/api/app/logs.py`, `config.py` | `LOG_FORMAT=json`; production refuses an incomplete configuration | tested (13 unit tests) |

## Environment variables

Set them in `.env.production` on the server (copy `.env.production.example`; the file is ignored by
git and Docker builds). **Secrets** are marked 🔒: they live only on the server, never in the
repository, an image, a build log, or a browser. The web container receives only what it needs.

| Variable | Container | Required | Meaning |
| --- | --- | --- | --- |
| `SITE_ADDRESS` | caddy | yes | Domain visitors use (DNS must point at the server) |
| `SUPABASE_URL` | web, api | yes | `https://<ref>.supabase.co`; the API refuses `http://` in production |
| `SUPABASE_PUBLISHABLE_KEY` | web, api | yes | The publishable key (`sb_publishable_…`), never the secret/service_role key |
| `DATABASE_URL` 🔒 | api | yes | The restricted `dataanalix_api` role, own strong password, `?sslmode=require`. Refused if it still has the sample password |
| `TELEGRAM_BOT_TOKEN` 🔒 | api | for the Telegram button | A bot made for this site only ([steps](auth.md#telegram)). Without it the button answers "not set up yet" |
| `TELEGRAM_LOGIN_SECRET` 🔒 | api | with the bot token | At least 32 random characters, the same as in Supabase's Keycloak provider. The sample value is refused |
| `OPENAI_API_KEY` 🔒, `OPENAI_MODEL` | api | only with `AI_PROVIDER=openai` | Server side only. Leave `AI_PROVIDER=none` until you approve cost |
| `OPEN_MODEL_BASE_URL`, `OPEN_MODEL_API_KEY` 🔒, `OPEN_MODEL_NAME`, `OPEN_MODEL_REASONING` | api | the first three only with `AI_PROVIDER=open_model` | An open model at a host of your choice ([which, and what it sees](ai.md#an-open-model)) |
| `AI_PROVIDER`, `AI_REQUESTS_PER_MINUTE`, `AI_GLOBAL_DAILY_REQUESTS` | api | no | Default off; per-user and operator-wide AI ceilings |
| `API_MEMORY`, `WEB_MEMORY` | compose | no | Container memory limits (defaults 2g, 512m) |
| `MAX_UPLOAD_MB`, `USER_STORAGE_QUOTA_MB`, `PREVIEW_CACHE_MB` | api | no | 50, 500, 1024 |
| `ANALYSIS_MEMORY_MB`, `*_PARALLEL`, `PREVIEW_WORKERS` | api | no | Heavy-job limits (see Sizing) |
| `API_REQUESTS_PER_MINUTE`, `DATABASE_POOL_SIZE`, `LOG_LEVEL` | api | no | 600, 10, INFO |
| `RELEASE` | compose | no | Image tag, used to roll back |

`TELEGRAM_WEBHOOK_URL`, `CRON_SECRET` and `PREVIEW_WAIT_SECONDS` are for
[Vercel](#the-settings-on-vercel); one server does not need them, and the Compose file does not pass
them on. `SUPABASE_PUBLIC_URL` is for a web server that reaches Supabase at an address browsers cannot
use, as on the owner's computer: uploaded files go to it.

Set by the images, not by you: `APP_ENV=production` (hides `/docs`, turns on the startup checks),
`LOG_FORMAT=json`, `NODE_ENV=production` (secure cookies, HSTS, nonce-based CSP),
`PREVIEW_CACHE_DIR=/var/cache/dataanalix` (a volume).

**HTTPS, cookies, origins, headers.** Caddy obtains the certificate and redirects http to https.
The web app sets `Secure`, `HttpOnly`, `SameSite=Lax` cookies and `Strict-Transport-Security`
in production, and a per-request CSP with a nonce. State-changing requests are accepted only from
the site's own origin (compares `Sec-Fetch-Site`, or `Origin` with `Host`; Caddy passes `Host`
unchanged, which is why the proxy must not rewrite it). **There is no CORS setting**: the API is not
published, and Supabase Storage, where the browser sends files, accepts them from any site by itself
(the one-time address is the protection). `connect-src` allows the site and the Supabase project.

## Sizing (from the Phase 25 benchmarks)

Measured: an idle API container used 119 MB, the web container 179 MB, Caddy 28 MB. A
50 MiB file needs up to about 360 MB for the independent verification and the server peaked at
423 MB while indexing, analysing and reporting on it; a 50 MiB report takes about 47 s. One process
is enough for the request load.

| Server | `API_MEMORY` | Settings | Notes |
| --- | --- | --- | --- |
| 4 GB | 2g | defaults (`*_PARALLEL=2`, `UPLOAD_PARALLEL=4`, `PREVIEW_WORKERS=2`) | The tested configuration |
| 2 GB | 1g | `ANALYSIS_PARALLEL=1`, `VERIFICATION_PARALLEL=1`, `REPORT_PARALLEL=1`, `CLEANING_PARALLEL=1`, `UPLOAD_PARALLEL=2`, `PREVIEW_WORKERS=1` | Derived from the measurements, **not run at a 1 GB limit**. Busy moments return `503 busy` instead of using more memory |

Disk: `PREVIEW_CACHE_MB` (default 1024) is the cap of the cache volume; leave 5 GB free for the
images and logs (container logs rotate at 5 × 10 MB per container).

## Supabase project checklist (pending: needs your project)

1. Create the project (Free for staging, Pro for production) in the region closest to the server.
2. Link and apply the migrations — **never `db reset` on a hosted project**:
   ```powershell
   npx supabase link --project-ref <ref>
   npx supabase db push --dry-run     # read what would run
   npx supabase db push
   ```
   Read `--dry-run` first. The migrations are forward-only: for a risky change, add columns first,
   deploy code that uses them, and remove old ones in a later release.
3. Set the API role's password once (`supabase/migrations/20261213000003_api_role.sql` explains):
   `alter role dataanalix_api with password '<long random>';` — run it in the SQL editor, not in a file.
   `supabase/seed.sql` is for the local stack only and must not be applied remotely.
4. Connection: the API holds up to `DATABASE_POOL_SIZE` (10) connections, well under the Micro
   plan's listed 200 pooler connections. Copy the connection string from the project's *Connect*
   panel: the transaction pooler (port 6543) for Vercel, and for any server without IPv6, because
   the direct address answers only over IPv6 on the free plan. Keep `?sslmode=require`. The API opens
   each request with plain `begin; set local …` statements and prepares nothing outside a
   transaction, which is why it is compatible with a transaction-mode pooler; this was **not tested
   against Supabase's pooler**.
5. Auth settings: follow the [hosted project checklist](auth.md#hosted-project-checklist). In
   short: site URL and one redirect address on your domain, the **Email provider off**, Google on with
   its own keys (they live in Supabase only, not in `.env.production`), and Keycloak on for the
   Telegram codes. Supabase calls the site for those, so it must be reachable from the internet. The
   app sends no e-mail, so no SMTP sender is needed.
6. Storage: the migrations create the private `datasets` bucket (50 MB, CSV/XLSX only) and its
   policies. Check in the dashboard that it is not public. Free projects cannot exceed 50 MB per
   file, which matches `MAX_UPLOAD_MB=50`.
7. RLS: every table is protected and verified by the isolation suite (`tests/integration`). After
   the first `db push`, run the Supabase *Security Advisor* and read it.

## Deploy: staging, then production

Use the same steps twice: staging (a Free project, a test domain, `AI_PROVIDER=none`) and
production. Do not point staging at the production project.

1. Server: any Linux VM with Docker Engine and the Compose plugin, ports 80 and 443 open, DNS A/AAAA
   record for `SITE_ADDRESS`. Keep SSH to keys only and enable the provider's firewall (only 22, 80, 443).
2. `git clone` the repository on the server (or copy it), `cp .env.production.example .env.production`,
   fill it, `chmod 600 .env.production`.
3. Build and start:
   ```
   RELEASE=$(git rev-parse --short HEAD) docker compose -f infrastructure/compose.prod.yaml --env-file .env.production up -d --build
   ```
4. Wait until `docker compose … ps` shows `api` and `web` healthy, then run the smoke tests below.
5. Create a first user by signing in with Google in the browser. Make the account an administrator only if
   needed (knowledge base review), by SQL in the dashboard.
6. Turn on AI only when you approve the cost: set `AI_PROVIDER` and what it needs
   ([settings](ai.md#setup)), and restart. Check the *Usage* screen after the first questions.

## Smoke tests (production, read-only)

```
node scripts/smoke-test.mjs https://app.example.com
```

It checks: web liveness, public home and login pages, that Google and the Telegram bot are set up
(left out with `--insecure`), CSP with nonce and no `unsafe-eval`,
frame/nosniff/HSTS headers, no `X-Powered-By`, a cross-site upload is refused (403), an upload with
no session is refused (401), a private page redirects, http redirects to https, and the API is not
reachable through the web address. It signs in as nobody and creates nothing. Then by hand:

- `docker compose -f infrastructure/compose.prod.yaml exec api python -c "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready').status)"` prints 200 only when the API reaches the database.
- Sign in with Google and, in another browser, with a Telegram code. With one of them upload a small CSV,
  open its preview and profile, run one analysis, confirm it shows *verified*, download a report,
  sign out.
- Upload a file near 50 MB once in the browser, to see that it reaches Supabase and is checked in time.
- `curl -I http://<server-ip>:8000` and `…:3000` from outside must fail (not published).
- Run [Mozilla Observatory](https://developer.mozilla.org/en-US/observatory) or an equivalent header scan against the domain.

Tested locally in Phase 26 (placeholder values, local certificate): the 9 smoke checks of that time passed; the API
container runs as user 10001 and answers `/health`; `/docs` returns 404; `/health/ready` returns
503 when the database is unreachable (fail closed); logs are one JSON object per line; the stack
used 119 MB (api), 179 MB (web) and 28 MB (Caddy) at rest. **Not tested:** a real domain and
certificate, sign-in with the real Google and Telegram on a public address.

## Monitoring and logs

- **Logs.** `LOG_FORMAT=json`: one object per line (`time`, `level`, `logger`, `message`, and
  `exception` when there is one) on the container's output; Caddy writes its own JSON access log. Logs
  carry identifiers and counts, never file contents, tokens or e-mail addresses. The API's own access
  log is off (its addresses contain user and file ids). Read them with
  `docker compose -f infrastructure/compose.prod.yaml logs -f api`.
- **Alerts to set up.** (1) An external uptime check on `https://<domain>/api/health` every minute; (2)
  a disk and memory alert from the server provider; (3) a daily look for `"level": "ERROR"` in the API
  logs. The ERROR lines that matter: `Database connection failed` (database or credentials),
  `Unexpected database error`, and `analysis_busy`/`503` peaks (raise the server size or limits).
- **Error monitoring.** No third-party monitoring service is integrated: none was chosen, priced or
  approved, and sending errors outside needs a privacy decision. If you add one, scrub request
  bodies and file names first.
- **Supabase** has its own database and auth logs and advisors in the dashboard; read them weekly.

## Backups and restore

1. **Primary:** Supabase Pro daily backups (7 days). Free has none, so do not keep real data on Free.
   Point-in-time recovery is a paid add-on; decide when users hold data you cannot re-create.
2. **Extra copy:** `infrastructure/scripts/backup-db.sh` writes a `pg_dump -Fc` of the `public`, `auth`
   and `private` schemas (run it from your own computer or a job with the owner connection string; the
   file holds personal data: encrypt it and keep it off the server). Run it weekly and before every
   migration.
3. **Files:** uploaded files live in Supabase Storage, which is *not* in the database dump. Preview
   indexes are copies and rebuild on demand. If files matter, copy the `datasets` bucket on a schedule
   (Supabase Storage is S3 compatible) and test it.
4. **Restore drill (tested locally, 2026-12-22):** a dump of the local database was restored into a
   new empty database with `pg_restore --no-owner --no-privileges`: the user and all 29 `public`
   tables came back. Two expected errors appeared (`schema "public" already exists`, and a trigger
   that needs the `private` schema, which the drill did not dump; the script now includes it). To
   restore for real, create a new Supabase project, apply the migrations (`db push`), then
   `pg_restore --data-only --disable-triggers` the dump, then copy the Storage files. Do the drill on
   a staging project before you need it. Never restore over production without a second copy of the
   current state.

## Rollback

- **Code.** Every build is tagged with `RELEASE`. Keep the previous images on the host (do not run
  `docker image prune -a` right after a deploy). Roll back with:
  ```
  RELEASE=<previous> docker compose -f infrastructure/compose.prod.yaml --env-file .env.production up -d --no-build
  ```
  then run the smoke test. If the previous image is gone, check out the previous commit and rebuild.
- **Configuration.** Keep the previous `.env.production` (`cp` before editing); restart with
  `up -d`.
- **Database.** Migrations are forward-only. Rolling code back is safe only if the previous code works
  with the new schema, so make schema changes additive (see Supabase checklist, step 2). If a migration
  itself is wrong, write a new corrective migration; restore from backup only for data loss.
- **Maintenance.** `docker compose … stop web` shows visitors nothing; a static page is not prepared.

## CI/CD

`.github/workflows/ci.yml` runs on every pull request and push to `main`: ruff (lint and format),
engine tests, API unit tests, API integration tests on a real local Supabase stack with the AI provider
off, web typecheck, lint, unit tests and build, validation of the production compose file, both
production image builds, and `npm audit` and `pip-audit` (reported, not blocking). It uses no secrets
and does not deploy. The end-to-end suite (`npm run test:e2e`) is not in CI because it needs the API, the web
server and the database running together; run it before a release. Continuous
deployment is deliberately not set up: deploy by hand with the steps above until a staging
environment has been used a few times.

## Limits and remaining risks

- **On one server**, a single API process: an outage of the server or the database is an outage. Fine
  for a launch, and measured as sufficient for the request load, not for a heavy or global audience.
- **Rate limits are per process** and restart with it; a restart also loses the preview indexes (they
  rebuild when a file is opened).
- **On Vercel** a call ends after 300 seconds: a download of 50 MB needs at least 170 KB a second.
- **Heavy jobs are refused, not queued** (`503 busy`) when their slots are full.
- **Web image is 1.16 GB** (production dependencies include the chart library). It works; a
  standalone Next.js build would shrink it and is a later optimisation.
- **Untested against hosted Supabase:** the pooler connection, Google and Telegram sign-in, Storage limits on
  a real project, and the hosted advisors. **Untested:** real certificate issuance, sizing at a 1 GB
  memory limit, CI on GitHub, the backup script against a hosted database, a Storage backup.
- **Not done in Phase 26:** penetration test, token revocation, external error monitoring, a
  maintenance page, multi-region or multi-instance operation, Kubernetes (not justified), the Phase 19
  real-provider baseline and the Phase 20 AI summary validation (both still need a funded account
  and your approval).
