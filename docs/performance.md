# Performance (Phase 25)

What was measured, what was slow, what was changed, and what was left alone on purpose.
Every number here was measured on one machine (12 CPUs, 7.7 GB RAM of which only about 0.7 GB
was free, Windows, local Supabase in Docker, one API process). Treat them as a comparison
between *before* and *after* on the same machine, not as a promise for production hardware.
No real AI provider was called; nothing was simulated as a provider result.

## Method

Profile first, change only what the profile shows, measure again, and prove that no answer changed.

| Tool | What it does |
| --- | --- |
| `services/api/benchmarks/bench_files.py` | Synthetic files (small 1,000 rows, medium 50,000, large 300,000 ≈ 13 MB, xl 985,000 ≈ 50 MiB, two XLSX). Each stage (validate, index, page, profile, summary, aggregate, trend, verify, clean) runs in its own process; seconds, CPU seconds and peak memory are reported. A child over `--max-mb` or `--timeout` is killed. |
| `services/api/benchmarks/bench_api.py` | Starts its own API (no AI provider, a temporary preview cache, a raised request limit for that server only) and a throwaway user. Measures upload, preview-ready, profile-ready, analysis and report times per file, p50/p95 latency of ten endpoints, 1/8/32 clients, a burst of 8 analyses and of 8 uploads, and server peak memory and CPU. The user is deleted afterwards. `--code <folder>` runs an older copy for a baseline. |
| `services/api/benchmarks/compare_results.py` | Writes everything the pipeline concludes about one messy file (types, profile, ten analyses with their verification, two cleaning runs and the checksum of the cleaned file). The output of the old and the new code must be byte-identical. |

```powershell
cd services/api
.venv/Scripts/python.exe benchmarks/bench_files.py --sizes small,medium,large --max-mb 1200
.venv/Scripts/python.exe benchmarks/bench_api.py --sizes small,medium,large --json after.json
.venv/Scripts/python.exe benchmarks/compare_results.py after.json   # then the same in an older copy; compare
```

## Where the time went

| Stage (300,000 rows, 13 MB) | Before | After | Cause found |
| --- | --- | --- | --- |
| Build the preview index | 4.36 s | 2.33 s | Type detection ran its checks on every cell, although most cells repeat |
| Clean (several steps) | 7.09 s | 4.78 s | One query per column to count changes and missing cells; blank test done by a function call per cell |
| Independent verification | 6.1 s | 5.7 s (verifier total in a report 11.5 s → 6.6 s) | Every cell parsed again; `is_missing` copied each string with `strip()` |
| Profile, summary, aggregate, trend | 3.8 / 1.3 / 1.4 / 1.6 s | unchanged | Already limited by reading the index; no cheap fix |

| Stage (≈ 50 MiB, 985,000 rows) | Before | After |
| --- | --- | --- |
| Validate | 1.9 s | 1.8 s |
| Index | 14.7 s | 7.2 s |
| Profile | 12.7 s | 12.1 s |
| Summary / aggregate / trend (DuckDB) | 4.8 / 4.3 / 5.3 s | 4.0 / 4.1 / 4.8 s |
| Verify | 5.3 s, 388 MB | 4.3 s, 357 MB |
| Clean | 30.6 s | 22.6 s |
| Peak memory of any stage | 388 MB | 357 MB |

Memory stays flat with file size: the index is built by streaming, analyses above 1,000,000 cells run in
DuckDB within `ANALYSIS_MEMORY_MB`, and the verifier is the largest user (about 360 MB at 50 MiB).
An earlier "xl" file of 1,140,000 rows was 57.6 MiB, above the 50 MiB upload limit; it was measured once
for information (index 16.4 s, clean 37.9 s, verify peak 425 MB) and replaced by the 985,000-row file.

Through the real API (one process, local Supabase):

| | Before | After |
| --- | --- | --- |
| Upload, small / medium / large | 0.37 / 0.46 / 2.0 s | 0.20 / 0.38 / 1.31 s |
| Preview ready (index built), small / medium / large | 0.49 / 1.98 / 12.1 s | 0.08 / 0.60 / 2.97 s |
| Report, small / medium / large | 1.41 / 7.28 / 37.2 s | 0.80 / 2.87 / 14.4 s |
| 50 MiB file: upload / preview ready / report | 5.4 / 17.1 / 61.4 s | 3.8 / 9.4 / 46.7 s |
| Server peak memory (all of the above, 8 parallel uploads) | 270 MB (50 MiB run: 554 MB) | 285 MB (50 MiB run: 423 MB) |
| Server CPU over the whole run | 126 s | 74 s |
| Endpoint p50 (`/me`, `/datasets`, `/overview`) | 11–15 ms | 7–12 ms |

