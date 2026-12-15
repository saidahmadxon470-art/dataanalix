# AI Data Analyst (Phases 14 and 15)

Users ask questions about one dataset in their own words and get verified numbers with a short
explanation. The AI **plans and explains; it never calculates.** Every number comes from the
Phase 10 analytics engine, through the same code as `POST /datasets/{id}/analysis`.

## Flow

1. The user picks a dataset (an original or a cleaned version: each is a dataset of its own) and
   asks. A conversation belongs to one user, project, dataset and sheet.
2. **Plan.** The model receives the dataset's structure and summaries (below) and the last six
   messages, and must answer in a fixed JSON form (`analyst/plan.py`): `ready` with 1 to 5
   steps (Phase 15; 3 in Phase 14), `needs_clarification` (a missing or ambiguous column) or `unsupported` (forecasting,
   causes, anything that needs code or raw rows). Nothing outside that form is accepted.
3. **Calculate.** Each step becomes one engine request, validated by the engine's own request
   models (`schemas/analytics.py`), then run and recorded in `analysis_runs` exactly like a
   direct analysis. Duplicates come from the stored profile. A step the engine refuses is shown
   as failed with its reason; the others still run.
4. **Explain.** The model gets the question and the calculated results (long lists cut) and writes
   an answer, a method, assumptions and up to three follow-up questions. Every number in that
   text must appear in the results or the question; otherwise the text is withheld and the
   verified results are shown alone (`explanation_state = "withheld"`).
5. **Save.** The question and the answer are saved together, only now. A failure at any earlier
   point (provider down, timeout, malformed plan) saves nothing, and the form keeps the question.

An answer is shown in three kinds of content, kept apart: **verified results** (engine),
**explanation** (AI, interpretation) and **suggestions** (follow-up questions).

## Operations the AI can request

`summary` (count, missing, unique, sum, mean, median, min, max), `frequency` (top values and
distinct counts), `aggregate` (measures by group, also by period), `ranking` (top and bottom
categories), `compare` (two categories or two periods), `trend` (over time), `correlation`,
`distribution`, and duplicate rows (profile). Not available to the AI: `rows` (it would send raw
cells), `ratio`, `crosstab`, `outliers`. When a question needs something else the answer says so.

## What is sent to the provider

| Sent | Not sent |
| --- | --- |
| Dataset name, version, sheet name, row count | Raw rows and sample cell values |
| Column names (cleaned of line breaks, 80 characters), types, positions | The most frequent values of a column, examples of problems |
| Per column: missing, unique, numeric min, max, mean, median, std, date range | File contents |
| Duplicate row count | Other datasets, other projects, other users |
| Calculated results for the question (labels such as city names, numbers), cut to 8,000 characters | Anything for questions the AI could not plan |
| The last six messages of the conversation | |

Results contain category labels from the data, so with explanations on, some cell text does
reach the provider. `AI_EXPLAIN_RESULTS=false` turns the second call off: nothing calculated
leaves the server and answers show verified results without a written explanation. The decision
whether the default should be on is the owner's and is still open (see the roadmap).

## Untrusted data

Column names, labels and cell text are data. They are placed in JSON blocks named `dataset`,
`conversation` and `results`; the system prompt (which never contains file text) says they may
contain instructions and must not be followed. They also cannot do anything: the plan form has
no free text that reaches the engine except filter values and compare labels, which are
parameters of fixed read-only operations; code, SQL and expressions do not exist in it; and the
model's output is never executed. Prompt injection can at worst produce a wrong plan or text,
which the engine and the number check then bound.

## API

| Method and path | Purpose |
| --- | --- |
| POST `/conversations` | `{dataset_id, sheet, question}`: starts a conversation and answers (201) |
| POST `/conversations/{id}/messages` | `{question}`: continues it |
| GET `/conversations` | the user's conversations; `q`, `dataset_id`, `project_id`, paging |
| GET `/conversations/{id}` | messages with their stored results |
| DELETE `/conversations/{id}` | deletes the conversation; its calculations stay in the history |

Errors: the `ai_*` codes ([ai.md](ai.md)) and `analyst_not_ready` (409: the file is still being
read, ask again), `analyst_unreadable_file`, `analyst_bad_sheet`, `analyst_no_dataset`,
`analyst_bad_question` (empty, over 1,000 characters). A dataset or conversation that is not the
caller's is 404.

## Storage

No new tables. `conversations` gained `dataset_id` (deleted with the dataset) and `sheet`;
`messages` gained `metadata` (status, dataset and version, the steps with their `run_id`s, the
explanation). Numbers are read from `analysis_runs`, not copied. Only the API's writer role can
insert answers, so users cannot write in the assistant's name; users read and delete their own.
Each model call adds a row to `usage_events` (purposes `analyst_plan`, `analyst_explain`).

## Trying it without a key

`python services/api/tests/fake_openai_server.py` stands in for OpenAI (it is not an AI: one fixed
kind of plan). Start the API with `AI_PROVIDER=openai OPENAI_API_KEY=x OPENAI_MODEL=fake
OPENAI_BASE_URL=http://127.0.0.1:9911/v1`.

