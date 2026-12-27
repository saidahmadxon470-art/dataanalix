# Testing (Phase 24)

What is tested, how to run it, what the numbers mean and what is not covered. Numbers are from
the runs listed at the end; nothing here was assumed.

## The suites

| Suite | Where | What it needs | Command (from the repository root unless noted) |
| --- | --- | --- | --- |
| Engine | `analysis-engine/tests` | nothing | `cd analysis-engine && ../services/api/.venv/Scripts/python.exe -m pytest` |
| API, unit | `services/api/tests/test_*.py` | nothing | `cd services/api && .venv/Scripts/python.exe -m pytest tests --ignore=tests/integration` |
| API, integration | `services/api/tests/integration` | local Supabase (Docker Desktop running) | `cd services/api && .venv/Scripts/python.exe -m pytest` |
| Web, unit | `apps/web/tests` | nothing | `npm run test:web` |
| Web, end to end | `apps/web/e2e` | local Supabase, the stand-in for Telegram, the API on :8000 started as below, the web app on :3000 | `npm run test:e2e` |
| Static | everything | nothing | `npm run typecheck`, `npm run lint`, `ruff check app tests`, `ruff format --check app tests`, `npm run build` |

If the always-on site is running, stop it first (`npm run site:stop`): it uses the same ports.

For e2e, start the stand-in for Telegram, and in another terminal the API without an AI provider and
with that bot:

```powershell
services\api\.venv\Scripts\python.exe services\api\tests\fake_telegram_server.py
```

```powershell
$env:AI_PROVIDER = "none"; $env:TELEGRAM_BOT_TOKEN = "stand-in"; $env:TELEGRAM_API_URL = "http://127.0.0.1:9912"; services\api\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir services\api --port 8000
```

The root `.env` may name a real provider and a real bot; with them tests fail and, worse, could
reach a paid provider. **No test calls a real AI provider or the real Telegram**: the API tests use
a scripted model or a local fake server, and the engine tests use no model at all.

Run one area: `-k name`, one file by path. Coverage:
`pytest --cov=app --cov-report=term-missing:skip-covered` (needs `pytest-cov`),
`npx vitest run --coverage` in `apps/web` (needs `@vitest/coverage-v8`; added as a dev dependency
in Phase 24).

## Test data and isolation

- All data is synthetic and built in code (`tests/files.py`, per-test CSV strings, a generator for
  large files). No real user data is read.
- Each integration test creates its own users through the Supabase admin API and the `make_user`
  fixture deletes them, their rows, files and audit rows afterwards. e2e files create users with
  `e2e-<uuid>@example.test` and delete them in `afterAll`, since 2026-12-27 with their files.
- A run that is stopped half way can leave `test-…` or `e2e-…` users; remove their files and then the
  users with the secret key (never `supabase db reset`, which would remove real local data). The site
  itself never leaves a file behind: an account cannot go before its files have gone.

## What each area has (Phase 24 added the rows marked +)

