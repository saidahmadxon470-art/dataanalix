# Reports (Phase 20)

A report turns the analyses of one dataset into a PDF and an Excel file, in Uzbek, Russian or
English, that a shop owner can read without a POS or ERP system: upload a CSV or XLSX of sales, press
**Report** on the home page or **New report** under Reports, download. Code: `services/api/app/reports/`; screens:
`apps/web/src/app/(app)/reports/` and `datasets/[id]/reports/new`.

## What a report contains

Sales report (`kind = sales`), in the order in which an owner reads it: the main figures (all sales,
[the time before](#chosen-days-and-the-time-before), an average sale, [an average
day](#an-average-day)); at most six findings in plain sentences, and the rest of them under a fold;
sales over time (chart and table), products, categories and stores by sales (the best and the weakest,
with shares); then what is asked for less often: the quantity sold, repeated rows. How the file was
read, how everything was calculated and checked, and what to keep in mind come last. Excel has a sheet
"In short", one sheet per section (native charts, full tables) and a sheet "How calculated".
Chosen calculations (`kind = runs`) puts selected runs of the dataset's history in a report
(no findings: nothing is guessed about what they mean).

## Trust: nothing unverified reads as verified

Every section carries the status the independent verifier recorded ([verification.md](verification.md)):
Checked, Partly checked, Not checked, Did not pass the check, or not calculated.

- A section whose verification **failed** has its numbers **withheld** in the stored report, PDF,
  Excel file and anything sent to an AI provider; only the status and reason are shown.
- Findings are written by fixed rules, only from checked or partly checked sections, and say
  so when a section is only partly checked. No AI is involved.
- The check proves the arithmetic, not how the file was read. Sections that rest on a guess about the
  file are partly checked with the reason `reading`, unless the person confirmed the guess
  (`confirmed`); then the report says that they did. See [reading-files.md](reading-files.md).
- The report's overall status is the worst of its sections (`verification_status`).
- The AI summary is opt-in (`include_ai`), is always labelled as AI text and unverified, receives
  only aggregates and statuses (never rows), and is **withheld** if it mentions a number that is
  not in the results. It follows `AI_EXPLAIN_RESULTS`. Without a provider the report is complete
  without it (`ai_state` = off, unavailable, withheld, written).
- Only tested with scripted model answers; no real model has written a report.

## Chosen days and the time before

A report is about the whole file or about chosen days (`first` and `last`, both or neither). The form
offers the months of the file, its last 7 and 30 days, and own dates; the home page passes on the days
that it shows. Only the sales of those days are looked at, in every section.

Beside them stands the time before, as a section of its own (`before`), calculated and checked like the
others:

- a whole month is compared with the month before it, although February is shorter than January;
- other days are compared with as many days before them;
- nothing is compared when the file does not have all of the time before. A part of a month is always
  less than a month, and "sales grew by 400 %" would be the file's edge, not the shop. A few days at the
  edge may have no sales (one in fifteen): a month that begins on a day off is still that month.

Days that the file does not have are refused (`report_no_rows`), and so are days for a file without a
date column (`report_no_dates`). The stored report keeps the days it is about (`content.days`). The
rules are `covered` and `time_before` in `app/reports/collect.py`.

A file kept by months has one date for each, and that date stands for the whole month: June is compared with
May, and the chart goes by months, however short the time is. If the file was sent before June ended, June is
a part of a month like any other.

## Why the sales changed

A sales report has the desk's [explanation](dashboard.md#why-it-changed) after the key findings: on the page, in
the PDF and on a sheet of its own in Excel (`reports/why.py`). The numbers are asked and checked as on the desk,
for the report's days; a month is set beside the month before it. A report of a whole file compares its last whole
month with the month before, or its last weeks where the file has no two such months. The title and the first line
say which. At its top, a sentence or two say what moved the sales most: the number of purchases or their
size (one is named alone when it is at least 60% of the change), and the good with the largest share. A fixed rule
writes them, from the numbers below; no AI takes part.

It has the owner's notes about days, lists goods, kinds and branches, and names no seller or
customer. It is not sent to the AI summary.

It is in the report only when the independent verifier agreed with every answer behind it. When one could not be
made or checked, a line under "limitations" says that it was left out. When the file has no time before to
compare with, nothing is said.

## "Growing" and "falling"

No two weeks are alike, so comparing the first with the last always finds a change. The report
compares the later half of the weeks (months, quarters, years) with as many before them, and days by
whole weeks. It says that sales grow or fall only when the difference is at least 5 % and chance alone would
seldom make it (once in fifty cases); otherwise it says that there is no clear change. With fewer than
five periods it says nothing about a change. A first or last period that the file covers only in part
is left out of this, and is never called the weakest; only then does the report say that the first or the
last one is not complete. The rules are in `app/reports/change.py`.

Of 5,400 invented shops in which nothing changed, 80 (1.5 %) were told that sales rose or fell; before,
every one was.

## An average day

How much a shop sells in a day is what its owner asks first, and it needs no AI. The report says it
among the findings ("A day brings 278,750 on average. Days that have sales: 4.") and has a
section for it, so that this number has a calculation and a status of its own like every other one.
It is what the days that have sales come to on average. A day without a sale is not among them, because
the table cannot tell a closed shop from a bad day; so the report says over how many days it is. The
engine gives the average and the check counts it again ([how](analyst.md#an-average-day)).

A file with one row for each week or month does not tell days, and the average of twelve monthly
totals is not what a day brings. So the report says nothing of an average day unless at least a third
of the days come within three days of the one before them (`average_day` in `app/reports/view.py`,
which looks at the first 50). A market that opens at weekends has such days, and so has a file in
which a year was typed wrong.

Where the days of the file [stood side by side](reading-files.md#days-side-by-side), the report tells the sum
of the sales and not how many there were: a row is then what came of one good on one day.

## No recalculation

For each section the existing analysis history is searched for a run with the same operation,
parameters, filters, sheet and version on the same file. The version is that of the engine and of
[the rules that the file was read by](reading-files.md#code). A run is reused only with a valid
verification record (same verifier, same version, same file hash, result hash still matches,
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
| GET `/datasets/{id}/report-columns` | the columns a sales report would use, to show or change, and the first and last day of the file |
| POST `/datasets/{id}/reports` | make a report (201): `kind`, `language`, `title`, `sheet`, `columns`, `first` and `last`, `run_ids`, `confirmed`, `include_ai`, `allow_sensitive` |
| GET `/reports` | history: `q`, `dataset_id`, `project_id`, `kind`, `sort`, `desc`, paging |
| GET `/reports/{id}` | the stored report plus an `outline` (days, figures, findings and section names worded in its language) |
| GET `/reports/{id}/file?format=pdf\|xlsx` | the file |
| DELETE `/reports/{id}` | delete (204) |

Error codes: `report_bad_columns`, `report_no_amount_column`, `report_bad_runs`,
`report_unsupported_run`, `report_no_dates`, `report_no_rows`, `report_sensitive_column`, `report_not_ready`, `report_nothing_to_show`,
`report_too_large`, `report_busy`, `report_not_available`.

## Known limitations

No background jobs, scheduling or e-mailing; owner-only access (no sharing with a team); no
company logo or custom template; currency is not known (amounts are shown as in the file); data
quality is left out for a very large file whose [profile](performance.md#the-profile-is-made-by-itself)
is not ready within 15 seconds; only the sales report is guided (other kinds need chosen runs); no
screen yet to pick runs for a `runs` report (API only); PDF layout was checked by eye on generated
samples, not by an automated visual test.
