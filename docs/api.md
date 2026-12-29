# API

Base path `/api/v1`. Outside production: schema at `/openapi.json`, docs at `/docs`.
TypeScript types: `@dataanalix/shared-types`.

## Authentication

Every endpoint except health and the two for a Telegram code needs
`Authorization: Bearer <Supabase access token>`.

## Endpoints

| Method and path | Result |
| --- | --- |
| GET `/health` | liveness |
| GET `/health/ready` | database reachable, else 503 |
| POST `/auth/telegram/start` | `{secret, locale}`: the bot, its link for this browser and the link as a QR code (`{size, path}`). 404 without a bot token, 503 while Telegram does not answer |
| POST `/auth/telegram/code` | `{secret, code}`: a one-time grant for Supabase Auth (`code_wrong` 422, `code_expired` 409). See [auth.md](auth.md#signing-in-with-a-telegram-code) |
| (every other route) | needs a token; at most `API_REQUESTS_PER_MINUTE` (default 600) calls per user per minute, then `429 rate_limited` with `Retry-After`; every answer carries `nosniff`, `X-Frame-Options: DENY`, `Cache-Control: no-store` and a `default-src 'none'` policy. See [security.md](security.md) |
| GET, PATCH `/me` | the signed-in user's profile; `full_name`, `locale` (`uz`, `ru`, `en`), `theme` (`system`, `light`, `dark`), `notify_product` and `notify_usage` (booleans) can change; anything else is refused |
| GET, PUT, DELETE `/me/avatar` | the caller's picture: raw PNG, JPEG or WebP body up to 1 MB (`avatar_too_large` 413, `avatar_type` 415, `avatar_empty` 422) |
| GET, POST `/me/events` | recent security events of the caller; POST accepts only `other_sessions_signed_out` |
| POST `/me/deletion` | `{confirmation}`, the account's email or `DELETE` when it has none: irreversibly deletes the account and its data and files (`confirm_mismatch` 422, `deletion_incomplete` 503, retry). See [settings.md](settings.md) |
| POST `/conversations/{id}/plans/{message_id}/run` | runs a plan that waited for confirmation; `{picks}` if it asked which name was meant (see [analyst.md](analyst.md#confirmation)) |
| POST `/conversations`, POST `/conversations/{id}/messages`, GET `/conversations`, GET and DELETE `/conversations/{id}` | the AI analyst (see [analyst.md](analyst.md)) |
| GET `/ai/status` | whether an AI provider is configured; provider and model name only, never a key |
| POST `/ai/check` | one real call to the provider with a fixed request that contains no user data; body `{workspace_id}` (must be the caller's); recorded in `usage_events`. Errors: `ai_*` codes, below |
| GET `/overview` | how many workspaces, projects, datasets, analysis runs and charts the user has |
| GET `/projects`, `/datasets`, `/analysis-runs`, `/charts` | searchable lists across all of the user's workspaces (below) |
| GET `/activity` | recent uploads, cleanings, analyses, charts and new projects; `project_id` narrows it |
| GET `/datasets/{id}/impact` | what deleting the dataset removes besides itself |
| POST, GET `/workspaces` | create, list |
| GET, PATCH, DELETE `/workspaces/{id}` | one workspace |
| POST, GET `/workspaces/{id}/projects` | create, list |
| GET, PATCH, DELETE `/projects/{id}` | one project |
| POST, GET `/projects/{id}/datasets` | create metadata, list |
| GET `/uploads/limits` | `{"max_bytes": 52428800, "formats": ["csv", "xlsx"]}` |
| POST `/projects/{id}/uploads` | `{filename, size_bytes, content_type}`: says where to send that file (201, [below](#uploading)) |
| POST `/datasets/{id}/upload` | the file has been sent: checks it and returns the dataset, or refuses it and removes it. 409 when nothing is waiting to be finished |
| DELETE `/datasets/{id}/upload` | gives up an upload that is not finished (204); 404 for a dataset that is ready |
| GET `/datasets/{id}/file` | the original file, unchanged |
| GET `/datasets/{id}/preview` | one page of rows, with columns and detected types |
| GET `/datasets/{id}/profile` | missing values, duplicates, column statistics, quality findings |
| POST `/datasets/{id}/cleaning/preview` | what cleaning steps would change; saves nothing |
| POST `/datasets/{id}/cleaning` | apply previewed steps: a new dataset (201) |
| POST `/combinations/preview` | what several files would be as one; saves nothing |
| POST `/combinations` | make them into a new dataset (201) |
| PUT `/datasets/{id}/day-notes` | what the owner knows of certain days |
| GET `/datasets/{id}/versions` | cleaned datasets made from this one |
| POST `/datasets/{id}/analysis` | calculate one analysis operation |
| GET, PATCH, DELETE `/datasets/{id}` | one dataset |
| POST `/datasets/{id}/charts/data` | the values of a chart; saves nothing |
| POST, GET `/datasets/{id}/charts` | save a chart (201), list a dataset's charts |
| GET `/charts` | all of the user's charts |
| GET, PATCH, DELETE `/charts/{id}` | one saved chart |
| GET `/datasets/{id}/report-columns`, POST `/datasets/{id}/reports` | columns a sales report would use; make a report (201) |
| GET `/reports`, GET `/reports/{id}`, GET `/reports/{id}/file`, DELETE `/reports/{id}` | report history, one report, its PDF/Excel file, delete. See [reports.md](reports.md) |
| GET `/datasets/{id}/analysis-runs` | history |
| GET `/analysis-runs/{id}` | one run |
| POST `/analysis-runs/{id}/verify` | check a run again from the file and record it (201) |
| GET `/analysis-runs/{id}/verifications` | a run's verifications, newest first |

Lists take `limit` (1-100, default 20) and `offset`, newest first, and return
`{"items": [], "limit": 20, "offset": 0}`. Create returns 201, delete 204.

### Searching, filtering and sorting

`/projects`, `/datasets`, `/analysis-runs` and `/charts` (and the same lists under a
workspace, project or dataset) also return `total`, the number of rows that match in all, and
accept `q` (at most 100 characters; a plain phrase, so `%` and `_` match themselves),
`sort` and `desc`. Anything else is 422. Another user's id used as a filter is 404.

| List | `sort` | Filters | Items also carry |
|---|---|---|---|
| projects | `activity` (default), `name`, `created` | `q` in name and description | `datasets`, `charts`, `analyses` (without cleaning), `runs` (every record) and `last_activity_at` |
| datasets | `created` (default), `name`, `size` | `q` in name and file name; `status`; `kind=original\|cleaned` | `project_name`, `parent_name`, `versions`, `charts`, `analyses` |
| analysis-runs | `created` (default), `operation` | `q` in operation, dataset and project; `outcome=succeeded\|failed\|unfinished`; `operation`; `dataset_id`; `project_id`; `since`, `until` (dates) | `dataset_name`, `project_name`, `rows_used`; never the result, which is opened with `GET /analysis-runs/{id}` |
| charts | `updated` (default), `created`, `name` | `q` in chart, dataset and project; `type`; `dataset_id`; `project_id` | `dataset_name`, `dataset_status`, `project_id`, `project_name` |

`unfinished` is a run that is queued or running. A run is shown as succeeded only when it
is; a failed run has no result.

## Errors

```json
{ "error": { "code": "not_found", "message": "Resource not found." } }
```

401 `unauthorized`, 404 `not_found` (also for other users' records), 409 `conflict`,
422 `validation_error` or `invalid_value`, 503 `service_unavailable`.
Unknown request fields are refused.

## Uploading

The file does not pass through the API:

1. `POST /projects/{id}/uploads` with the name, size and type of the file. What can be refused without
   the file is refused here. The answer is `{dataset_id, path, content_type}`.
2. `PUT` the file to `path` under the address of the Supabase project, with that `Content-Type` and no
   token. The address takes this one file, of exactly the announced size, for two hours. After a cut
   connection the same `PUT` may be repeated; `KeyAlreadyExists` then means that the file had arrived.
3. `POST /datasets/{dataset_id}/upload`. The API reads the file from Storage and checks it. A file that
   is refused leaves nothing behind.

`DELETE /datasets/{dataset_id}/upload` gives up between the steps. An upload that was simply abandoned
counts against the quota until its owner starts another one more than three hours later, which removes
it.

| Code | Status | Meaning |
| --- | --- | --- |
| `unsupported_type` | 415 | not `.csv`/`.xlsx`, or the content type contradicts it |
| `file_too_large` | 413 | over `MAX_UPLOAD_MB` (at most 50). A larger CSV file, up to 100 MB, is sent gzipped: the size that counts is then that of the gzip |
| `quota_exceeded` | 409 | over `USER_STORAGE_QUOTA_MB` (default 500) |
| `empty_file`, `not_utf8`, `malformed_csv`, `too_many_columns` | 422 | CSV checks; UTF-8 or Windows-1251 only, at most 1,000 columns, no row longer than the header |
| `invalid_xlsx`, `protected_workbook`, `unsafe_workbook`, `archive_too_large` | 422 | damaged, encrypted or `.xls`, macros or embedded objects, expands too far |
| `upload_busy` | 503 | `UPLOAD_PARALLEL` files (default 4) are being checked, and no turn came within half a minute |

The web app offers the same three steps under `/api/uploads/{projectId}` and
`/api/datasets/{id}/upload` (session cookie), and downloads through `GET /api/datasets/{id}/file`, so
the token stays on the Next.js server. There is no malware scan. Originals are stored as sent, so a CSV cell that
starts with `=` stays that way: anything that later exports data for spreadsheets must escape it.

## Preview

`GET /datasets/{id}/preview?page=1&limit=50&search=&sort=&order=asc&sheet=0`

`limit` is 1-200 (fewer are returned for very wide files), `search` at most 200 characters,
`sort` a column position from 0. Search ignores case and looks in every column. Empty cells sort
last. Dataset metadata (name, format, size, dates, counts) comes from `GET /datasets/{id}`.

```json
{
  "status": "ready", "sheets": [""], "sheet": 0, "best": 0,
  "columns": [{ "name": "sales", "type": "integer" }], "made": null, "amount": 0,
  "notes": [{ "code": "number", "sure": true, "column": 0, "written": "52.000", "read": "52000" }],
  "rows": [{ "n": 1, "values": ["52000"] }],
  "total_rows": 1, "matched_rows": 1, "page": 1, "limit": 50
}
```

`notes` say [how the sheet was read](reading-files.md): money and dates in the standard form, titles
and totals left out, sheets joined. `sure` is false where the file allows another reading. `made` is
the position of a column that was calculated and is not in the file, `amount` that of the column with
the money of sales, if there is one. `n` counts the lines below the column names in the file, so it
skips what was left out. `best` is the sheet that the desk and a report are made from.

The first request for a file waits up to `PREVIEW_WAIT_SECONDS` (default 0) for it to be read, then
answers `{"status": "preparing"}`; ask again. A question to the analyst waits up to 25 seconds.
`{"status": "failed", "error_code": "..."}` uses the upload codes, or `unavailable` (storage;
asking again retries) or `failed`. A value is text as in the file, or the same number or date in the
standard form (`52 000,00 so'm` becomes `52000,00`, `4/12/26` becomes `04.12.2026`); `""` is an empty
field, and `null` stands where the line or sheet has nothing. Types: `text`, `integer`, `decimal`,
`date`, `datetime`, `boolean`, `empty`; a column has a type only if every filled cell fits it. Numbers
with leading zeros stay text. Excel formulas are not evaluated: the value Excel saved is shown.

The web app uses `GET /api/datasets/{id}/preview` with the same parameters.

## Profile

`GET /datasets/{id}/profile` answers like the preview: `preparing` (ask again), `failed` with an
`error_code`, or `ready` with one entry in `sheets` per sheet. It is computed on first request,
stored, and not computed again unless the rules change.

Rules, so that nothing is called wrong without a stated reason:

| Term | Rule |
|---|---|
| missing | no cell at all, an empty field, or only spaces |
| duplicate row | every cell equals an earlier row's (no cell and empty field are equal). `key_column` is a column that numbers the rows, or `null`: then equal rows may simply be equal sales, and no copies |
| `high_missing` | 20% or more of a column is missing |
| `read_as`, `mixed_type` | a text column where at least 90% of filled cells (stand-ins aside) are numbers or dates; statistics use those and say how many were left out |
| `invalid_date` | written like a date that does not exist, e.g. `2026-02-30` |
| `outlier` | more than 3 x the interquartile range below the first or above the third quartile |
| `placeholder` | `na`, `n/a`, `null`, `none`, `nan`, `-`, `--`, `?` or an Excel error such as `#DIV/0!` |
| `inconsistent_spelling` | differs from a more common value only in capitals or spacing; not checked above 100,000 different values |
| `stddev` | sample standard deviation (n - 1) |

A calculated column (`made`) has statistics like the others. The web app uses
`GET /api/datasets/{id}/profile`.

## Cleaning

Both calls take `{"sheet": 0, "steps": [...]}`, up to 20 steps, run in order. A preview may have none:
it then only tells the empty cells. A `column` is its
position from 0; an empty `columns` means all, where allowed.

| `op` | Fields | Rule |
|---|---|---|
| `trim` | `columns`, `collapse_spaces` | spaces at the ends; with `collapse_spaces`, runs inside too |
| `case` | `columns`, `mode` (`lower`, `upper`, `title`) | text columns only |
| `blank_placeholders` | `columns` | the stand-ins listed under Profile become empty |
| `convert` | `column`, `to` (`integer`, `decimal`, `date`, `boolean`), `invalid` (`keep`, `empty`, `drop`) | ambiguous values (`03/04/2026`, `1,200`) and numbers with leading zeros are not converted |
| `fill` | `column`, `method`, `value`, `of` | missing cells. `value`: must fit the column's type; `mean`, `median`: number columns; `frequent`, `previous`: the most frequent value, the one above; with one column in `of`: `same` (the only value its name ever has), `typical` (the usual one); with two number columns: `product`, `quotient` |
| `drop_missing` | `columns` | rows missing any of them |
| `drop_duplicates` | | keeps the first of identical rows |

`preview` answers `preparing` (ask again), `failed` with `error_code` and `failed_step` (from 0),
or `ready` with a `summary` (row and cell counts, per step and per column, up to 20 changed and 10
removed examples) and a `token`. `gaps` are the columns that still have empty cells, each with the step that
[the file itself proves](cleaning.md), or null. `formula_cells` counts saved text that a spreadsheet might run as a
formula (warning `formula_text`); it is reported, not rewritten.

Applying takes the same body plus that `token` and a `name`. The token ties the confirmation to
the file and steps shown; anything else answers 409 `clean_stale`. The result is a new CSV dataset
(UTF-8 with a byte order mark, the original's delimiter) whose `parent_id` is the source. Rows in
which nothing is left are not saved. Refused with `clean_no_change`, `clean_empty_result` or
`clean_too_large`. A successful or failed save is recorded as an `analysis_runs` row with
`operation = "clean"`; previews are not recorded.

The web app uses `POST /api/datasets/{id}/cleaning/preview` and `POST /api/datasets/{id}/cleaning`
(same-origin only).

## Combining files

What it does and how it chooses: [combining](combining.md). Both calls take the same body:

```json
{ "datasets": ["…", "…"], "mode": "stack", "by_meaning": true, "once": null, "source_column": "Fayl" }
{ "datasets": ["…", "…"], "mode": "lookup", "order": [1, 0], "keys": [2, 0], "add": [1] }
```

`datasets` are 2 to 12 files of the person; the rest may be left out, and the site chooses. `once` says whether
rows that are in two files are kept once. `order` says which file has the sales (its place in `datasets`) and
which is the list, `keys` the column of each that ties them (needs `order`), `add` the columns of the list to add.

A preview answers `preparing` (ask again), `failed` with an `error_code`, or `ready` with a `summary`: the parts,
the columns and how each was matched, repeated rows, names found, missing and unclear, and a few example rows.
Saving needs `mode` and a `name`, and answers with the `dataset`, whose `combined_from` lists what it was made
from. Refused with `combine_empty`, `combine_bad_column`, `combine_two_files`, `combine_nothing_common`,
`combine_too_wide`, `combine_too_large`, `combine_not_ready` or `combine_busy`.

The web app uses `POST /api/combinations/preview`, `POST /api/combinations` and
`PUT /api/datasets/{id}/day-notes` (same-origin only).

## Web: GET /api/health

Served by Next.js on port 3000. Liveness of the web server only.

## Analysis

`POST /datasets/{id}/analysis` calculates one operation from the dataset's own file. A cleaned
version is a dataset of its own, so asking it analyses the cleaned data. Nothing is changed.

```json
{
  "operation": "aggregate",
  "sheet": 0,
  "filters": [{ "column": 2, "op": "gte", "value": "2026-01-01" }],
  "group_by": [0],
  "measures": [{ "fn": "sum", "column": 1 }],
  "sort_by": 0
}
```

A column is its position from 0. There is no field for SQL, code or expressions; unknown fields
and operations are refused with 422.

### Operations

| `operation` | Settings | Result |
|---|---|---|
| `summary` | `columns` (1-20) | per column: count, missing, invalid, unique; numbers: sum, mean, median, min, max, variance, std_dev, q1, q3; dates: range; text: most frequent |
| `frequency` | `column`, `limit` | values with counts and percentages, and how many are in the rest |
| `aggregate` | `group_by` (0-3, a column or `{column, period}`), `measures` (1-8), `sort_by`, `order`, `limit` | groups and totals; shares of the total for count and sum; `averages` when one of the groups is a day, week, month, quarter or year, with `averages_count` (how many other groups there are) and, when an order was asked for, `averages_order` |
| `ratio` | `numerator`, `denominator` (measures), `group_by` (a column, `{column, period}`, or a list of up to 3), `order` (by the ratio), `limit` | overall and per group, with `group_count`. Of a list, the `key` of a group is a list too |
| `ranking` | `category`, `measure`, `n` | top and bottom categories, with shares |
| `compare` | `column`, `first`, `second`, `measure`, `period` | two categories, or two periods: difference, percent change, ratio |
| `rows` | `columns`, `sort`, `limit` (up to 200) | filtered and sorted rows |
| `trend` | `column` (date), `period`, `measure` | every period from first to last, with change and percent change; `averages` |
| `outliers` | `column`, `method` (`iqr`, `mad`), `threshold` | bounds, count, percent, up to 20 examples |
| `distribution` | `column`, `bins` | histogram, quantiles, mean, standard deviation, skewness |
| `correlation` | `columns` (2-20), `method` (`pearson`, `spearman`) | every pair, with the number of rows used |
| `crosstab` | `rows`, `columns` (up to 50 values each) | counts, row percentages, Cramér's V |

A measure is `{"fn", "column"}` with `fn` one of `count`, `unique`, `sum`, `mean`, `median`,
`min`, `max`, `variance`, `std_dev`. `count` without a column counts rows. Filters (up to 10,
all must hold) use `eq`, `ne`, `in`, `contains`, `gt`, `gte`, `lt`, `lte`, `between`,
`is_missing`, `not_missing`; `value` is text (a list for `in` and `between`; for `contains` a word, or a
list: any of them). In a text column `eq`, `ne` and `in` compare letter by letter; `contains` does not
mind capital letters. In a column of dates with times a value without a time is the whole day: `between`
2026-10-01 and 2026-10-31 has every sale of the 31st in it, and `gt` 2026-10-31 begins with 1 November.

### Calculation rules

| Matter | Rule |
|---|---|
| missing | empty or only spaces; left out and counted (`missing_excluded`). A missing category is its own group, `null` |
| text used as numbers or dates | at least 90% of filled cells must be readable, else `analysis_wrong_type`; the rest are left out (`invalid_excluded`). Numbers with leading zeros are codes, not numbers |
| numbers | 64-bit floating point, results rounded to 12 significant digits; `precision_limited` above 2^53; beyond 1e150 a value is left out as unreadable |
| sum of nothing | `null`, not 0 (in `trend`, a period with no rows at all counts and sums as 0) |
| average day, week or month (`averages`) | the sum, the number of rows or the number of different values of each period, added up and divided by the periods that have any (`periods`). A day without a sale is not one of them, and a row without a date is in none. Asked for the `mean`, which is that of one row, it is the average of the sums. For each other group apart, by their names; with `sort_by` the groups come by their averages, the best (or with `asc` the smallest) first, before the list is cut at `limit`. Left out for `min`, `max`, `median`, `variance` and `std_dev`, when the rows are grouped by two periods, and above 50,000 groups |
| variance, std_dev | sample (n - 1); `null` for one value |
| median, quantiles | linear interpolation |
| skewness | adjusted Fisher-Pearson; `null` below 3 values or when all are equal |
| percentages | 4 decimals; of a zero or unknown total: `null` |
| division by zero | `null` and `division_by_zero` |
| ratio | each side is calculated on its own, over the rows where it has a value. With an `order` the groups come by it, those without one last, before the list is cut at `limit` |
| periods | ISO: weeks start on Monday; the first and last period may be partial |
| `iqr` outliers | below q1 - k x IQR or above q3 + k x IQR; k = 3 by default, as in profiling (1.5 is the looser usual one) |
| `mad` outliers | modified z-score 0.6745 x (x - median) / MAD beyond 3.5 |
| no outlier call | fewer than 4 values (`small_sample`), or IQR or MAD of 0 (`no_spread`) |
| correlation | rows with both values; `null` below 3 rows or for a constant column; ties get average ranks |
| categories | exact text, but for names that differ only in capitals or spaces: those are one ([how a file is read](reading-files.md#what-is-understood)). `similar_categories` where they could not be joined, in codes and in columns of very many texts |

### Answer

`status` is `preparing` (ask again), `failed` or `succeeded`. Always: `operation`,
`operation_version`, `parameters`, `filters`, `source` (`dataset_id`, `parent_id`,
`content_sha256`, `sheet`). When succeeded: `data`, `columns` used, `rows_total`, `rows_used`,
`warnings` (`{code, column, count}`), `engine` (`pandas` or `duckdb`), `duration_ms`, `run_id`.
When failed: `error_code`, sometimes `error_column`: `analysis_bad_column`,
`analysis_wrong_type`, `analysis_bad_filter`, `analysis_bad_parameter`,
`analysis_too_many_groups`, `analysis_too_large`, `analysis_timeout`, `analysis_failed`, or a
reason the file could not be read. 503 `analysis_busy`: two analyses are already running.

Every succeeded and failed run is recorded in `analysis_runs` and listed with the history. The
record of a `rows` analysis keeps what was asked and how many rows matched, not the rows.

The desk, the reports and the assistant ask the engine through the same code. The calculation log shows
what was asked and the result.

## The desk

`POST /datasets/{id}/dashboard` gives the figures, charts and findings that an analyst would begin with,
made without AI ([how](dashboard.md)).

```json
{ "days": 30, "filters": [{ "column": 3, "value": "Чиланзар" }] }
```

All fields may be left out: `sheet`, `columns` (roles such as `date`, `amount`, `product` put right by the
person; `null` for a column that the file does not have), `days` (the last days of the file) or `first` and
`last`, `filters` (at most six values that were pressed). `remember: true` keeps the sheet and the columns of
this request for the file, `false` forgets them; without it nothing is kept. `chosen` in the answer lists the
roles whose column the person chose, `unsure` those that are only the likeliest.

`status` is `preparing` (ask again), `failed` with an `error_code` (`dashboard_empty`,
`dashboard_bad_columns`, or a reason the file could not be read) or `ready`. While `complete` is false some
parts are still being calculated: ask again, and what is ready comes from memory. `cards`, `panels` and
`insights` hold numbers and codes, never sentences; `checks` says how many answers the verifier agreed with.
`measure` says what is added up: `money`, `pieces` where the file has no prices, or `count`, the rows.
`monthly` is true for a file that has one date for each month. `rows` of a point or a bar is null where a row
is not a sale ([why](reading-files.md#days-side-by-side)).
With `why: true` and a time that has as many days before it (`comparable`), the answer has `why`: the `parts`,
`kinds`, `goods` and `places` of the change with their `effect`, the `events` beside it, and the days without a sale
([what they mean](dashboard.md#why-it-changed)). `day_notes` are the owner's notes. `PUT /datasets/{id}/day-notes`
replaces them all: `{ "notes": [{ "first": "2026-12-01", "last": "2026-12-10", "text": "Ta'mirlash" }] }`, at most 50.

Apart from that choice and the notes nothing is stored, and nothing is added to the calculation log.

## Charts

What each type needs and why one is refused: [charts](charts.md).

```json
POST /datasets/{id}/charts/data
{ "config": { "type": "stacked", "x": 2, "period": "month", "split": 0,
              "y": { "fn": "sum", "column": 1 }, "filters": [], "title": "" } }
```

Columns are positions, as in analyses. The answer has `status` (`succeeded`, `failed`,
`preparing`: ask again), `data` shaped by the type, `warnings`, `rows_used` and `rows_total`.
Saving (`{"name", "config"}`) calculates first: a chart that cannot be drawn is not saved
(422 with the reason, 409 `chart_not_ready` while the file is being read). Saved charts and
previews are not added to the analysis history. Another user's dataset or chart is 404.

## AI

Both endpoints need sign-in. There is deliberately no endpoint that forwards a prompt to the
provider. Details in [ai.md](ai.md).

| Code | Status | Meaning |
| --- | --- | --- |
| `ai_unavailable` | 503 | No provider configured, or it cannot be reached |
| `ai_misconfigured` | 503 | The provider refused the key or model, or the account has no capacity |
| `ai_rate_limited` | 429 | The provider is busy (retried first) |
| `ai_too_many_requests` | 429 | This user exceeded the per-minute guard |
| `ai_timeout` | 504 | The provider took too long |
| `ai_bad_request` | 502 | The provider rejected the request |
| `ai_bad_response` | 502 | Empty, unfinished, refused or malformed answer |
| `ai_failed` | 502 | Anything else; no provider text is passed on |
| `ai_input_too_large` | 413 | Over `AI_MAX_INPUT_CHARS` |

### Analyst errors

| Code | Status | Meaning |
| --- | --- | --- |
| `analyst_not_ready` | 409 | The file is still being read after 25 seconds; ask again |
| `analyst_unreadable_file` | 422 | The file could not be read |
| `analyst_bad_sheet` | 422 | The sheet cannot be analysed |
| `analyst_no_dataset` | 409 | The conversation has no dataset |
| `analyst_bad_question` | 422 | Empty or over 1,000 characters |

`GET /datasets/{id}/impact` also returns `conversations`.

Phase 15: `POST /conversations` and `.../messages` accept `review` (default false). Answers carry
`plan` (see [analyst.md](analyst.md)), steps carry `why` and `empty`, and the answer status can be
`plan`. New errors: `analyst_plan_not_found` (404), `analyst_plan_already_run` (409),
`analyst_plan_stale` (409).

Since 2026-12-25 a plan may ask which name of the table was meant: `plan.choices`, with
`confirmation_reason` `name_missing`. The run then takes `{"picks": [0]}`, the position of the picked
option for each choice, else `analyst_pick_needed` (422). Steps carry `names`: what the names in the
question were read as ([names in a question](analyst.md#names-in-a-question)).

## Usage and limits

`GET /api/v1/usage` returns the caller's plan, every limit (`metric`, `period`, `kind`, `unit`,
`used`, `limit`, `remaining`, `resets_at` in UTC, `source` plan or override) and this month's AI
numbers (requests, failed, tokens, estimated cost in millionths of USD, how many requests could
not be priced, per-model rows). A refused call answers **429** with code `limit_<metric>`
(`limit_ai_requests`, `limit_ai_tokens`, `limit_analyses`, `limit_reports`, `limit_uploads`,
`limit_upload_bytes`, `limit_file_bytes`, `limit_projects`, `limit_datasets`, `limit_ai_global`)
and `details` naming the metric, period, used, limit and reset. Administrator calls are under
`/api/v1/admin/usage/...` and answer 403 to everyone else. See [usage.md](usage.md).

## Knowledge base

Phase 17; details in [knowledge-base.md](knowledge-base.md). `GET /knowledge/access` and
`GET /knowledge/search` need a sign-in; every other endpoint needs a knowledge administrator.

| Endpoint | Purpose |
| --- | --- |
| `GET /knowledge/access` | `{ "admin": bool }` |
| `GET /knowledge/search?q=&language=&category=&limit=` | Approved, live guidance the caller may read, best first, with `source` and version. `language` filters; without it the language of the question is preferred |
| `GET/POST /knowledge/sources` | List and add sources |
| `GET /knowledge/entries?q=&category=&language=&status=&scope=` | Paged list (status `archived` means an archived entry) |
| `POST /knowledge/entries` | New entry (public, or `scope: workspace` with `workspace_id`) with its first version, as a draft |
| `GET /knowledge/entries/{id}` | The entry, every version, the event trail and the sources |
| `POST /knowledge/entries/{id}/versions` | A new version (editing); never changes an older one |
| `POST /knowledge/versions/{id}/submit`, `/withdraw`, `/approve`, `/reject` | The review workflow; `approve` and `reject` take `{ "note" }` |
| `POST /knowledge/entries/{id}/archive` | Take an entry out of use; history stays |
| `POST /knowledge/import` | A bundle of sources and entries; entries land as drafts or pending review, never approved |

Answers from the analyst carry `knowledge` (`state`: `off`, `none`, `found`, `unavailable`; the
`available` pieces and the labels `used`), and `explanation.domain_notes` (sentences with the
entry, version and source they came from).

| Code | Status | Meaning |
| --- | --- | --- |
| `knowledge_forbidden` | 403 | Not a knowledge administrator |
| `knowledge_self_review` | 403 | The author cannot approve their own version |
| `knowledge_unsafe` | 422 | Text with instructions, code or markup cannot be sent for review or approved |
| `knowledge_needs_source` | 422 | A source is needed before review |
| `knowledge_note_required` | 422 | Rejecting needs a note |
| `knowledge_workspace_required` | 422 | A private entry needs `workspace_id` |
| `knowledge_import_invalid` | 422 | An import entry points to a source that is not in the bundle |
| `knowledge_duplicate` | 409 | The same wording already exists |
| `knowledge_slug_taken` | 409 | The short name exists in this language |
| `knowledge_not_pending` | 409 | The version is not waiting for review |
| `knowledge_bad_state` | 409 | The change is not allowed from the current status |
| `knowledge_entry_archived` | 409 | The entry is archived |

## Evaluation

Phase 18; details in [evaluation.md](evaluation.md). Every endpoint needs a knowledge administrator
(`knowledge_forbidden`, 403, otherwise). There is no endpoint that starts a run.

| Endpoint | Purpose |
| --- | --- |
| `GET /evaluation/runs?mode=&model=&limit=&offset=` | Stored runs, newest first |
| `GET /evaluation/runs/{id}` | Provenance, metrics, breakdowns, errors, performance, thresholds |
| `GET /evaluation/runs/{id}/results?status=&language=&category=&suite=` | Cases; `status=not_passed` means failed or error |
| `GET /evaluation/compare?base=&other=` | Regressed and fixed cases, metric changes, differences in conditions |
