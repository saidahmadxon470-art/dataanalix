# Decisions and recommendations

At the end of every phase: name 2-3 improvements or opportunities, weigh user value, technical
complexity and business potential, list the weaknesses of what was built, and say what to do
now, later or never. Update the [vision](PRODUCT_VISION.md) and [roadmap](PRODUCT_ROADMAP.md)
when that is justified. Nothing from a future phase is built without the owner's approval.

Status: **proposed** (waits for the owner), **approved**, **done**, **rejected**. A
recommendation to reject stays proposed until the owner agrees.

## 2026-12-15, after Phase 10 (analytics engine)

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Guided analysis: a few suggested questions per dataset ("sales by city", "monthly trend"), from column types and the profile, one click each | High for people who are not analysts | Low to medium: fixed rules, no AI; needs the Phase 11 screen | High: value in the first minute, and later the menu AI Mode picks from | Later: with Phase 11 | proposed |
| Typed columnar cache (Parquet or a DuckDB file) built with the preview | High on large files: most of the waiting goes | Medium: a second cache, invalidated with the first | Medium: makes dashboards, which run many analyses, practical | Later: before or with Phase 11 | proposed |
| Saved analyses: keep an operation and its filters, run it again on a new version or file | High for repeated reporting | Medium: matching columns by name | High: the base for dashboards and scheduled reports | Later: after Phase 11 | proposed |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Every request reads and parses the needed columns again | About 5 to 10 s on a 50 MB file (measured, one user) | The typed cache above | proposed |
| No screen: analyses run through the API only | Users cannot use them yet | Phase 11 | proposed |
| Runs inside the request, two at a time per server; no rate limit | A third concurrent request is refused; one user can keep both places | Production foundations | proposed |
| The time limit is checked between batches and DuckDB queries; a Pandas step is not interrupted | A run can overshoot by a few seconds | Keep: Pandas only handles small tables | proposed |
| History grows without limit and stores result values | Database growth; copies of some data | Later: keep the last N runs per dataset | proposed |
| Sums use floating point, rounded to 12 digits | Not exact to the last cent on very large totals | Keep; decimal arithmetic if accounting use appears | proposed |
| Slashed dates stay text, so such files get no trend | As above (Phase 9) | Let the user say which part is the day | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| A free formula or SQL box on this endpoint | It would run user text on the API server; that belongs to Code Studio with its sandbox | proposed |
| Polars as a third backend | Two backends already must be kept identical; nothing measured needs it | proposed |

### Decisions taken in Phase 10

- No background worker: not part of the request, and files up to 50 MB finish within the limit.
- Cells are read by one set of rules, shared with preview, profiling and cleaning; Pandas and
  DuckDB only calculate, and tests require the same answers from both.
- Pandas below 1,000,000 cells, DuckDB from there, chosen from a measurement.
- Outliers default to 3 x IQR, as in profiling, so the two never disagree.
- Ambiguous cases return `null` with a warning instead of a number.
- No new screen: charts and dashboards are Phase 11.

## 2026-12-15, after Phase 9 (data cleaning)

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Suggested cleaning steps from profile findings: one click adds the step; preview and confirmation stay | High, especially for people who do not know what to clean | Low: fixed rules over findings already computed, no AI | Medium to high: a better first use | Now, as a small addition before Phase 10. Built for extra spaces, stand-ins and duplicate rows; capitals and impossible dates stay the user's choice | done (2026-12-15) |
| Saved cleaning recipes: run the same steps on next month's file, matching columns by name | High for repeated reports | Medium: saved steps, name matching, a clear refusal when columns differ | High: a reason to come back; the base for scheduled reports | Later, after Phase 10 | proposed |
| Background jobs for cleaning (and later analysis) | Medium: no waiting on a large file | Medium to high: a worker, its database role, job status | Needed for larger files and more users | Revised after Phase 10, which works without a worker: with scheduled reports or larger files | proposed |

### Weaknesses of the current implementation

| Weakness | Consequence | Recommendation | Status |
| --- | --- | --- | --- |
| Text starting with `=`, `+`, `-` or `@` is written to the cleaned CSV as it is | From an Excel source, a spreadsheet may run it as a formula when the CSV is opened | Now: warn in the preview. Rewriting such cells would change data without being asked | done (2026-12-15): warned; the cells are still saved as they are |
| Saving runs inside the request; the web app gives up after 120 s while the API carries on (inferred from the code, not reproduced) | On a slow server: an error shown although the version is saved, and a duplicate on retry | With background jobs | proposed |
| Slashed dates cannot be converted at all | Files with `03/04/2026` cannot get a date column | Later: let the user say which part is the day | proposed |
| Numbers look different in places in Uzbek (`2,005` and `2 005`) | Looks unfinished | Now: small fix. The cause: browsers without Uzbek number data; see `apps/web/src/i18n/browser-numbers.tsx` | done (2026-12-15) |
| Cleaned output is CSV of one sheet, at most 50 MB | Excel formatting and other sheets are lost; a result that grows past the limit is refused | Keep; revisit if users ask | proposed |
| Not run on a hosted environment; no CI, rate limiting or monitoring | Not ready for users outside the team | Production foundations, before the first outside user | proposed |

### Ideas to reject

| Idea | Why | Status |
| --- | --- | --- |
| AI that cleans data and applies the changes itself | Breaks "never change data silently"; AI Mode may suggest steps, the user confirms | proposed |
| Editing single cells like a spreadsheet | Not reproducible, leaves no useful history, and spreadsheets already do it | proposed |

### Decisions already taken in Phase 9

- The original file is never changed; a cleaned version is a new dataset linked to it.
- Saving requires a preview of exactly the same file and steps.
- Ambiguous values (`03/04/2026`, `1,200`, numbers with leading zeros) are never guessed.
- No Pandas for cleaning: the steps run on a throwaway copy of the preview index.
