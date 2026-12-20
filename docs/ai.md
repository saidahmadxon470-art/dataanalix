# AI integration (Phase 13)

The foundation only: a provider adapter, a service that limits and records calls, and a
connection check. There is **no AI chat, planner or analyst** yet (later phases); nothing in the
product pretends otherwise.

## Layers

| Layer | File | Knows about |
| --- | --- | --- |
| Contract | `app/ai/base.py` | `AIProvider`, requests (messages, optional JSON schema), responses (text, token usage, ids), and a small set of errors |
| Adapter | `app/ai/openai.py` | OpenAI's Responses API wire format, retries, error translation. Nothing else knows it |
| Disabled | `app/ai/disabled.py` | The default (`AI_PROVIDER=none`): refuses, never invents output |
| Registry | `app/ai/registry.py` | `AI_PROVIDER` name to adapter. Add a provider here |
| Service | `app/ai/service.py` | Who may call, input size, per-user request limit, usage record |
| Endpoints | `app/routes/ai.py` | `GET /ai/status`, `POST /ai/check` |
| Web | `components/ai-connection.tsx`, `actions/ai.ts` | Settings card: status and a real test, with loading, error and retry states |

To add Anthropic or another provider: write an adapter that implements `AIProvider` and raises
the errors in `base.py`, register it, add its settings. No caller changes.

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
runaway cost, not product quotas. With `AI_PROVIDER=openai` and a missing key or model the API
refuses to start and names the settings (never a value).

## Behaviour

- Requests use the Responses API with `store: false`. Customer data is not used to train models
  by this application, and OpenAI's documentation says API data is not used for training by
  default.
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
`python services/api/tests/fake_openai_server.py` is a local stand-in for OpenAI for trying the
screens without a key.

## Limits of what was verified

Automated tests use fake servers and a fake provider only. **No call to the real OpenAI API was
made**, so the request and response shapes follow OpenAI's published reference as read during
this phase but are confirmed against the real service only when you add a key and press "Test
connection" in Settings.
