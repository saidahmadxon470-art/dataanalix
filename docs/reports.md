# Reports (Phase 20)

A report turns the analyses of one dataset into a PDF and an Excel file, in English or Uzbek,
that a shop owner can read without a POS or ERP system: upload a CSV or XLSX of sales, choose
**New report** on the dataset, download. Code: `services/api/app/reports/`; screens:
`apps/web/src/app/(app)/reports/` and `datasets/[id]/reports/new`.

## What a report contains

Sales report (`kind = sales`): sales overview, quantity sold, sales over time (chart and table),
[an average day](#an-average-day), products, categories and stores/cities by sales (top and bottom,
with shares), data quality (duplicate rows), key findings, how the file was read, methods and checks
per section, and limitations. Excel has a Summary sheet, one sheet per section (native charts, full
tables) and a Methods sheet.
Chosen calculations (`kind = runs`) puts selected runs of the dataset's history in a report
(no findings: nothing is guessed about what they mean).

## Trust: nothing unverified reads as verified

Every section carries the status the independent verifier recorded ([verification.md](verification.md)):
Verified, Partly verified, Not independently verified, Verification failed, or not calculated.

- A section whose verification **failed** has its numbers **withheld** in the stored report, PDF,
  Excel file and anything sent to an AI provider; only the status and reason are shown.
- Key findings are written by fixed rules, only from verified or partly verified sections, and say
  so. No AI is involved.
- The check proves the arithmetic, not how the file was read. Sections that rest on a guess about the
  file are partly verified with the reason `reading`, unless the person confirmed the guess
  (`confirmed`); then the report says that they did. See [reading-files.md](reading-files.md).
- The report's overall status is the worst of its sections (`verification_status`).
- The AI summary is opt-in (`include_ai`), is always labelled as AI text and unverified, receives
  only aggregates and statuses (never rows), and is **withheld** if it mentions a number that is
  not in the results. It follows `AI_EXPLAIN_RESULTS`. Without a provider the report is complete
  without it (`ai_state` = off, unavailable, withheld, written).
- Only tested with scripted model answers; no real model has written a report.

## "Rose" and "fell"

No two weeks are alike, so comparing the first with the last always finds a change. The report
compares the later half of the weeks (months, quarters, years) with as many before them, and days by
whole weeks. It says "rose" or "fell" only when the difference is at least 5 % and chance alone would
seldom make it (once in fifty cases); otherwise it says that there is no clear change. With fewer than
five periods it says nothing about a change. A first or last period that the file covers only in part
is left out of this, and is never called the weakest. The rules are in `app/reports/change.py`.

Of 5,400 invented shops in which nothing changed, 80 (1.5 %) were told that sales rose or fell; before,
every one was.

## An average day

How much a shop sells in a day is what its owner asks first, and it needs no AI. The report says it
among the key findings ("An average day brings 278,750, over the 4 days that have sales.") and has a
section for it, so that this number has a calculation and a status of its own like every other one.
It is what the days that have sales come to on average. A day without a sale is not among them, because
the table cannot tell a closed shop from a bad day; so the report says over how many days it is. The
engine gives the average and the check counts it again ([how](analyst.md#an-average-day)).

A file with one row for each week or month does not tell days, and the average of twelve monthly
totals is not what a day brings. So the report says nothing of an average day unless at least a third
of the days come within three days of the one before them (`average_day` in `app/reports/view.py`,
which looks at the first 50). A market that opens at weekends has such days, and so has a file in
which a year was typed wrong.

## No recalculation

For each section the existing analysis history is searched for a run with the same operation,
parameters, filters, sheet and engine version on the same file. A run is reused only with a valid
verification record (same verifier and engine version, same file hash, result hash still matches,
not a transient `busy`/`timeout`). Otherwise the engine runs once and the result is verified and
recorded like any analyst answer. A stored result that was edited after verification fails the hash
check, is re-verified and is shown as failed. `content.calculation` says how many were reused.

## Sheet and columns

The sheet and the date, amount, product, category, store and quantity columns are chosen from what the
numbers show, the names and the types ([how](reading-files.md#which-column-is-the-money));
`GET /datasets/{id}/report-columns` returns them, and the form shows them and lets the user change
them. `unsure` names the columns that are only the likeliest ones. If the user did not change them the
report says the columns were guessed. An amount column that looks like a unit price is flagged. Columns
that look personal (e-mail, phone, card, name, address ...) are refused unless the user confirms
(`allow_sensitive`).

## Privacy and safety

- Reports hold aggregates only: no row of the file is stored (`content` ≤ 1 MiB, `rows`
  operations are refused) and a column that is not used is not shown.
- Excel cells are always plain strings, never formulas (no formula injection); PDF text is escaped
  and drawn with vendored Roboto fonts (Apache 2.0); file names are generated, not user text.
- Only the system role can create or update a report, and only while it is `generating`; a finished
  report is immutable. Users can read and delete their own reports (row level security on the
  workspace owner). The private `reports` bucket accepts a file only for a report being generated,
  and a file can be removed only when no report row refers to it. Deleting a report, its dataset,
  project or workspace queues the files in `file_deletions` (`bucket = 'reports'`).
- Another user gets 404 for every report route; downloads are `attachment`, `no-store`, `nosniff`.

## Limits

Generation runs inside the request (two at a time, then `report_busy` 503) with a time budget
(`REPORT_MAX_SECONDS`, 180): sections not started in time are skipped and labelled. PDF tables show
20 rows and charts 24 points; Excel holds more (50 groups, 400 periods). A failure while rendering
or storing removes the row and files; nothing half-made is left behind.

## API

| Endpoint | Purpose |
| --- | --- |
| GET `/datasets/{id}/report-columns` | the columns a sales report would use, to show or change |
| POST `/datasets/{id}/reports` | make a report (201): `kind`, `language`, `title`, `sheet`, `columns`, `run_ids`, `confirmed`, `include_ai`, `allow_sensitive` |
| GET `/reports` | history: `q`, `dataset_id`, `project_id`, `kind`, `sort`, `desc`, paging |
| GET `/reports/{id}` | the stored report plus an `outline` (findings and section names worded in its language) |
| GET `/reports/{id}/file?format=pdf\|xlsx` | the file |
| DELETE `/reports/{id}` | delete (204) |

Error codes: `report_bad_columns`, `report_no_amount_column`, `report_bad_runs`,
`report_unsupported_run`, `report_sensitive_column`, `report_not_ready`, `report_nothing_to_show`,
`report_too_large`, `report_busy`, `report_not_available`.

## Known limitations

No background jobs, scheduling or e-mailing; owner-only access (no sharing with a team); no
company logo or custom template; currency is not known (amounts are shown as in the file); data
quality is skipped for a file that has no stored profile yet; only the sales report is guided
(other kinds need chosen runs); no screen yet to pick runs for a `runs` report (API only); PDF
layout was checked by eye on generated samples, not by an automated visual test.
