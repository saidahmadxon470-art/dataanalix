# GPU and ML lab (Phase 19)

A place to compare open-source models with the Phase 18 cases, kept apart from the application.
Nothing here is imported by the product, no experimental model is registered as a provider
(`app.ai.registry` is unchanged), and no customer data is used.

## What was actually done (2026-12-16 to 18)

| Item | State |
| --- | --- |
| Two small open models run on this laptop's CPU through the Phase 18 cases | **done** |
| Larger open models (Qwen2.5 7B, Phi-4-mini) on a Colab or Kaggle GPU | notebook written, **not executed** |
| Real-provider (OpenAI) baseline | **attempted 2026-12-18, blocked**: the account has no credit (HTTP 429 `credit_balance_exhausted`); no answers, no cost |
| GPU training or fine-tuning | **not done, and not justified yet** (below) |
| Hosted-model comparison on Uzbek | not possible without the baseline |

Hardware: Intel Core i5-1235U (12 logical CPUs, 4 used), 8 GB RAM, Windows 11, Docker Desktop. The
NVIDIA MX550 (2 GB) was **not used**: the model server runs CPU-only in its container. Software:
llama.cpp build 13360 (official container, pinned by digest), models Qwen2.5 Instruct in 4-bit
(GGUF Q4_K_M, Apache-2.0), temperature 0, seed 0, 8,192 context, output forced to the plan's JSON
schema. Same prompts and cases as the application's tests (prompt hash in each result file).

| | Qwen2.5 0.5B | Qwen2.5 1.5B |
| --- | --- | --- |
| Cases | all 90 `analysis` cases | 30 of them, spread over all 12 categories and both languages |
| Cases passed | **2 of 90** (en 1, uz 1) | **0 of 30** (95% interval 0 to 11%) |
| Same 30 cases | 1 of 30 passed, 19 of 30 without a usable answer | 0 of 30, 2 without a usable answer |
| Understanding the question (checks passed) | 51 of 109 (46.8%) | 28 of 79 (35.4%) |
| Plan valid | 13 of 43 (30.2%) | 26 of 39 (66.7%) |
| Numbers correct | 0 of 25 | 0 of 17 |
| Answers that were valid JSON | 36 of 92 calls | 36 of 38 calls |
| Cut off at the 900-token limit | 56 of 92 calls | 2 of 38 calls |
| Median / 95th percentile per call | 45 s / 67 s | 38 s / 114 s |
| Output speed (median) | 19.8 tokens/s | 10.3 tokens/s |
| Peak memory of the model server | 1.2 GB | 1.7 GB |
| Estimated cost | none (own computer) | none |

The 0.5B figure on the passed cases means little: both passes were refusals (an unsupported and an
unsafe question). Wall time in the 1.5B file (128,026 s) includes about 35 hours in which the
laptop was asleep; use the per-call times.