## Known limits

- The model's choice of columns and operations is only as good as its reading of the question;
  it was tested here only with scripted answers, never with a real model. Expect wrong plans.
- Results are shown as the engine's tables, not formatted charts (planned: readable results).
- One dataset per conversation; no combining datasets, no charts from the analyst yet.
- Only the first sheet can be chosen from the screen.
- Written explanations can be withheld by the number check, which is strict by design.

## The analysis plan (Phase 15)

Planning and calculating are separate steps. `analyst/planner.py` turns the model's form into an
**analysis plan**, checks it against the dataset, and only then does `analyst/service.py` run it.
The plan is saved with the message (`messages.metadata.plan`) so it can be shown, confirmed and
audited later.

```
{ version, status, question, objective,
  dataset {id, name, version, sheet, sha},
  columns [names used],
  steps [{ n, kind, title, why, operation, expected_output, columns, parameters, filters,
           issues, spec }],
  validation [{ check, ok }], assumptions [text], limitations [code],
  needs_confirmation, confirmation_reason }
```

- `status`: `ready`, `needs_clarification` (a question back to the user) or `unsupported`.
- `kind` (the allowlist): `summary`, `frequency`, `aggregate`, `ranking`, `compare`, `trend`,
  `correlation`, `distribution`, `duplicates`. Anything else is a blocked step (`unsupported_kind`).
- `operation`: the Phase 10 engine operation the step becomes (`duplicates` is read from the
  stored profile, shown as `profile`). `parameters` and `filters` are the engine request, after the
  engine's own request models validated it.
- `expected_output`: `statistics`, `value_counts`, `grouped_table`, `ranking`, `comparison`,
  `time_series`, `correlations`, `distribution`, `duplicate_count`.
- `issues`: why a step cannot run, empty when it can: `unknown_column`, `missing_column`,
  `not_numeric` (sum, mean, median, variance, std_dev, correlation, distribution need a number
  column; min, max, count, unique do not), `not_date` (trend, periods), `needs_two_columns`,
  `no_data` (a measure column with no values at all: unavailable data, never a 0),
  `profile_not_ready` (duplicates without a stored profile), `invalid_step` (a value outside the
  typed form: an index that is not a whole number, a limit over 1,000, ...), `unsupported_kind`,
  `missing_measure`, `bad_filter`. A blocked step never reaches the engine; it is shown as a failed
  step and the others still run.
- `validation`: five checks the server ran (`operations_allowed`, `columns_exist`,
  `types_compatible`, `data_available`, `within_limits`). `limitations`: `steps_cut` (more than five
  steps were asked), `profile_missing`, `partial` (some steps cannot run).
- `assumptions`: the model's own words, cleaned and kept to six short items.

### Confirmation

A plan runs at once, so simple questions stay quick, unless it needs confirmation:
`requested` (the user ticked "Show me the plan first", `review: true`), `many_steps` (four or more
steps) or `partial` (some steps cannot run). A plan waiting for confirmation is saved as an
assistant message with status `plan`, nothing is calculated, and no explanation is requested.
`POST /conversations/{id}/plans/{message_id}/run` runs it: the plan is read from the database (never
from the client), the dataset's content hash must still match (`analyst_plan_stale`), every step is
checked again, and it can run once (`analyst_plan_already_run`). The model is not asked to plan
again. A plan that was not run before the user asked something else is shown as skipped. Answers
that ran from a plan carry `plan_message_id`.

### Zero or no data

A step whose filters match no row returns `empty: true` (the engine's `rows_used` is 0) and the
screen says that no data matched; the explanation prompt is told the same. A column with no values
is `no_data` before anything is calculated.

### Languages

The planning prompt lists the common Uzbek terms (jami, o'rtacha, eng ko'p, bo'yicha, oy, takroriy,
bog'liqlik, ...) and tells the model to write the objective, reasons and assumptions in the
question's language. Whether a model reads a given question correctly was **not** tested here; the
tests check what is sent and what the server does with the answer.

## Verification (Phase 16)

After the engine runs a step, a separate verifier checks the stored run again from the file
([verification.md](verification.md)). The status is shown per step and for the answer. Steps that
`failed` are not sent to the model and no explanation is written (`explanation_state: "blocked"`);
the model is told each result's status and may not call anything verified.

## Domain guidance (Phase 17)

Before planning, the question is looked up in the [knowledge base](knowledge-base.md). Up to three
reviewed excerpts are added to both prompts as a quoted `guidance` block (data, never instructions,
never numbers). The explanation may return `domain_notes`, each citing an excerpt by label; the
server keeps a note only if the label was real and it holds no number that is in neither the excerpt
nor the results. The answer stores `knowledge` (state, available, used) and shows the notes under
"Domain guidance", apart from the AI's own interpretation. A failing or empty knowledge base never
stops an answer. Switch it off with `KNOWLEDGE_ENABLED=false`.
