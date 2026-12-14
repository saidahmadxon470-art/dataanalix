# Decisions and recommendations

At the end of every phase: name 2-3 improvements or opportunities, weigh user value, technical
complexity and business potential, list the weaknesses of what was built, and say what to do
now, later or never. Update the [vision](PRODUCT_VISION.md) and [roadmap](PRODUCT_ROADMAP.md)
when that is justified. Nothing from a future phase is built without the owner's approval.

Status: **proposed** (waits for the owner), **approved**, **done**, **rejected**. A
recommendation to reject stays proposed until the owner agrees.

## 2026-12-15, after Phase 9 (data cleaning)

### Opportunities

| Idea | User value | Complexity | Business potential | Recommendation | Status |
| --- | --- | --- | --- | --- | --- |
| Suggested cleaning steps from profile findings: one click adds the step; preview and confirmation stay | High, especially for people who do not know what to clean | Low: fixed rules over findings already computed, no AI | Medium to high: a better first use | Now, as a small addition before Phase 10. Built for extra spaces, stand-ins and duplicate rows; capitals and impossible dates stay the user's choice | done (2026-12-15) |
| Saved cleaning recipes: run the same steps on next month's file, matching columns by name | High for repeated reports | Medium: saved steps, name matching, a clear refusal when columns differ | High: a reason to come back; the base for scheduled reports | Later, after Phase 10 | proposed |
| Background jobs for cleaning (and later analysis) | Medium: no waiting on a large file | Medium to high: a worker, its database role, job status | Needed for larger files and more users | With Phase 10, which needs the worker anyway | proposed |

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
