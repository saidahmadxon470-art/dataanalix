# AI Data Analyst (Phase 14)

Users ask questions about one dataset in their own words and get verified numbers with a short
explanation. The AI **plans and explains; it never calculates.** Every number comes from the
Phase 10 analytics engine, through the same code as `POST /datasets/{id}/analysis`.

## Flow

1. The user picks a dataset (an original or a cleaned version: each is a dataset of its own) and
   asks. A conversation belongs to one user, project, dataset and sheet.
2. **Plan.** The model receives the dataset's structure and summaries (below) and the last six
   messages, and must answer in a fixed JSON form (`analyst/plan.py`): `ready` with 1 to 3
   steps, `needs_clarification` (a missing or ambiguous column) or `unsupported` (forecasting,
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