Since 2026-12-26 a report also tells [an average day](reports.md#an-average-day): one more calculation with its check,
1.8 s for 300,000 rows (15 MB) and 6 to 7 s for the 50 MiB file, measured in one process of its own.

The two runs of each pair come from separate processes on a busy machine; differences of about 10 % are noise.
The large improvements (index, clean, report, preview-ready) are far outside that.

## What was changed

1. **Type detection remembers values** (`analysis-engine/.../values.py`): a value already seen cannot change the
   detected type, so it is skipped; once no type is possible nothing more is checked. Index of 300,000 rows 4.4 → 2.3 s.
2. **Cleaning counts in one pass** (`app/cleaning/engine.py`): changed cells and rows, and missing cells before and after,
   come from one scan each instead of one query per column; the blank test is decided in SQL for ordinary
   characters and by the Python rule only for the rare cell that starts with something unusual.
3. **A database session opens in one round trip** (`app/db/database.py`): `begin; set local role …; set local
   request.jwt.claims …` is a single statement. The claims text is built from a `UUID` (it cannot contain a quote).
   Session cost 7.2 → 2.1 ms. Every request pays this, so every endpoint is faster. Row-level security is unchanged:
   the isolation and security suites pass, and `tests/integration/test_performance_api.py` shows one reused
   connection serving user A, user B and the API's own login in turn without leaking role or claims.
4. **The verifier reads each distinct cell once** (`verification/recompute.py`) and **`is_missing` does not copy**
   (`analytics/loading.py`). Still independent: the calculations are untouched, only the parsing is shared.
5. **Resource limits are settings** (`app/config.py`, `.env.example`): `ANALYSIS_PARALLEL`, `VERIFICATION_PARALLEL`,
   `REPORT_PARALLEL`, `CLEANING_PARALLEL`, `UPLOAD_PARALLEL`, `PREVIEW_WORKERS` (defaults are the previous constants: 2, 2, 2, 2, 4, 2).
   Each heavy job can use hundreds of MB, so size them to the server's memory.

Answers did not change: `compare_results.py` gives the same 22,489-byte, SHA-256 `5df0a409…` output before and
after, and the 385 engine tests (6 new equivalence tests, including a comparison against a copy of the old detector and
a check of `is_missing` against `strip()` for every Unicode character) pass.

## Findings with no change made

- **Database.** With 20 users × 50 projects × 500 datasets × 5,000 runs (10,000 datasets, 100,000 runs, seeded in a
  rolled-back transaction) every list and overview query under row-level security took 22 ms or less. Policies already use
  `(select auth.uid())`. No index was added. A round trip costs 0.9 ms (simple) to 2.3–3 ms (parameterised); a prepared-statement
  cache would take it to 0.6 ms but breaks behind a transaction-mode pooler, so it is LATER and flag-gated.
- **Statement budget.** Every list endpoint now sends exactly three statements (open, read, commit); a test fails if one gets another.
- **Frontend** (production build, built-in browser, empty account): full page 84–118 KB raw (24–28 KB transferred), first byte 55–86 ms,
  first paint 140–230 ms, 12 shared JavaScript files ≈ 507 KB decoded, server render 50–220 ms. The 696 KB chart library loads
  only on the two chart pages. No bottleneck was proven, so nothing was changed. All 14 message namespaces (≈ 40 KB raw, 13.7 KB gzipped)
  are in every full page; splitting them per route would save little because it matters only on a hard navigation (LATER).
- **Sorting a 300,000-row preview** takes ≈ 190 ms and a 985,000-row one ≈ 590 ms (SQLite sorts without an index). Acceptable; LATER.
- **XLSX** index of 50,000 rows takes 5.7 s, about seven times the CSV, because `openpyxl` is pure Python. A native reader (`lxml`) would
  help but adds a native dependency: rejected.
- **Concurrency** (one process, GIL-bound): 1 client 61 req/s, 8 clients 107, 32 clients 98–144 with no errors; p95 at 32 clients 420–510 ms.
  A burst of 8 analyses gives 2 results and 6 `503 analysis_busy`; a burst of 8 large uploads gave 4 results and 4 `503` — by design, these are the limits. (Since 2026-12-24 uploads wait for their turn up to half a minute, because the file has been sent already.)
  The 429 seen in an early run was the plan limit of a free user (25 MiB per file), not a performance limit.

## The profile is made by itself

A file's profile (types, empty cells, repeated rows, the least and the most of each column) used to be made
only when its page about quality was opened. Until then a report left out repeated rows, its form offered no
months, and the assistant was not told the dates and the amounts of the table. Found by a test on 2026-12-27
and changed:

- once [the desk](dashboard.md) of a file is complete, its profile is made in the background, on a server
  that goes on working after its answer (not on Vercel);
- a report or a question that needs it earlier makes it then, and waits 15 seconds at most. A file of
  300,000 rows took 3.8 seconds and one of 985,000 rows 12. What is not ready by then is left out;
- the first and the last day of a file are read straight from its index, so the months of a report are
  there at once.

## AI (no provider was called)

An answered question costs two model calls (plan, then explanation); confirming a plan costs one; a clarification costs one. Prompt sizes
(characters): 6 columns plan 4,359 and explanation 2,905; 30 columns 8,401; 100 columns 20,123. The default `AI_MAX_INPUT_CHARS` is 20,000, so a
dataset of about 100 columns is refused with `ai_input_too_large` **before** any provider call (raise the setting, up to 200,000, to allow it).
The prompt order is already cache-friendly (static system text first). Compact JSON would save about 12 %, but its effect on answer quality cannot
be tested without a real provider, so it was not applied; this and any further token work belongs to the future Intelligence Optimization System,
which is a separate roadmap extension and was not started. Tests pin the call count (two) and a prompt budget.

The instructions have grown since, because they tell how the owner of a shop asks (other names for goods, days
counted from today, an average day). Measured again on 2026-12-26 with a table of numbers, dates and text whose
profile is ready: 6 columns plan 7,020 and explanation 3,054 characters; 30 columns 10,800; 100 columns 21,785.
With the default setting the widest table that can be asked about has about 88 columns (it was 99).

## Reading files the way people write them (2026-12-25)

Making an index now also looks for titles, totals, and loosely written money and dates
([reading-files.md](reading-files.md)). The old and the new code took turns on the same machine, less
busy than in Phase 25, so these times compare only with each other:

| Index of | Before | After |
| --- | --- | --- |
| 300,000 rows, 13 MB | 1.56 and 1.43 s, 67 MB of memory | 1.40 and 1.38 s, 70 MB |
| 985,000 rows, 50 MB | 4.99 and 4.84 s | 4.55 and 4.60 s |
| 50,000 rows of Excel | 3.58 and 3.57 s | 3.59 and 3.59 s |

What costs more is a file that has to be rewritten into the standard form, 300,000 rows each: dates like
`24/12/2026` 2.8 s, a total's word on every row 3.0 s, 3,000 subtotals 3.2 s, two columns of `52 000,00`
5.7 s. Such files used to be quick because they were not understood.

## Limits that apply

| Setting | Default | Meaning |
| --- | --- | --- |
| `MAX_UPLOAD_MB` | 50 | file size ceiling (the bucket also refuses more) |
| `ANALYSIS_MEMORY_MB` / `ANALYSIS_MAX_SECONDS` | 384 / 60 | one analysis |
| `VERIFICATION_MAX_CELLS` | 3,000,000 | above this a result stays `unverified` |
| `REPORT_MAX_SECONDS` | 180 | one report |
| `ANALYSIS_PARALLEL`, `VERIFICATION_PARALLEL`, `REPORT_PARALLEL`, `CLEANING_PARALLEL` | 2 each | heavy jobs at once per process |
| `UPLOAD_PARALLEL`, `PREVIEW_WORKERS` | 4, 2 | uploads being checked (more wait up to half a minute), indexes being built |
| `PREVIEW_WAIT_SECONDS` | 0 | how long a request waits for its index (a question at least 25 s); above 0 where nothing runs between requests ([Vercel](deployment.md#the-settings-on-vercel)) |
| `PREVIEW_CACHE_MB` | 1024 | preview indexes kept on disk |
| `DATABASE_POOL_SIZE` | 10 | connections per process |
| `API_REQUESTS_PER_MINUTE` | 600 | per user, per process, in memory |

## Tests added

- `analysis-engine/tests/test_performance_equivalence.py`: detector and `is_missing` and verifier cell memo against the plain way.
- `services/api/tests/test_performance_units.py`: the SQL blank test equals the Python one for every character, the opening statement is a UUID-only constant shape,
  limits are settings, a 20,000-row index stays under 20 MB and 25 s (a guard about 25 times looser than measured).
- `services/api/tests/integration/test_performance_api.py`: no role or claim leaks on a reused connection, row isolation on a reused connection,
  three statements per list endpoint, two model calls and a prompt budget.

## Not measured

A real AI provider (latency, tokens, cost); more than one API process or a shared rate-limit store; production hardware, network or a CDN;
a 50 MiB XLSX; browser Lighthouse scores or long sessions; soak behaviour over hours; a very wide table (above about 100 columns) through the analyst.
