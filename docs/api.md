# API

Base path `/api/v1`. Outside production: schema at `/openapi.json`, docs at `/docs`.
TypeScript types: `@dataanalix/shared-types`.

## Authentication

Every endpoint except health needs `Authorization: Bearer <Supabase access token>`.

## Endpoints

| Method and path | Result |
| --- | --- |
| GET `/health` | liveness |
| GET `/health/ready` | database reachable, else 503 |
| GET, PATCH `/me` | the signed-in user's profile; `full_name` and `locale` (`uz`, `en`) can change |
| GET `/overview` | how many workspaces, projects, datasets and analysis runs the user has |
| GET `/projects`, `/datasets`, `/analysis-runs` | lists across all of the user's workspaces |
| POST, GET `/workspaces` | create, list |
| GET, PATCH, DELETE `/workspaces/{id}` | one workspace |
| POST, GET `/workspaces/{id}/projects` | create, list |
| GET, PATCH, DELETE `/projects/{id}` | one project |
| POST, GET `/projects/{id}/datasets` | create metadata, list |
| GET `/uploads/limits` | `{"max_bytes": 52428800, "formats": ["csv", "xlsx"]}` |
| POST `/projects/{id}/uploads` | upload one file, returns the new dataset (201) |
| GET `/datasets/{id}/file` | the original file, unchanged |
| GET `/datasets/{id}/preview` | one page of rows, with columns and detected types |
| GET `/datasets/{id}/profile` | missing values, duplicates, column statistics, quality findings |
| POST `/datasets/{id}/cleaning/preview` | what cleaning steps would change; saves nothing |
| POST `/datasets/{id}/cleaning` | apply previewed steps: a new dataset (201) |
| GET `/datasets/{id}/versions` | cleaned datasets made from this one |
| GET, PATCH, DELETE `/datasets/{id}` | one dataset |
| GET `/datasets/{id}/analysis-runs` | history |
| GET `/analysis-runs/{id}` | one run |

Lists take `limit` (1-100, default 20) and `offset`, newest first, and return
`{"items": [], "limit": 20, "offset": 0}`. Create returns 201, delete 204.

## Errors

```json
{ "error": { "code": "not_found", "message": "Resource not found." } }
```

