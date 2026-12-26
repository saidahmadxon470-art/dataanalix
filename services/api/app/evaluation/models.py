"""Who plays the model during an evaluation.

`Scripted` answers from the case itself: it tests everything around the model (planner, engine,
verifier, guards) and says nothing about how well a real model understands a question. A real
provider is the same adapter the application uses; its key stays in the server's settings.
"""

import json
import time

from app.ai.base import (
    AIProvider,
    AIUnavailable,
    CompletionRequest,
    CompletionResponse,
    Message,
)
from app.analyst import language, plan, prompts
from app.analyst.service import EXPLAIN_TOKENS, PLAN_TOKENS

PROMPT_SOURCES = (
    prompts.PLAN_SYSTEM,
    json.dumps(plan.PLAN_SCHEMA, sort_keys=True),
    prompts.EXPLAIN_SYSTEM,
    json.dumps(prompts.EXPLAIN_SCHEMA, sort_keys=True),
    prompts.plan_user({}, [], ""),
    prompts.explain_user({"dataset": {}}, "", ""),
    json.dumps(language.NAMES),
)


class Scripted:
    name, model = "scripted", "scripted-1"

    def __init__(self):
        self.next: dict = {}

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        return CompletionResponse(
            text=json.dumps(self.next[request.schema_name]), provider=self.name, model=self.model
        )


class Recorder:
    """Wraps a real provider for a paid run: refuses every request past `max_requests`, so the
    approved number can never be exceeded, and keeps what each call took and returned.
    The questions and data are synthetic, so keeping the answers for review is safe."""

    def __init__(self, provider: AIProvider, max_requests: int):
        self._provider, self.max_requests = provider, max_requests
        self.name, self.model = provider.name, provider.model
        self.calls: list[dict] = []

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        if len(self.calls) >= self.max_requests:
            raise AIUnavailable("The approved request limit was reached.")
        started = time.perf_counter()
        call = {"schema": request.schema_name, "ok": False}
        self.calls.append(call)  # counted before it is sent: a failed request still counts
        try:
            answer = await self._provider.complete(request)
        finally:
            call["ms"] = round((time.perf_counter() - started) * 1000)
        usage = answer.usage
        call |= {
            "ok": True,
            "input_tokens": usage.input_tokens if usage else None,
            "output_tokens": usage.output_tokens if usage else None,
            "answer": answer.text[:4000],
        }
        self.model = answer.model
        return answer


class Meter:
    """Calls a provider and keeps count of what it used."""

    def __init__(self, provider: AIProvider, run):
        self.provider, self._run = provider, run
        self.calls = self.input_tokens = self.output_tokens = 0
        self.model = provider.model

    def ask(self, system: str, user: str, schema: dict, name: str) -> dict:
        tokens = PLAN_TOKENS if name == "analysis_plan" else EXPLAIN_TOKENS
        request = CompletionRequest(
            messages=[
                Message(role="system", content=system),
                Message(role="user", content=user),
            ],
            json_schema=schema,
            schema_name=name,
            max_output_tokens=tokens,
            temperature=0,
        )
        answer = self._run(self.provider.complete(request))
        self.calls += 1
        self.model = answer.model
        if answer.usage:
            self.input_tokens += answer.usage.input_tokens
            self.output_tokens += answer.usage.output_tokens
        return json.loads(answer.text)


def estimated_cost(meter: Meter, input_price: float | None, output_price: float | None):
    """USD from prices per million tokens that the operator supplied; None without them.
    Prices are never built in: they change and differ by model."""
    if input_price is None or output_price is None:
        return None
    return round(
        (meter.input_tokens * input_price + meter.output_tokens * output_price) / 1_000_000, 6
    )
