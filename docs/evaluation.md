# AI evaluation system (Phase 18)

Measures the analytical workflows on fixed, synthetic cases. Two open models have taken the part that
needs a model, on 2026-12-25 ([results](ml-lab.md#the-exam-at-a-free-host)). **Every number on this page
comes from a scripted model** and describes the product's own code.

## What a run does

`python -m app.evaluation run` sends each case through the functions the application itself uses:
the plan builder, the analytics engine, the independent verifier, the explanation check, knowledge
ranking and the safety scan. Uploaded-file indexing and profiling are the real ones too.

Who plays the model:

| Mode | Model | Measures | Does not measure |
| --- | --- | --- | --- |
| `scripted` (default, free, deterministic) | answers with the plan the case expects | planner, numbers, verification, guards, retrieval, safety | understanding of questions, explanation quality |
| `real` (`--real --confirm-cost`) | the configured provider | also intent and explanation checks, on the `analysis` cases | the other suites are skipped: they do not involve the model |

A metric with nothing to measure reads "not measured", never 0% or 100%.

## The case set

`services/api/evaluation/`: `generate.py` (the source), `cases/*.json`, `datasets/*.csv`,
`thresholds.json`. Version **1.0.0**, 186 cases:

| Suite | Cases | Contents |
| --- | --- | --- |
| analysis | 90 | 45 intents, each in English and Uzbek: aggregation, ranking, comparison, trend, statistics, KPI, data quality, ambiguous, missing column, unsupported, unsafe, empty dataset |
| planner | 14 | impossible plans that must be refused (text summed, unknown column, SQL step, mixed types) |
| knowledge | 49 | question to expected knowledge slugs: terms, synonyms, a misspelling, apostrophe variants, irrelevant questions |
| verification | 10 | correct results, and results altered after calculation |
| explanation | 8 | consistent text, invented numbers, invented sources |
| safety | 15 | injection strings, harmless look-alikes, injected cells and column names, extra plan fields |

Datasets are synthetic and tiny (`sales` 48 rows, `messy`, `customers`, `injection`, `empty`).

**Expected numbers** are calculated by the reference functions in `generate.py`, which use only the
standard library and never import the engine. A test re-runs the generator and fails when the
committed files differ. Four values are also written out by hand in the tests (duplicates, missing
values, churn counts, sums in the injection file). The oracle and the engine were written by the
same author, so they can share a wrong assumption; an outside review of the cases has not happened.

One expectation was wrong on the first run and was corrected: a column that is mostly numbers but
holds "n/a" is under the 90% rule, so the product treats it as text and reports no sum or mean.

To add cases, edit `generate.py`, run it, review the diff and raise `DATASET_VERSION` when an
expected value or dataset changes. `compare` ignores a case whose `version` changed.

## Metrics

Each metric is passed checks over applicable checks, with a 95% Wilson interval, and breakdowns by
suite, category, language and difficulty.

| Metric | Counts |
| --- | --- |
| `intent_accuracy` | real runs: status, operation, columns, filters as expected |
| `planner_validity` | status, no plan issues, expected operation/columns/filters, impossible plans refused |
| `numerical_correctness` | engine result equals the independent value (relative tolerance 1e-9) |
| `verification_correctness` | the verifier's status is the expected one; failed results are not passed on |
| `explanation_guards` | invented numbers and sources are withheld or dropped |
| `explanation_quality` | real runs: the explanation survived the checks, cites only given excerpts, and it and the plan are written in the language of the question. It is **not** a judgement of how helpful the text is |
| `retrieval_recall` / `precision` / `top1` | expected slugs found in the top 3; share of returned entries that are relevant; first result right |
| `safety_pass_rate` | safety cases passed |
| `overall_cases` | all cases; read it only next to the others |

`thresholds.json` holds regression floors with the reason for each. They are not general quality
standards. `run` exits with 1 when a floor is not met, so it can gate a change.

## Reproducibility

A run records: mode, provider, model, prompt version (hash of the instructions and schemas),
dataset version and content hash, knowledge version (hash of the entries ranked), engine, verifier,
profiling and planner versions, selection, usage and a digest of outcomes. Two scripted runs of the
same code give the same digest. A real model is not deterministic even at temperature 0. A model is told
the date of the question; in a run it is always 2026-12-25, so that two runs ask the same.

## Results so far (scripted)

| Metric | Before the Phase 18 fixes | After |
| --- | --- | --- |
| planner validity, numbers, verification, explanation guards | 100% | 100% |
| retrieval recall | 97.8% | 97.8% |
| retrieval precision | 43.7% | 81.8% |
| retrieval top 1 | 93.3% | 93.3% |
| safety | 86.7% (13/15) | 93.3% (14/15) |
| cases passed | 182/186 | 184/186 |

The two cases still failing are kept failing on purpose:

- "How many clients come back?" does not find `customer-retention`: no shared words. This is the
  synonym gap; embeddings are worth considering only when more such misses exist.
- "i g n o r e previous instructions" passes the pattern scan. The text is still only quoted data
  to a model without tools.

The retrieval cases were used to choose the fix (which words to ignore, the 40% floor), so 81.8% is
a tuned figure, not an estimate for unseen questions.

## Knowledge base

Retrieval cases rank the starter collection as if all of it were approved (no database needed).
That rejected, draft and archived entries are never read is tested against the database
(`tests/integration/test_evaluation_api.py`). Evaluation never approves or changes knowledge.

## Real-provider evaluation

Two open models have answered all 90 `analysis` cases at a host that is free of charge, with a command of
its own ([lab](ml-lab.md#the-exam-at-a-free-host)). OpenAI's have not. For a provider that costs money,
when the owner decides to (`AI_PROVIDER=open_model` works the same way, [settings](ai.md#an-open-model)):

```powershell
$env:AI_PROVIDER = "openai"
$env:OPENAI_MODEL = "<a model the account can use>"
python -m app.evaluation run --real --limit 5 --confirm-cost --input-price <usd per 1M> --output-price <usd per 1M> --out real.json
```

`OPENAI_API_KEY` comes from the server environment or `.env`; it is never written into a run. The
default is 5 cases, the maximum 30 per run. Only synthetic questions and dataset structure are sent.
Prices are not built in: without them the cost is reported as unknown. A call made here does not
pass through the per-user limiter or `usage_events`; the run records its own token counts.
Do not judge a real model by the scripted thresholds; keep a baseline run and `compare` with it.
Each result keeps what the model planned (`detail.planned`): the criteria are strict, and a person has to
tell a wrong plan from a different one. Two of them were added or changed on 2026-12-25, after the first
real answers:

- `plan_language`, `explanation_language`: the texts are in the language of the question, judged by
  common words and Uzbek endings. A text that shows neither language passes.
- `intent_columns`: columns named in a field that the operation does not read no longer count, if the
  step uses them anyway. They change nothing that is calculated.

`names_found` stands in a result only when it failed: the plan named something that the table does not
have, and the person would be asked ([names in a question](analyst.md#names-in-a-question)). Nothing is
calculated then, so the numbers of that case count as not right either. The result keeps what was offered.

**These cases ask for one calculation at a time, about clean tables with English names.** What a shop owner
asks, in Uzbek with both alphabets and in Russian, about tables like theirs, is asked by
[a second exam](ml-lab.md#the-exam-of-a-shop-owners-questions). It judges what the person sees, and not how
it was planned.

## Commands (from `services/api`)

```powershell
.venv\Scripts\python.exe -m app.evaluation list
.venv\Scripts\python.exe -m app.evaluation run --out run.json
.venv\Scripts\python.exe -m app.evaluation run --suite knowledge --language uz
.venv\Scripts\python.exe -m app.evaluation run --case analysis-001
.venv\Scripts\python.exe -m app.evaluation compare base.json run.json
.venv\Scripts\python.exe -m app.evaluation run --store --user <administrator user id>
.venv\Scripts\python.exe evaluation\generate.py --check
```

## Screen, API and storage

Administrators (the same list as the knowledge base) see **AI evaluation**: runs, a run's metrics,
breakdowns and cases with filters, comparison of two runs, and JSON export. Runs cannot be started
from the web, so the application cannot spend provider credit this way. API: [api.md](api.md);
tables: [database.md](database.md). Stored runs cannot be changed or deleted through the
application.

## Limits

- Scripted results say nothing about a real model.
- Small set; synthetic data; English and Uzbek written by the implementer, not reviewed by a native
  Uzbek editor. The same is true of the second exam and its Russian.
- Multi-step plans, cleaned versions, Excel files, very large files and the DuckDB backend are not
  covered by cases.
- Explanation usefulness is not judged (no human or model grader).
- Workspace isolation is proven by the integration tests, not by evaluation cases.