401 `unauthorized`, 404 `not_found` (also for other users' records), 409 `conflict`,
422 `validation_error` or `invalid_value`, 503 `service_unavailable`.
Unknown request fields are refused.

## Uploading

The body is the file itself (not multipart), with these headers:

```
Authorization: Bearer <token>
X-File-Name: <percent-encoded name>
Content-Type: <what the browser says; checked, not trusted>
```

| Code | Status | Meaning |
| --- | --- | --- |
| `unsupported_type` | 415 | not `.csv`/`.xlsx`, or the content type contradicts it |
| `file_too_large` | 413 | over `MAX_UPLOAD_MB` (at most 50) |
| `quota_exceeded` | 409 | over `USER_STORAGE_QUOTA_MB` (default 500) |
| `empty_file`, `not_utf8`, `malformed_csv`, `too_many_columns` | 422 | CSV checks; UTF-8 only, at most 1,000 columns, no row longer than the header |
| `invalid_xlsx`, `protected_workbook`, `unsafe_workbook`, `archive_too_large` | 422 | damaged, encrypted or `.xls`, macros or embedded objects, expands too far |
| `upload_busy` | 503 | four uploads are already being processed |

The web app sends files through `POST /api/uploads/{projectId}` (same body and headers,
session cookie) and downloads through `GET /api/datasets/{id}/file`, so the token stays on the
Next.js server. There is no malware scan. Originals are stored as sent, so a CSV cell that
starts with `=` stays that way: anything that later exports data for spreadsheets must escape it.

## Preview

`GET /datasets/{id}/preview?page=1&limit=50&search=&sort=&order=asc&sheet=0`

`limit` is 1-200 (fewer are returned for very wide files), `search` at most 200 characters,
`sort` a column position from 0. Search ignores case and looks in every column. Empty cells sort
last. Dataset metadata (name, format, size, dates, counts) comes from `GET /datasets/{id}`.

```json
{
  "status": "ready", "sheets": [""], "sheet": 0,
  "columns": [{ "name": "sales", "type": "integer" }],
  "rows": [{ "n": 1, "values": ["120"] }],
  "total_rows": 1, "matched_rows": 1, "page": 1, "limit": 50
}
```

The first request for a file answers `{"status": "preparing"}` while it is read; ask again.
`{"status": "failed", "error_code": "..."}` uses the upload codes, or `unavailable` (storage;
asking again retries) or `failed`. A value is text as in the file, `""` for an empty field or
`null` where the line or sheet has nothing. Types: `text`, `integer`, `decimal`, `date`,
`datetime`, `boolean`, `empty`; a column has a type only if every filled cell fits it. Numbers
with leading zeros and slashed dates stay text. Excel formulas are not evaluated: the value
Excel saved is shown.

The web app uses `GET /api/datasets/{id}/preview` with the same parameters.

## Profile

`GET /datasets/{id}/profile` answers like the preview: `preparing` (ask again), `failed` with an
`error_code`, or `ready` with one entry in `sheets` per sheet. It is computed on first request,
stored, and not computed again unless the rules change.

Rules, so that nothing is called wrong without a stated reason:

| Term | Rule |
|---|---|
| missing | no cell at all, an empty field, or only spaces |
| duplicate row | every cell equals an earlier row's (no cell and empty field are equal) |
| `high_missing` | 20% or more of a column is missing |
| `read_as`, `mixed_type` | a text column where at least 90% of filled cells (stand-ins aside) are numbers or dates; statistics use those and say how many were left out |
| `invalid_date` | written like a date that does not exist, e.g. `2026-02-30` |
| `outlier` | more than 3 x the interquartile range below the first or above the third quartile |
| `placeholder` | `na`, `n/a`, `null`, `none`, `nan`, `-`, `--`, `?` or an Excel error such as `#DIV/0!` |
| `inconsistent_spelling` | differs from a more common value only in capitals or spacing; not checked above 100,000 different values |
| `stddev` | sample standard deviation (n - 1) |

Slashed dates such as `03/04/2026` are left as text, because the day and month cannot be told
apart. The web app uses `GET /api/datasets/{id}/profile`.

## Cleaning

Both calls take `{"sheet": 0, "steps": [...]}`, up to 20 steps, run in order. A `column` is its
position from 0; an empty `columns` means all, where allowed.

| `op` | Fields | Rule |
|---|---|---|
| `trim` | `columns`, `collapse_spaces` | spaces at the ends; with `collapse_spaces`, runs inside too |
| `case` | `columns`, `mode` (`lower`, `upper`, `title`) | text columns only |
| `blank_placeholders` | `columns` | the stand-ins listed under Profile become empty |
| `convert` | `column`, `to` (`integer`, `decimal`, `date`, `boolean`), `invalid` (`keep`, `empty`, `drop`) | ambiguous values (`03/04/2026`, `1,200`) and numbers with leading zeros are not converted |
| `fill` | `column`, `method` (`mean`, `median`, `value`), `value` | missing cells; mean and median for number columns; the value must fit the column's type |
| `drop_missing` | `columns` | rows missing any of them |
| `drop_duplicates` | | keeps the first of identical rows |

`preview` answers `preparing` (ask again), `failed` with `error_code` and `failed_step` (from 0),
or `ready` with a `summary` (row and cell counts, per step and per column, up to 20 changed and 10
removed examples) and a `token`. `formula_cells` counts saved text that a spreadsheet might run as a
formula (warning `formula_text`); it is reported, not rewritten.

Applying takes the same body plus that `token` and a `name`. The token ties the confirmation to
the file and steps shown; anything else answers 409 `clean_stale`. The result is a new CSV dataset
(UTF-8 with a byte order mark, the original's delimiter) whose `parent_id` is the source. Rows in
which nothing is left are not saved. Refused with `clean_no_change`, `clean_empty_result` or
`clean_too_large`. A successful or failed save is recorded as an `analysis_runs` row with
`operation = "clean"`; previews are not recorded.

The web app uses `POST /api/datasets/{id}/cleaning/preview` and `POST /api/datasets/{id}/cleaning`
(same-origin only).

## Web: GET /api/health

Served by Next.js on port 3000. Liveness of the web server only.

## Contract for the analytics worker (later phase)

A run is a row in `analysis_runs`. The worker takes `queued` rows, sets `running`, calls an
`analysis-engine` operation and stores its `OperationResult`: `operation`, `version` to
`operation_version`, `values` to `result`, `warnings` to `warnings`; then `succeeded` or
`failed` with `error_message`. Creating runs through the API is added together with the worker.
