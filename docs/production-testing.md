# Production testing (Phase 27)

Tested 2026-12-22 and 2026-12-23.

**Nothing is deployed, so nothing here is production or staging evidence.** No server, domain or
real TLS certificate exists, and the hosted Supabase project opened on 2026-12-24 is still empty.
Every result below is **local**: the
production Docker images and Compose file, run on one Windows laptop (Docker Desktop, about 8 GB of
RAM shared with the local Supabase stack and an unrelated project).

**Launch decision: NOT READY** for beta users. No code defect that blocks a launch is known, but
the deployment itself has never been run. See [Before Phase 28](#before-phase-28).

Since 2026-12-24 people sign in with Google or Telegram only. What this page says about sign-up and
passwords describes the app before that. The images were rebuilt that day:
[Always on, on one computer](#always-on-on-one-computer-2026-12-24).

## Environment

Caddy (HTTPS, self-signed, `https://localhost`) → web (`web.prod.Dockerfile`) → API
(`api.prod.Dockerfile`, one process) → local Supabase (Postgres, Auth, Storage).

```
docker compose -f infrastructure/compose.prod.yaml -f infrastructure/compose.rehearsal.yaml \
  --env-file <your rehearsal env> up -d --build
```

[compose.rehearsal.yaml](../infrastructure/compose.rehearsal.yaml) differs from production: the API
runs with `APP_ENV=development` (the production check refuses a local database, correctly), ports
3000 and 8000 are open on 127.0.0.1, AI is off, and the request limit was raised for load tests.
Since 2026-12-24 its containers also join the inner network of the local Supabase.

| Evidence class | What exists |
| --- | --- |
| Local | Everything on this page |
| Staging | None (nothing is published) |
| Production | None |

## Results

| Check | Command | Result |
| --- | --- | --- |
| Smoke test over HTTPS | `node scripts/smoke-test.mjs https://localhost --insecure` | 9 of 9 |
| End-to-end suite against the containers | `npm run test:e2e` | 130 passed; `ai.e2e` (2 tests) hit a 180 s setup timeout on the loaded laptop and passed 2 of 2 when run alone. 6 opt-in tests skipped |
| 52 MB CSV through Caddy, web and API | `E2E_LARGE=1 E2E_BASE=https://localhost npm run test:e2e -- large` | Passed |
| Restarts and a frozen database | `E2E_RECOVERY=1 npm run test:e2e -- recovery` | 4 of 4, limits below |
| Black-box security probe | `scripts/security_probe.py --api … --web …` | 71 of 71 |
| Per-user request limit (60 a minute) | manual | Calls 61 to 100 answered 429 with `Retry-After`; a second user and `/health` unaffected |
| `npm audit` | with and without dev packages | 0 vulnerabilities |
| Python dependency audit | `pip-audit --path services/api/.venv/Lib/site-packages` | Application dependencies clean. Two advisories for `pip` 25.2 itself (the installer in the local environment, fixed in 26.2). Audited the local environment, not the image |
| Mobile (375 px), English and Uzbek | built-in browser | No sideways scroll on dashboard, datasets, dataset, projects, reports, settings (English); settings, dataset, dashboard, reports, analyst (Uzbek). AI page says AI is not configured |
| Secrets in client files, images and logs | searched by value | No cookie secret, publishable key, service key, `DATABASE_URL` or JWT found |

Sign-up, sign-in, sign-out, password recovery, protected routes, upload of CSV and XLSX, preview,
profile, cleaning, analysis, verification, charts, reports, history, settings, usage limits and
account deletion are covered by the end-to-end suite above.

Regression after the fixes: API 843 passed, engine 385, web unit 145; typecheck, lint and ruff
clean; the web production build ran inside the image build. The full end-to-end suite ran on the
rebuilt containers.

## Performance and resources

Containerised API, 2 GB memory limit
(`bench_api.py --url http://127.0.0.1:8000 --container dataanalix-prod-api-1`). Seconds:

| File | Upload | Preview ready | Profile | Analysis | Report |
| --- | --- | --- | --- | --- | --- |
| small | 0.31 | 0.18 | 0.11 | 0.13 | 0.98 |
| medium | 0.73 | 1.01 | 7.43 | 0.29 | 2.85 |
| 13 MB | 3.44 | 5.71 | 6.39 | 1.06 | 12.11 |
| 50 MiB | 4.68 | 14.23 | 15.77 | 5.34 | 42.25 |

- Peak API memory 519 MB (50 MiB file), at most 218 % CPU, no out-of-memory kill, no restart.
- Idle: API 118–286 MB, web 180–267 MB, Caddy 28–41 MB.
- Dataset list, 1 / 8 / 32 clients: 53 / 95 / 82 requests a second, p95 765 ms at 32.
- Preview, 1 / 8 / 32 clients: 52 / 32 / 26 requests a second, p95 1.43 s at 32.
- Bursts beyond the heavy-job slots answer `503 busy`; nothing else failed.

These are slower than on the same laptop without containers (Phase 25). They do not predict a
Linux server.

## Recovery

| Interruption | Observed |
| --- | --- |
| API restart | Web answers 503 for about 3.4 s, then recovers by itself |
| Web restart | Back in 11 s in the test; `docker restart` itself takes about 1 s since the fix below |
| Database frozen (`docker pause`) | `/health` 200, `/health/ready` 503, recovery under 1 s after unpause |

While the database is frozen, a page request waits about **30 s** (the first) or **20 s** before it
shows the unavailable state. It does not fail fast.

## Always on, on one computer (2026-12-24)

`npm run site:start` keeps the web app, the API with the Telegram bot and the local Supabase running
in Docker on the owner's laptop. Checked with images built from the current code:

| Check | Result |
| --- | --- |
| End to end, with the stand-in for Telegram | 152 passed |
| A crash of the API: every program in the container killed | The site and the bot were back after 4.0 s |
| A crash of the web app | Back after 2.1 s |
| The API stays stopped (`API_DOWN=1`) | Every page answers at once and says so |
| All parts stopped, then started in the wrong order, the database last | Everything answered 2 s after the database |
| Crashes, restarts and a frozen database (`E2E_RECOVERY=1`) | 6 of 6 |
| A file just under 50 MiB (`E2E_LARGE=1`) | Uploaded in 5.8 s, preview ready after 8.8 s |
| Smoke test with the owner's Google keys and bot | 10 of 10 |
| Memory at rest | Web 85 MB, API 91 MB |

The first end-to-end run failed once: a Telegram sign-in waited 10 s and gave up. The containers
reached Supabase through `host.docker.internal`, out to Windows and back. Of 3,000 requests that way
60 took over a second and 40 had no answer after 12 s; on Docker's inner network none of 3,000 took
over 0.1 s. The site now joins that network. Measured again on every road the site and the browser
use: 12,000 requests, none over 0.1 s.

With the API stopped, a page took over 4 s to say so: Docker passes the name of a stopped container
on to Windows, which needs that long to refuse a name of one word. The addresses now end in
`.internal`, which is refused in milliseconds.

The same evening the code changed for [Vercel](testing.md#the-site-the-way-vercel-runs-it), and the
site at home with it: uploaded files now go straight to Supabase, and codes are kept in the
database. On new images everything in the table except the start in the wrong order and the memory
was run again and passed.

Seen since (2026-12-26): after a restart of the computer everything came back by itself once Docker was
started, and it went on after sleep.

**A change of the network can freeze Docker's own network** (seen once, 2026-12-26). The laptop left its
Wi-Fi and joined again, and the Linux in which Docker runs never let go of a lock (`netvsc_change_mtu` in
its `dmesg`). What runs goes on running and answering, but no container can be started or stopped:
`npm run site:stop` hangs. It is a fault of WSL, and nothing in this project can prevent it. Only a restart
of Docker helps, and it stops **every** project in it for a few minutes. An ordinary restart hung as well;
this went through, one line after another:

```powershell
docker desktop stop --timeout 90
```

```powershell
docker desktop stop --force
```

```powershell
wsl --shutdown --force
```

```powershell
docker desktop start
```

The first line fails after its 90 seconds, but by then it has ended the programs in all containers, the
databases too; the next two close only what is stuck. Ten seconds after the start both projects answered
with all of their data. The site's container that had been caught while stopping was made anew by
`npm run site:start`.

## Backup and restore

**Database**, dump of `public`, `auth` and `private`, restored into a throwaway database: 2.2 MB
dump in under 1 s, restore about 3 s, 56 tables with identical row counts. One expected error
(`schema "public" already exists`). The database was tiny; time on real data is unknown.

**Storage** (not included in a database dump), with
`scripts/storage_backup_drill.py --api …`: a 1.4 MB object copied out (0.35 s) and restored into a
scratch bucket (0.29 s), identical by SHA-256. This proves the method for one object. There is
**no scheduled Storage backup**.

**Data-loss window:** everything since the last backup. [backup-db.sh](../infrastructure/scripts/backup-db.sh)
is not scheduled anywhere, so today the window is unlimited.

## Defects found and fixed

| Defect | Severity | Fix |
| --- | --- | --- |
| A database that accepts the connection but does not answer gave `500`, also from `/health/ready` | Medium | Socket timeout and connection reset are `503 service_unavailable`; regression test |
| The web container ran through `npx`, so a stop signal did not reach Next.js cleanly | Low | Node runs Next directly; `init: true` on web and API |
| A report end-to-end test could start before the file was read | Test only | Waits for the columns |
| A connection to the file storage that was cut failed the upload with `503`. Seen when many files come at once and the computer is short of memory (2026-12-27) | Medium | Asked once more; only a file that was sent in part is not. `test_storage_client.py` |
| The same between a browser and the storage: one cut, and the person had to choose the file again. On a phone's internet that is common (2026-12-27) | Medium | The page sends the file again by itself, 1, 4 and 10 seconds later. The storage keeps nothing of a file that came in part; if it says that it has the file, the try before had arrived. `send-file.test.ts` |

## Open security and operational findings

| Finding | Severity | Remediation |
| --- | --- | --- |
| Removing a user in Supabase (dashboard or admin API) leaves their files in Storage. Found as 32 files (12 MB) left by test users on the local stack | Medium (privacy) | Delete accounts through the app, which removes files. Add an orphan check to operations |
| A frozen database makes requests wait 20–30 s, which can use up workers under load | Low | Shorter connect and read timeouts, measured on the hosted database |
| An upload over the size limit was cut off mid-transfer instead of answering `413` | Low | **Gone since 2026-12-24**: the size is checked before the file is sent |
| `/docs` is served when `APP_ENV` is not `production` | Info | The API is not exposed publicly; check on staging that `/docs` is 404 |

## Not tested (blocked or out of reach)

- Real domain and certificate, firewall, server hardening, the CI workflow on GitHub.
- Hosted Supabase: migrations, RLS and Supabase advisors, private Storage, connection limits,
  hosted backups and point-in-time recovery.
- Signing in with the real Google and Telegram on a public address. On the owner's computer both
  worked on 2026-12-24.
- Penetration test and external scanners. The probe is our own and shares our assumptions.
- Load from several machines, a soak test, 50 MiB XLSX.
- **Real AI.** AI was off throughout. The Phase 19 real-provider baseline and the Phase 20 AI
  summary check are still open and need a funded account and approval. No AI quality is claimed.

## Before Phase 28

1. Choose a server, domain and Supabase plan. **Chosen on 2026-12-24**: Vercel and a hosted
   Supabase project, both free ([guide](deployment.md#vercel-and-hosted-supabase)).
2. Deploy to staging; run the smoke test, the security probe (adapted to hosted keys, with
   throwaway users) and a 50 MB upload there.
3. Run CI on GitHub, and audit the packages inside the API image.
4. Set up Google and Telegram ([checklist](auth.md#hosted-project-checklist)) and sign in with both.
5. Schedule database and Storage backups off the server, and restore from them once.
6. Set up uptime and error alerts.
7. Decide whether the beta runs with AI off; if not, finish the Phase 19 and 20 checks first.