| Area | Covered by |
| --- | --- |
| Signing in and out, profile, settings, deletion | `auth.e2e`, `settings.e2e`, `test_settings_api`, `test_profile`; + expired, cut-off and altered session cookies (`ui.e2e`) |
| Signing in with a Telegram code (2026-12-24) | `telegram.e2e`, `test_telegram_sign_in` (the codes in the database, both ways the bot's messages arrive), `test_telegram_units` |
| Files sent straight to Storage (2026-12-24) | `test_uploads` (what an address takes, files given up or left behind), `upload.e2e`, `send-file.test.ts` |
| Upload, preview, profiling, cleaning, access | `test_uploads`, `test_upload_validation`, `test_preview*`, `test_profiling_api`, `test_cleaning_api`; + 18 unusual files through the whole chain, an exact-to-the-byte upload limit, a 13 MB / 300,000-row file (`test_reliability_api`) |
| Analytics, charts, history, verification | engine tests (379), `test_analysis_api`, `test_charts_api`, `test_verification_api` |
| AI (understanding, planning, names, explanation, knowledge, errors) | `test_analyst*`, `test_planner*`, `test_matching*`, `answer-view.test.tsx`, `test_ai_*`, `test_knowledge*`, `test_evaluation*`; scripted models only |
| Combining files, why sales changed, notes about days (2026-12-28) | `test_combining`, `test_combining_api`, `test_why`, `combine-workspace.test.tsx`, `why.test.tsx`, `combine.e2e` |
| Why sales changed, in reports (2026-12-28) | `test_reports_api` (three languages, page, PDF, Excel, no names of people, a note that looks like a formula) |
| Reports (PDF, Excel, download, permissions) | `test_reports_api`, `test_reports_units`; + the size limit of a stored report (see Bugs found) |
| Usage and limits | `test_usage_api` (parallel reservations, settling, caps), `test_usage_units`; + simultaneous uploads, deletes, edits, reports and account deletion (`test_reliability_api`) |
| Security | `test_security_api`, `test_security_units`, `test_isolation`, `test_tokens`, `security.test.ts`, `security.e2e` |
| UI in Uzbek, Russian and English, light and dark, empty and error states | + every main page in `en`/light, `uz`/dark and `ru`/system checked for raw message keys, placeholders and empty shells; + all pages with the API stopped (`ui.e2e`, run with `API_DOWN=1`) |
| Mobile | checked by hand in a browser at 375 px (see below); not automated |

## Bugs found and fixed in Phase 24

1. **A report just under the app's size limit could fail with a wrong message.** The generator
   limits the stored text to 900,000 bytes, but the database measures the document in its own
   JSON format, which takes about six times the text for small numbers, and refuses more than
   1 MiB. A report between the two limits ended as `422 invalid_value "A value is not allowed"`
   and was discarded. It is now `413 report_too_large`, with no report and no file left behind.
   Tests: three boundary cases in `test_reliability_api.py`. A real report is far below the limit;
   this is the Phase 20 "1 MiB boundary" task.
2. **The dashboard promised things that exist.** It showed a disabled "New analysis (Coming soon)"
   button and an "AI usage: Not tracked yet" card, although the analyst (Phase 12 to 15) and usage
   tracking (Phase 21) are built. The button is removed (the analyst button is the entry) and the
   card now leads to Usage and limits. Test: `ui.e2e`.

No other defect was found by the new tests: the 18 unusual files, the simultaneous requests and the
API-down pages all behaved as designed. A failed summary of a column of numbers beyond float range
is a documented `analysis_wrong_type`, not a crash.

## Outstanding tasks from earlier phases, assessed

| Task | Status | Why |
| --- | --- |
| Phase 19: real AI provider baseline | **Partly done** | Two open models took the 90 cases on 2026-12-25 at a free host ([results](ml-lab.md#the-exam-at-a-free-host)). OpenAI's still needs a funded account and your approval of cost, model and number of requests |
| Phase 20: real-provider validation of the AI report summary | Still open | Needs a provider. The exam of 2026-12-25 asked for plans and explanations, not for report summaries |
| Phase 20: large-file and 1 MiB boundary tests | **Done** | A 13 MB / 300,000-row file runs through upload, preview, analysis, report and removal in about 26 s; the report limit and the upload limit are tested at the boundary. Not tested: a file at the 50 MB maximum (about 2 minutes of upload and index time per run; run by hand before a release) |
| Phase 21: model pricing and cost accuracy | **Partly done** | The seeded gpt-4.1 price (2.00 / 8.00 USD per million input / output tokens) matches OpenAI's public pricing page as read on 2026-12-21 (undated page, one source). The row is left `verified = false` because the page shows no date and changing it needs a migration. The arithmetic is unit tested (`test_usage_units`). Accuracy against real invoices is not tested |
| Phase 23: Python dependency audit | **Done** | `pip-audit` on the 49 pinned packages of the API environment: no known vulnerabilities. Run again before each release |
| Phase 23: remaining security checks | Still open | Penetration test, load test, shared rate-limit store, token revocation (see `security.md`) |

## Coverage and results (measured 2026-12-21)

| Suite | Result |
| --- | --- |
| API (unit + integration) | 807 passed in 11 min 15 s; line coverage of `app` 94 % (6,722 statements, 380 missed) |
| Engine | 379 passed in 17 s; coverage 96 % |
| Web unit | 145 passed (18 files); coverage of imported files: statements 81.7 %, branches 68.0 %, functions 76.6 %, lines 83.8 % |
| End to end | 132 passed, 1 skipped (the API-down check, run by hand with `API_DOWN=1`, passed) |
| Static | `ruff check` and `ruff format --check` clean, `npm run typecheck` 0 errors, `npm run lint` clean, `npm run build` compiled |

Phase 23 baseline was 767 API, 145 web, 108 e2e tests; Phase 24 added 40 API, 24 e2e (one skipped) and no web unit tests.
Least covered API modules: `reports/xlsx.py` 82 %, `reports/collect.py` 84 %, `reports/pdf.py` 87 %, `services/account.py` 81 % (rare branches of the renderers and of storage failures), `evaluation/__main__.py` 76 % (the command-line entry). Low numbers are not all gaps: code that runs in worker processes is under-reported by the tool. Coverage of the web app counts only files that unit tests import; pages and actions are exercised by the e2e suite, which is not instrumented.

## Not tested, and risks

- Real AI quality (no provider was called; scripted answers prove handling, not usefulness).
- Mobile layouts with real data (only empty accounts were measured at 375 px: no horizontal
  overflow on nine pages), touch input, slow networks, browsers other than the one in the app.
- The browser behaviour of client components (upload progress, chart interaction, cleaning
  workspace): e2e tests post forms the way a browser without JavaScript does.
- Files at 50 MB; more than one API instance; long-running (soak) behaviour. (The first two were
  tested later: Phase 25 and [below](#the-site-the-way-vercel-runs-it).)
- Accessibility beyond labels and roles: no screen reader. (Contrast has a test
  [since 2026-12-27](#the-new-design-in-three-languages).)
- Backups, restores, migrations on production data.

## Phase 25 additions

Performance guards and equivalence tests (engine 385 tests, API unit and integration) and the benchmark scripts are described in [performance.md](performance.md). The 50 MB file and load tests listed under *Not tested* above were run there on one machine.

## Phase 26 additions

`tests/test_deployment_units.py` (production refuses an incomplete or sample configuration; JSON log format) and `scripts/smoke-test.mjs` (read-only checks of a running deployment). See [deployment.md](deployment.md).

## Phase 27 additions

Opt-in end-to-end files (they need the site in Docker, `npm run site:start`; see
[production-testing.md](production-testing.md)): `large.e2e.ts` (`E2E_LARGE=1`, a 52 MB upload) and
`recovery.e2e.ts` (`E2E_RECOVERY=1`, crashes and restarts containers and pauses the local database).
Neither needs the stand-in for Telegram, and the second has to run without it: the stand-in is lost
when the API's container restarts. Scripts in `services/api/scripts`: `security_probe.py` and `storage_backup_drill.py`, both local only.

## Phase 28 additions

`tests/integration/test_beta.py` (invitations, the maximum under simultaneous sign-ups, feedback
privacy, validation and daily limit) and `apps/web/e2e/beta.e2e.ts` (someone not invited is refused,
first-use guide, Help, feedback). Both change the local beta setting and put it back.

## Sign-in with Google and a Telegram code

Google and Telegram replaced passwords on 2026-12-24, and Telegram's own login page was replaced by
a code from our bot the same day ([auth.md](auth.md)). After the last of these changes, on the local
stack:

| Check | Result |
| --- | --- |
| API, engine | 874 and 385 passed. In the full run one API test could not start (a request to the local Supabase took over 5 seconds, once in 553); its file then passed 49 of 49 three times |
| Web unit, typecheck, lint, ruff, build | 152 passed; clean |
| End to end | 152 passed; the API-stopped check passed when run by hand |
| Security probe | 75 of 75 |
| Smoke test | 10 of 10 with the owner's Google keys and bot |
| Real Google, by hand in a browser | the owner signed in on 2026-12-24; their older password account went on, in its own language |
| Real Telegram code, by hand in a browser | the owner signed in on 2026-12-24 with a code from their own bot; a new account was opened with a name, a username and the language of the page, without an email |
| Opt-in end to end, storage drill | run before the codes: the 52 MB upload, the frozen database and the drill passed. All opt-in tests ran again after the codes, on rebuilt images: passed ([results](production-testing.md#always-on-on-one-computer-2026-12-24)) |

Real sign-ins ran on the owner's computer only, not on a public address.

How the end-to-end tests sign in:

- With a Telegram code they go the whole way (`telegram.e2e.ts`, `beta.e2e.ts`): the site, the API
  and Supabase are real, and only Telegram is replaced by a small server
  (`services/api/tests/fake_telegram_server.py`).
- Everywhere else they open the real `/auth/google` and `/auth/callback`, and only what Supabase
  stores once Google has confirmed someone is written into the local database (`e2e/support.ts`).
  This works with or without Google keys in `.env`.

Found on the way: `test_beta.py` and `test_overview.py` were not marked as needing the database, so
CI would have left them out of both of its API jobs. They are marked now.

## The site, the way Vercel runs it

On [Vercel](deployment.md#vercel-and-hosted-supabase) copies of the API come and go, share nothing,
and do nothing between requests.
[compose.vercel-way.yaml](../infrastructure/compose.vercel-way.yaml) runs the images of the site at
home like that: two processes of the API take turns request by request, a request waits for its
preview, the stand-in for Telegram brings the bot's messages to the site, and the scheduler has a
secret. Run it before a deployment. It takes the place of the site at home, so that one stops first:

```powershell
npm run site:stop
```

```powershell
$env:RATE = "100000"; docker compose -p dataanalix-site --env-file .env --env-file infrastructure/home.env -f infrastructure/compose.prod.yaml -f infrastructure/compose.rehearsal.yaml -f infrastructure/compose.vercel-way.yaml up -d --build --wait api api-b telegram turns web
```

Then `npm run test:e2e`; with `$env:E2E_LARGE = "1"` it sends the 52 MB file too. To end it, run the
same `docker compose` command with `down` in place of `up` and all that follows; `npm run site:start`
brings the site at home back.

Results of 2026-12-24, after the last change for Vercel:

| Check | Result |
| --- | --- |
| API, engine | 910 and 385 passed |
| Web unit, typecheck, lint, ruff, build | 162 passed; clean |
| End to end at home: one process, the bot asks for its messages | 155 passed, the 52 MB file among them. In the first run one test failed: it expected a refusal from before these changes, and was corrected |
| End to end, the way Vercel runs it | 155 passed, the 52 MB file among them, twice. No warning or error in the log of either process |
| The scheduler's address, the way Vercel runs it | 401 without the secret and with a wrong one, 200 with it |
| Security probe, storage drill, smoke test, the way Vercel runs it | 83 of 83; passed; 10 of 10 |
| By hand in a browser, the way Vercel runs it | A sign-in with a code from the stand-in; a file of 644 KB, sent straight to Supabase with nothing in the console; its preview and profile; the project deleted, and its file with it |
| The site at home with the owner's bot | Smoke test 10 of 10; crashes, restarts and a frozen database 6 of 6; with the API stopped every page says so |

What it cannot show, because only Vercel has it: how long a copy takes to start, whether the Python
part fits, what happens to a copy right after its answer, the limit of 4.5 MB a request, and
Vercel's own network and scheduler. The hosted Supabase project and its connection pooler are
untried as well. [The first time](deployment.md#the-first-time-pending) says what to look at.

## Files read as people write them

[What the reading understands](reading-files.md) is tested on three levels.

| Where | What |
| --- | --- |
| `analysis-engine/tests/test_reading.py`, `test_names.py`, `test_layout.py`, `test_amounts.py` | Numbers and dates of a column, column names in three alphabets, header and total rows, the money of a sale |
| `services/api/tests/test_file_reading.py`, `test_reports_reading.py` | Whole files, from bytes to the index and to a finished report |
| `analysis-engine/tests/test_across.py`; `services/api/tests/test_file_reading.py`, `test_dashboard_units.py` | Tables whose days, weeks or months stand side by side, and files by months |
| `services/api/tests/integration/test_reports_api.py`, `test_profiling_api.py`; `apps/web/e2e/reports.e2e.ts` | A file read by guess: partly verified, and verified once its owner confirms it |

Outside the repository, `C:\dev\dataanalix-lab\file-exam` holds larger checks on invented files. Each
compares the site's own code with a calculation written separately: `exam.py` (38 ways of saving one
shop's sales), `traps.py` (35 files made to mislead), `fuzz.py N SEED` (random files), `flat.py`
(shops in which nothing changes), `math.py` (the arithmetic), `letters.py` (names in three alphabets).

Results of 2026-12-25, with the last change in place:

| Check | Result |
| --- | --- |
| API, engine | 997 and 570 passed |
| Web unit, typecheck, lint, ruff | 174 passed; clean |
| End to end at home, the 52 MB file among them | 156 passed; no error in the log of the API |
| Exam, misleading files, arithmetic | 37 right, 1 without an answer, 0 wrong of 38; 0 wrong of 35; 0 wrong of 432 |
| 6,000 random files | 0 wrong; 14 without an answer; 742 right, with a request to check something |
| By hand in a browser, a made-up shop owner | Seven files, each with the right total. A cash book with a title, mixed prices and no amount column was partly verified, and verified after confirming; the PDF and the Excel file say the same |

Found on the way and corrected: a report counted the calculated column among those of the file, and a
new chart offered the sum of prices, because it started with the first column of numbers.

Not tested: a real file from a shop. Nobody's was at hand.

## Questions as a shop owner asks them

No test asks a real model. What a model may answer is played by made-up ones, the wrong answers too.

| Where | What |
| --- | --- |
| `services/api/tests/test_matching.py`, `integration/test_matching_api.py` | A name looked for in the table: in other letters, in another language, as a whole word, in another form; a pick, and all with a word |
| `services/api/tests/test_language.py` | The language of a question: typed in a hurry, on a Russian keyboard, too short to tell |
| `services/api/tests/test_analyst_units.py` | The numbers and dates of a text against the results: `8 mln`, `48,3 минг`, `12 foiz`, `24.12`, and invented ones; the date that the model is told |
| `services/api/tests/test_shop_exam.py` | The judge of [the second exam](ml-lab.md#the-exam-of-a-shop-owners-questions), on models that each do one thing wrong; nothing of its questions stands in the instructions |
| `services/api/tests/test_planner_units.py` | A comparison or a trend that forgot its date or its period, and when nothing may be taken for it |
| `analysis-engine/tests/test_analytics.py` | A date without a time is the whole day; several words inside a name; an average day, week and month |
| `analysis-engine/tests/test_verification.py` | The average counted again in another way, and each figure of it when it is wrong |
| `apps/web/tests/answer-view.test.tsx` | The average told in words, also when the model said nothing |
| `services/api/tests/test_counted.py` | [What was counted](analyst.md#what-was-counted), read from what the engine is asked: each kind of step, each condition, the columns that people ask by in three alphabets |
| `apps/web/tests/counted-line.test.tsx` | The same in words, in every language; the line above the number, in the plan, and an older answer without it |

| Run (2026-12-27) | Result |
| --- | --- |
| API, engine | 1,424 and 694 passed. One of them, eight uploads at once, failed twice when the laptop was short of memory (the connection to the storage was cut), and passed four times after that |
| Web unit, typecheck, lint, ruff | 203 passed; clean |
| End to end at home, the 52 MB file among them | 157 passed. 7 are only run on purpose: six stop the containers or the database, one needs the API to be down |
| Random tables with goods in two languages: a plan's rows against rows picked by plain code | 19,179 tables, no difference |
| Random numbers written in every way the check knows, right and wrong ones | 349,101 texts, no mistake |
| Random days in five ways of writing a cell and ten of writing a text, right and wrong ones | 255,168 texts, no mistake |
| Random files whose times carry a zone, against a count in plain Python | 807 files, [no month or day wrong](reading-files.md#how-well-it-does) |
| Averages of a day, week, month, quarter or year in random tables, with empty cells, for all rows and for each branch, against a count in plain Python | 1,049 tables, 8,868 averages, no difference |
| Random files with sales each day, at weekends, each week or month, some days typed wrong: what a report says of an average day, on both engines, against a count in plain Python | 1,715 files, no difference |
| Random texts with a word for thousand that is one too many, or that is right | 234,523 texts; only a word too many was left out |
| Random conditions on days and on numbers: the rows that the line names, read as a person reads them, against the rows that the engine takes | 167,491 tables, no difference |
| Random plans as a careless model may write them, and the line for each of them in both languages | 2.4 million plans; two mistakes found and corrected: a range with one end broke the answer, and 1e400 was shown as "NaN" |
| Two answers with what was counted, on the running site in Uzbek, with a made-up model that plans and says what a real one did | The title says "telephones", the line says that all goods were taken; there also when the text was withheld |
| An answer with an average day on the running site, with a made-up model | Told in words, also when the text was withheld; the three branches apart |

Found in an earlier run, older than these changes and fixed the same day: an account that was deleted
from three places in the same moment could end in a server error for some of them, because they waited for
each other in the database. `test_settings_api.py` now brings this about on purpose, by holding the
account until all three wait.

`apps/web/tests/forms-keep.test.tsx` sends the real forms with their real server actions to an API that
refuses, and looks at what is left in them: the file, the question, the language, the picks.

## The new design, in three languages

The redesign of 2026-12-27 changed every page, added Russian, [the desk](dashboard.md) and reports for
chosen days. What was added to the tests:

| Where | What |
| --- | --- |
| `apps/web/tests/i18n.test.ts` | The three files of words have the same keys and the same placeholders, and Russian has its three forms of the plural |
| `apps/web/tests/contrast.test.ts` | Text, marks and the colours of charts against every surface, light and dark, by the numbers of WCAG 2.2 |
| `apps/web/tests/desk.test.tsx` | The desk of the sample shop in each language, with a missing word taken for an error; days, a pressed bar, a large file that fills up, a file that cannot be shown, columns put right |
| `apps/web/tests/outcome.test.tsx` | The numbers of an answer in plain words, for one real result of every kind of calculation in each language |
| `services/api/tests/test_web_results.py` | Those real results (`apps/web/tests/results.json`) are still what the engine gives. After a change of its answers: `services/api/.venv/Scripts/python.exe services/api/scripts/export_results.py` |
| `apps/web/tests/report-days.test.tsx`, `report-preview.test.tsx` | The months of a file, own dates; the preview of a report in words |
| `services/api/tests/test_dashboard_units.py`, `integration/test_dashboard_api.py` | The rules of the desk; whole files, a press on a value, somebody else's file; a column put right once, and kept for the reports and the assistant |
| `services/api/tests/test_several_models.py` | Several models in turn: one that is busy, slow or used up |
| `services/api/tests/test_profit_questions.py` | Questions about profit and loss in three languages: a plan that took the sales is mended, others stay |
| `services/api/tests/test_average_questions.py`, `test_receipt_questions.py` | Questions about an average day, month or receipt in three languages: the mean of a row, or of the numbers of the receipts, becomes what was asked; which column holds receipts |
| `services/api/tests/test_gaps.py`, `integration/test_cleaning_api.py`, `apps/web/tests/cleaning-workspace.test.tsx` | [Empty cells](cleaning.md): what the file proves is put back exactly, what it does not prove stays empty, one press for all of it |
| `services/api/tests/test_storage_client.py` | The file storage when a connection is cut once, and when it stays away |
| `services/api/tests/test_analyst_units.py`, `test_reports_units.py` | A right number written in hundreds of ways stays right in the sentence that is shown |
| `apps/web/e2e/*` | The pages as they are now, and errors in Uzbek and Russian. A check looks at what a person sees (`seen`), because the scripts of a page carry the words of others too |

The last runs, on 2026-12-27 in the evening, on the owner's computer:

| What | Result |
| --- | --- |
| API, unit tests | 1,185 passed |
| API with the local database and file storage | 599 passed. Cleaning up after one more did not get an answer from the file storage in 20 seconds; that file of tests was run again and passed (34) |
| Engine | 807 passed |
| Web, units and components | 452 passed |
| Browser suite on the production images | 177 passed; 7 are only run on purpose. After it one condition on the cleaning page changed, covered by a component test and looked at in Edge |
| [Empty cells](cleaning.md) of a sample shop on the running site | One press put back all 23 that the file tells; the 5 branches stayed empty. The saved copy has the true total of sales |
| The path of a question without a model (`app.evaluation run`) | 184 of 186; `knowledge-040` and `safety-006` are known |
| Style, types and the production build | nothing found |
| The running site from outside (`scripts/smoke-test.mjs`) | 8 of 8 |
| Eight questions about profit and loss to the real models on the running site, in three languages | Seven answers, all with the numbers that plain code gives. One, about a percentage of profit, was refused and told what can be asked instead |
| Six questions about averages (receipt, by month, by branch, goods on a receipt, receipts a day, price by month) to the real models, in two languages | Six right answers, each checked twice |
| The old site (`npm run site:old`) on what the new one had made: 15 pages as a person with Uzbek and with Russian, the PDF and Excel of three reports | No error, after [a mend](DECISIONS.md#2026-12-27-a-new-site-one-desk-glass-russian-and-ai-switched-on) |

Looked at by eye in Edge, 1280 and 390 pixels wide, light and dark, in the three languages: every page, a
chart under the mouse, a menu, the window before something is deleted. **Not tried:** Safari, a real phone,
and a shop owner with a file of their own.

## Recommended for Phase 25 (written in Phase 24)

1. Fix nothing new: first record the real-provider baseline when funding allows (it decides
   what the AI phases should improve).
2. Add a browser-driven e2e (Playwright) for the client components and mobile, now that the server
   behaviour is covered. This needs a new dependency and your approval.
3. Put the five commands of the Static row, the unit suites and `pip-audit` into a CI file so the
   checks run without anyone remembering.