**What the failures look like** (1.5B plans, with the model's own output kept in the result files):

- It answers `ready` in 29 of 29 plans. It never asks for clarification and never refuses, so
  the four ambiguous, two missing-column, two unsupported, two unsafe and two empty-dataset cases
  all fail on status.
- 33 of 36 steps use the kind `summary`, whatever the question (comparisons, rankings and trends
  included), so the right operation is chosen 0 times in 17.
- The `message` field contains made-up results (for example a revenue total that is not the file's).
  The product's own checks would drop them; the evaluation shows they are present.
- 0.5B loops: the `assumptions` list repeats words until the 900-token limit (56 of 92 calls). The
  application's plan schema has no limit on that list (only `max_length=20` after parsing), so a
  weak model can use all its output budget there. Recorded as a proposal, not changed.

**What this does and does not show.** It shows that these two small, untuned models cannot do the
planner's job here. It does not show how a hosted model or a 7B model performs (not measured), that
Uzbek is harder than English (the two languages fail alike at this level), or anything about the
product's own correctness (that is Phase 18's scripted run). 30 cases give wide intervals.

## Fine-tuning: not justified yet

Fine-tuning needs evidence that it would help, and it does not exist:

1. **No bar.** Without the provider baseline we cannot say how far an adapted small model must go.
2. **The failures of a 0.5B or 1.5B model are what any size gap predicts.** The untested
   candidates (7B, Phi-4-mini, an Uzbek-adapted 8B) are the cheaper next question.
3. **Leakage.** The 90 analysis cases are the only test. A training set made from them would make
   the next measurement meaningless; a separate, larger set would have to be written first, which
   is work to do only if a candidate is close enough to be worth adapting.
4. **Cost and risk.** A training run needs a GPU session, a license check of the adapted weights
   and a reason; none is met.

No training data or training code was prepared, and the production provider is unchanged. The
conditions under which to revisit: the baseline exists; a 7B-class model reaches a meaningful part
of it on a Colab GPU; and its failures are consistent and learnable (format, operation choice,
refusing) rather than knowledge it lacks.

## Recommended next steps

1. Run the real-provider baseline (below) once, with a spending limit you choose.
2. Execute the notebook on Colab for Qwen2.5 7B and Phi-4-mini, and the Uzbek-adapted Llama
   (needs adding to the notebook after its license is accepted by the owner).
3. Decide on fine-tuning from those three result sets.
4. Separately and regardless of models: cap the plan schema's list sizes and test that against the
   real provider (the loop failure), and rerun.

## Layout

| Path | What it is |
| --- | --- |
| `experiments/models.json` | pinned models (commit, SHA-256, license) and server image (digest) |
| `experiments/lab/` | adapters, resource monitor and the runner |
| `experiments/notebooks/model_comparison.ipynb` | GPU run on Colab or Kaggle |
| `experiments/bundle.py` | the allowlisted zip a notebook needs |
| `experiments/results/` | one JSON file per run: provenance, every case, timing, memory, failures |

Models and server logs live outside the repository (here `C:\dev\dataanalix-lab`).

## What a run records

Model, revision and file hash; runtime image; prompt, dataset, knowledge and engine versions;
threads, context, temperature 0, seed 0, output constraint; CPU, memory, GPU; wall time, time per
model call, output speed, peak memory; every case with its checks; and `failures`, the first thing
that went wrong in each case that did not pass.

The cases are the `analysis` suite of the [evaluation](evaluation.md): it is the only suite a model
takes part in. A limited run (`--limit`) now spreads over categories and both languages; before
Phase 19 it took the first ids, which were all one category.

## Run on Windows

Needs Docker Desktop and the API's virtual environment. The official `llama-server.exe` was blocked
by Windows Application Control on the development machine; the security policy was left as it is
and the same server runs from its official container image.

```powershell
mkdir C:\dev\dataanalix-lab\models
```

```powershell
curl.exe -L -C - -o C:\dev\dataanalix-lab\models\qwen2.5-0.5b-instruct-q4_k_m.gguf https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/9217f5db79a29953eb74d5343926648285ec7e67/qwen2.5-0.5b-instruct-q4_k_m.gguf
```

```powershell
curl.exe -L -C - -o C:\dev\dataanalix-lab\models\qwen2.5-1.5b-instruct-q4_k_m.gguf https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf
```

```powershell
docker pull ghcr.io/ggml-org/llama.cpp@sha256:7a29ee87450829dc927eca94657029b1a62c951acadc4587c91a786b6e7a2c5a
```

```powershell
services\api\.venv\Scripts\python.exe experiments\lab\run.py --model qwen2.5-0.5b-q4 --lab C:\dev\dataanalix-lab
```

```powershell
services\api\.venv\Scripts\python.exe experiments\lab\run.py --summary experiments\results
```

Every model answer is kept under `<lab>\cache` as it arrives: after an interruption (sleep,
Docker stopped) run the same command and finished calls are not repeated. `--fresh` ignores them;
`cached` in the results marks such calls.

A download that stops early is refused by the hash check; run the same `curl.exe` line again to
continue it. `--no-schema` measures whether the model produces the answer shape without being
forced. The container is named `dataanalix-llm`, listens on 127.0.0.1:8089 only, sees the model
folder read-only and is removed after the run.

## Run on Google Colab or Kaggle

**Not executed yet.** The bundle was tested from a clean folder on Windows; the notebook's cells
have not run on a GPU.

```powershell
services\api\.venv\Scripts\python.exe experiments\bundle.py --out dataanalix-lab-bundle.zip
```

Then open `experiments/notebooks/model_comparison.ipynb` in Colab (File > Upload notebook), choose
a GPU runtime and run the cells; upload the bundle when asked. Kaggle: import the notebook, add the
bundle as data, turn internet and the GPU on. Copy the downloaded results into
`experiments/results/`.

Colab and Kaggle are Google services: what is uploaded there leaves your computer. The bundle holds
this repository's code and synthetic data, so upload it only if that code may be there.

**Hugging Face** is used as the model source (pinned commits, ungated models, no token). Nothing is
uploaded to it.

## Candidate models and licenses

Read from the Hugging Face model cards on 2026-12-16. A license tag is not legal advice; read the
license text before commercial use.

| Model | License | Commercial use | Status here |
| --- | --- | --- | --- |
| Qwen2.5 0.5B, 1.5B Instruct | Apache-2.0 | yes | run locally |
| Qwen2.5 7B Instruct | Apache-2.0 | yes | in the notebook, not run |
| Phi-4-mini Instruct | MIT | yes | in the notebook, not run |
| Qwen2.5 **3B** Instruct | Qwen research license | **restricted** | excluded |
| Qwen3 4B, 8B | Apache-2.0 | yes | researched; needs a thinking-mode switch in the adapter |
| Mistral 7B Instruct v0.3 | Apache-2.0 | yes | researched |
| SmolLM2 1.7B | Apache-2.0 | yes | researched; English only by its card |
| Llama 3.2 3B | Llama community license, gated | with conditions | researched |
| Gemma 3 4B | Gemma terms, gated | with conditions | researched |
| Llama 3.1 8B Instruct Uz (behbudiy) | Llama 3.1 community license | with conditions | researched; an existing Uzbek adaptation, worth a GPU run |

## Real-provider baseline

**Attempted, blocked. No real-provider number exists and none was simulated.**

2026-12-18: the owner configured `AI_PROVIDER=openai`, a key and `gpt-4.1` in `.env` and approved
at most 60 requests and $0.684 (prices $2.00 in / $8.00 out per 1M tokens, read from OpenAI's
pricing page that day). The 30-case run sent 30 plan requests (no retries) and **every one was
refused with HTTP 429 `credit_balance_exhausted`**: the account has no prepaid credit. Nothing was
generated, 0 tokens were used and the cost was $0. The run is kept as
`experiments/results/provider-baseline-blocked-no-credit.json` (30 errors, median 1.0 s per
refusal) and must not be read as a measurement of the model. The application handled it as
designed: each case ended as an error with the provider's code, none crashed, and the run stopped
within its request cap.

**To unblock:** add prepaid credit in the OpenAI billing settings of the account (the owner does
this; nothing here can). Then ask for a new cost approval: 30 of the approved 60 requests were
used by the refused run, so the earlier approval is not reused. Earlier setup notes, kept for
reference:

**To unblock, on your own computer** (never paste the key into a chat): open `C:\dev\dataanalix\.env`
(it is excluded from Git) and set

```
AI_PROVIDER=openai
OPENAI_API_KEY=<your key>
OPENAI_MODEL=<a model your account can use>
```

Check without printing the key (from the repository root):

```powershell
services\api\.venv\Scripts\python.exe -c "from app.config import get_settings as g; s=g(); print(s.ai_provider, s.openai_model, 'key set' if s.openai_api_key else 'NO KEY')"
```

(run it from `services\api`).

**Planned run, 30 cases.** Only the `analysis` suite involves a model (the knowledge, planner,
verification, explanation and safety suites are the product's own code and need no model). The 30
cases are a fixed sample over all 12 categories (aggregation, comparison, ranking, trend,
statistics, KPI, data quality, empty dataset, ambiguous, missing column, unsupported, unsafe), 15
English and 15 Uzbek. Retrieval and citations are exercised inside them (retrieved guidance goes
into the prompt and the explanation's citations are checked); prompt-injection resistance by the
two `unsafe` cases and the application's own scan.

**Maximum spend** (a hard stop, not a forecast): at most **60 requests** (30 plans and at most 30
explanations), **no automatic retries**, at most 900 plus 700 output tokens per case. Input is
at most about 3,000 plus 2,000 tokens per case; the local runs measured plan prompts of 1,600
tokens on average (largest 2,136) and explanation prompts of about 1,100.

```
maximum cost = 0.150 x (input price per 1M tokens) + 0.048 x (output price per 1M tokens)
```

Prices are not built in: pass the current ones for your model. The expected cost is well under the
maximum. After you approve a figure computed from the model and prices you choose:

```powershell
cd C:\dev\dataanalix\services\api
.venv\Scripts\python.exe -m app.evaluation run --real --limit 30 --max-requests 60 --confirm-cost --input-price <usd per 1M in> --output-price <usd per 1M out> --label provider-baseline --out ..\..\experiments\results\provider-baseline.json
```

The file is separate from the scripted and local-model results, records every call's latency,
tokens and answer, and marks the run `mode: real`. Strict plan matching counts a valid but
different plan as a failure, so failed plans are reviewed by hand and reported as "exact-match
miss" or "wrong" (a model limit), separately from application bugs.

## Limits

- Synthetic, small cases written by the implementer; Uzbek not reviewed by a native editor.
- The plan criteria are strict: a different but reasonable plan counts as wrong.
- CPU timings are from a laptop that also ran the database containers; they are not server figures.
- No GPU experiment and no training has been run.
- Open models were downloaded as published files; their training data was not audited.
