# Verified results (Phase 16)

Every number an answer shows is calculated a second time by a **separate verifier** that uses no
AI, and the outcome is stored. "Verified" is shown only when those checks actually passed.

## Statuses

| Status | Meaning |
| --- | --- |
| `verified` | Lineage checks passed, the result is consistent, and **every** part of it was calculated again and matched |
| `partially_verified` | Nothing disagreed, but some parts could not be calculated again (for example numbers beyond exact float range) |
| `unverified` | Nothing could be calculated again: an operation without a second implementation, a table over the limit, a timeout, a busy or failed verifier, a run that was not saved. Never shown as a success |
| `failed` | A recalculated number differs, the result is malformed or contradicts itself, or the lineage does not hold (other dataset, changed file, different plan step) |

An answer's status is never better than its parts: any `failed` step makes it `failed`; all
`verified` makes it `verified`; all `unverified` makes it `unverified`; anything else is
`partially_verified`. An answer saved before Phase 16 has no record and is shown as not verified.

## How the check works

Code: `analysis-engine/src/dataanalix_engine/verification/` (engine side, pure functions) and
`services/api/app/verification/service.py` (reads the stored run, calls the engine, stores the
record).

1. **Lineage** (API): the run exists, succeeded and belongs to this dataset; the dataset is the
   file the run's `source.content_sha256` names; the sheet matches; the run's operation,
   parameters and filters equal what the plan step asked for. Any failure is `failed` and nothing
   is recalculated.
2. **Consistency** (engine, needs no data): row counts fit the file; no NaN or infinity; counts,
   missing and invalid add up to the rows used; histogram counts add up; shares are 0 to 100;
   correlations are -1 to 1; periods increase; top and bottom lists are sorted; and so on.
3. **Second calculation** (engine): the file is read again through the same `Source` and the
   numbers are recomputed in plain Python (`statistics`, `math.fsum`; no NumPy, pandas or DuckDB):
   summary, frequency, aggregate (groups, totals, shares, order), ranking, compare, trend
   (including empty periods), what an average day, week or month comes to, correlation
   (Pearson and Spearman), distribution (quantiles, skewness, histogram) and the
   duplicate-row count of a profile.

Numbers are compared with `math.isclose` (relative 1e-9, absolute 1e-9; stored results keep 12
significant digits); counts and labels are compared exactly (a label as the result keeps it: its
first 200 characters). Values at or above 2^53 cannot be
compared exactly on either side: a match is `partially_verified`, a clear difference still fails.

Shared on purpose: how a cell is read (missing, number, date, period) and how filters choose
rows. Those are conventions both sides must agree on. A bug in that shared code would not be
caught by this verifier. How the file as a whole was read ([reading-files.md](reading-files.md)) is
shared too: "verified" is about the arithmetic. A report goes further and shows what rests on a guess
about the file as partly verified (reason `reading`); the stored record of the check stays as it was.

## Independence from the AI

The model never sets or sees a status as an input to decide anything: the verifier runs before the
explanation is requested; steps that `failed` are **not sent** to the model (no explanation is
written: `explanation_state: "blocked"`); the model is not told the status of a result and must not
write that anything was or was not checked. The status shown comes from the stored record, not from
text.

## Records and traceability

Table `result_verifications` (migrations `20261221000001` to `000003`): one immutable row per
check, with `run_id`, `message_id`, `plan_step`, `operation`, `status`, `reason`,
`verifier_version`, `engine_version`, `dataset_sha256`, `result_sha256`, `checks` (outcomes,
paths and numbers of differences only), `duration_ms`. A displayed number leads to its run
(`/history/{run_id}`), the run to its dataset hash and its plan step, and the plan step to the
question in the same message. No rows, labels or cell values are stored.

`result_sha256` is the hash of the stored run result when it was checked. If the stored result
differs later, the API shows the step as `failed` with `changed_since: true` (the old record is
left as it was; verifying again records a new one).

## API

| Method and path | Purpose |
| --- | --- |
| POST `/analysis-runs/{id}/verify` | Checks a stored run again from the file and records it (201). Owner only; 404 otherwise |
| GET `/analysis-runs/{id}/verifications` | The run's verifications, newest first; the newest says if the result changed since |

Answer steps carry `verification` (status, checks, lineage fields) and the answer carries
`verification_status`.

## Security and limits

- Only the user's own dataset (row level security and the existing dataset lookup); the verifier
  only reads, never changes a dataset, run or record.
- Records are insert-only: users have `select` only, the writer role can `insert`, and a trigger
  refuses every update (the one exception is the foreign key clearing `message_id` when a
  conversation is deleted).
- Data is untrusted: nothing from it reaches SQL or code; failures log only the exception type.
- Limits: at most 2 verifications at once (a busy verifier is `unverified: busy`), the analysis
  time limit (`ANALYSIS_MAX_SECONDS`), and `VERIFICATION_MAX_CELLS` (default 3,000,000: rows times
  the columns needed; above it the result is `unverified: too_large`).
- Duration of every check is stored.

## Known limits

- Not independently recalculated: crosstab, ratio, outliers, series, points, boxplot, rows
  (they are `unverified: unsupported_operation`).
- The check reads the table again, so it roughly doubles the time of a large question. The cell
  cap is the guard; sampling was rejected because a sample cannot verify a total.
- The shared cell parsing and filter code is not independently checked. A mistake there passes as
  verified: until 2026-12-26 "between 1 and 31 October" left out the sales of the 31st when the column had
  times, in the engine and in the verifier alike.
- Until version 2 of the verifier (2026-12-26) a group, a ranking or a comparison with a name longer
  than 200 characters was marked `failed` although it was right: the whole name was compared with the
  shortened one. The records of such checks stay as they were; checking the run again mends it.
- Dataset content is immutable once uploaded, so a changed hash means tampering or a bug, and is
  `failed`. Cleaned versions are new datasets with their own runs.
- The analyst, planner and verifier have never been run against a real OpenAI model. Two open models
  have planned the 90 cases of the evaluation
  ([results](ml-lab.md#the-exam-at-a-free-host)); everything else was tested with scripted fakes.
