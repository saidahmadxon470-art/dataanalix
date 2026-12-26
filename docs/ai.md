# AI integration (Phase 13)

The foundation only: a provider adapter, a service that limits and records calls, and a
connection check. There is **no AI chat, planner or analyst** yet (later phases); nothing in the
product pretends otherwise.

## Layers

| Layer | File | Knows about |
| --- | --- | --- |
| Contract | `app/ai/base.py` | `AIProvider`, requests (messages, optional JSON schema), responses (text, token usage, ids), and a small set of errors |
| Transport | `app/ai/transport.py` | What the adapters share: one JSON request over HTTPS, timeouts, retries, error translation |
| Adapters | `app/ai/openai.py`, `app/ai/open_model.py` | One wire format each: OpenAI's Responses API, and `/chat/completions`, which hosts of open models speak. Nothing else knows them |
| Disabled | `app/ai/disabled.py` | The default (`AI_PROVIDER=none`): refuses, never invents output |
| Registry | `app/ai/registry.py` | `AI_PROVIDER` name to adapter. Add a provider here |
| Service | `app/ai/service.py` | Who may call, input size, per-user request limit, usage record |
| Endpoints | `app/routes/ai.py` | `GET /ai/status`, `POST /ai/check` |
| Web | `components/ai-connection.tsx`, `actions/ai.ts` | Settings card: status and a real test, with loading, error and retry states |

To add Anthropic or another provider: write an adapter on `HttpProvider` that says where to ask, what
to send and how to read an answer, register it, add its settings. No caller changes.

## Setup

Set in `.env` (never commit it; the key stays on the server):

```
AI_PROVIDER=openai
OPENAI_API_KEY=...        # server only
OPENAI_MODEL=...          # a model your account may use; no default is assumed
```

Optional: `OPENAI_BASE_URL` (https only; plain http only to this machine), `AI_TIMEOUT_SECONDS` (30),
`AI_MAX_RETRIES` (2), `AI_MAX_INPUT_CHARS` (20000), `AI_MAX_OUTPUT_TOKENS` (1000),
`AI_REQUESTS_PER_MINUTE` (20 per user). The last four are technical guards against loops and
runaway cost, not product quotas. When a setting that the chosen provider needs is missing, the API
refuses to start and names it (never a value).

### An open model

Gemma, Qwen and others, at a host that answers at `<address>/chat/completions` (added 2026-12-25). Two
Gemma models have taken [the exam](ml-lab.md#the-exam-at-a-free-host) through it; Gemma 4 31B is the one
to go on with:

```
AI_PROVIDER=open_model
OPEN_MODEL_BASE_URL=...    # https; the part before /chat/completions
OPEN_MODEL_API_KEY=...     # server only
OPEN_MODEL_NAME=...        # as the host writes it
OPEN_MODEL_REASONING=...   # optional: how much it may think first, in the host's own words
```

| Host | `OPEN_MODEL_BASE_URL` | To switch thinking off |
| --- | --- | --- |
| [DeepInfra](https://docs.deepinfra.com/chat/overview) | `https://api.deepinfra.com/v1/openai` | [`none`](https://docs.deepinfra.com/chat/reasoning) |
| [Fireworks](https://docs.fireworks.ai/api-reference/post-chatcompletions) | `https://api.fireworks.ai/inference/v1` | see its page for the model |

- Leave thinking off: thoughts count towards the 900 tokens a plan may have, so a model that thinks
  is cut off before it answers.
- **The shape of an answer is asked for twice**: in `response_format`, so that a host which can do so
  holds the model to it, and in the instructions, because the model does not see `response_format`.
  Either way the application checks every field again.
- **No temperature is sent.** Gemma's makers name [one setting for every
  use](https://gemma.ai/models/gemma-4/model-card/) (temperature 1.0, top_p 0.95, top_k 64), and a host
  that is told nothing is free to use it. At 0, which we ask OpenAI for, Gemma 4 26B repeated a word until it was
  cut off; [others met the same](https://discuss.ai.google.dev/t/gemma-4-repeating-output/175553). So the
  same question may be answered in other words the next time.
- Thoughts that a host leaves in front of the answer (`<thought>`, `<think>`) and a surrounding code
  fence are removed. An answer that was cut off is an error.
- Tokens are the host's own count; thoughts count as written.
- **The host sees questions, column names and calculated results.** Read what it does with them, and
  tell the users, before switching it on. The API refuses to start with Google's address
  (`generativelanguage.googleapis.com`): Google offers Gemma
  [free of charge only](https://aistudio.google.com/docs/pricing.md.txt), and what is sent to its unpaid
  services [people may read](https://aistudio.google.com/docs/terms) and its products learn from.

## Behaviour

- OpenAI is asked with `store: false`. Customer data is not used to train models by this application,
  and OpenAI's documentation says API data is not used for training by default.
- Retried with backoff (honouring `Retry-After`): timeouts, connection failures, 429, 5xx.
  Not retried: bad key, unknown model, empty account, invalid request.
- Errors reach the user as stable codes (`ai_unavailable`, `ai_misconfigured`, `ai_rate_limited`,
  `ai_timeout`, `ai_bad_request`, `ai_bad_response`, `ai_failed`, `ai_input_too_large`,
  `ai_too_many_requests`) with translated messages. Provider text is never passed on or logged.
- An unfinished, empty, refused or (for structured requests) non-JSON answer is an error, not a
  result.
- User content is data: it goes only into the `user` message, never into instructions, and no
  AI output is executed.

## Usage records

Every call, including failed ones, adds a row to `usage_events`: `event_type = 'ai_completion'`,
`quantity` = total tokens, and `metadata` with provider, model, purpose, status, error code,
input/output tokens, latency and the provider's request id. Prompts and answers are never
stored. Since Phase 21 a call is *reserved* before it runs (limits are checked then), then
*settled* with the provider's real numbers or *released* if the provider never processed it. A
user cannot add or hide usage; a user reads their own. Limits, counting rules and cost are in
[usage.md](usage.md).

The analyst built on this layer is described in [analyst.md](analyst.md). `AI_EXPLAIN_RESULTS`
(default true) decides whether calculated results are sent to the provider for an explanation.
`python services/api/tests/fake_openai_server.py` is a local stand-in for OpenAI and for a host of open
models, for trying the screens without a key.

## Limits of what was verified

Automated tests use fake servers and a fake provider only.

- **An open model:** two models at one host, Google, answered 314 requests about invented tables
  on 2026-12-25 ([results](ml-lab.md#the-exam-at-a-free-host)). DeepInfra and Fireworks were not asked:
  their addresses and words follow their documentation.
- **OpenAI: no answer yet.** It refused 30 requests on 2026-12-18 because the account was empty, so the
  shapes of requests and answers follow the published reference.

A key and "Test connection" in Settings confirm one host and one model.
