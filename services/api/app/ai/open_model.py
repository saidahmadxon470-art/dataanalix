"""An open model (Gemma, Qwen) at a host that speaks `POST {base}/chat/completions`: DeepInfra,
Fireworks, Cloudflare, Google for its exam, or llama.cpp on this computer.

The shape of an answer is asked for twice. The host is told to hold the model to the schema, and
the model is shown the schema, because a host that only filters what the model writes leaves it to
guess what the fields are called. Whether a host really does so is measured by the exam
(docs/evaluation.md), not assumed: whoever asks checks every field again.
"""

import json
import re
from typing import Any

from app.ai.base import AIBadResponse, CompletionRequest, TokenUsage
from app.ai.transport import HttpProvider

# Some hosts leave what the model thought in front of its answer (Google does so for Gemma 4). A
# block that never closes means that the answer was cut off before it began.
_THOUGHTS = re.compile(r"\A(?:\s*<(thought|think|thinking)>.*?(?:</\1>|\Z))+", re.DOTALL)
_FENCE = re.compile(r"\A```(?:json)?\s*(.*?)\s*```\Z", re.DOTALL)
_SHAPE = (
    "\n\nAnswer with one JSON object and nothing else, written without line breaks or extra"
    " spaces. Inside a text, quote with ' and never with \". It must follow this JSON Schema:\n"
)


class OpenModelProvider(HttpProvider):
    name = "open_model"
    path = "/chat/completions"

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str,
        *,
        reasoning: str | None = None,
        force_schema: bool = True,
        **options,
    ):
        """`reasoning` is sent as `reasoning_effort`, in the host's own words. `force_schema=False`
        is for a host that refuses `response_format`: the model is still shown the schema."""
        super().__init__(api_key, model, base_url, **options)
        self._reasoning = reasoning
        self._force_schema = force_schema

    def _body(self, request: CompletionRequest) -> dict[str, Any]:
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        body: dict[str, Any] = {"model": self.model, "messages": messages}
        if request.max_output_tokens:
            body["max_tokens"] = request.max_output_tokens
        # The caller's temperature (0) is left out on purpose. The makers of open models advise
        # against it, and at 0 Gemma 4 repeated one word until it was cut off. Without the field a
        # host is free to use the settings that came with the model.
        if self._reasoning:
            body["reasoning_effort"] = self._reasoning
        if request.json_schema is not None:
            shape = json.dumps(request.json_schema, separators=(",", ":"), ensure_ascii=False)
            messages[0]["content"] += _SHAPE + shape
            if self._force_schema:
                body["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": request.schema_name,
                        "schema": request.json_schema,
                        "strict": True,
                    },
                }
        return body

    def _read(
        self, data: dict[str, Any], request: CompletionRequest
    ) -> tuple[str, TokenUsage | None]:
        try:
            choice = data["choices"][0]
            finish, message = choice.get("finish_reason"), choice["message"]
            content, refusal = message.get("content") or "", message.get("refusal")
        except (KeyError, IndexError, TypeError, AttributeError):
            raise AIBadResponse() from None
        if finish == "length":
            raise AIBadResponse("The AI provider did not finish its answer.")
        # Google adds its reason: "content_filter: RECITATION".
        if str(finish).startswith("content_filter") or refusal:
            raise AIBadResponse("The AI provider declined to answer.")
        if not isinstance(content, str):
            raise AIBadResponse()
        text = _THOUGHTS.sub("", content).strip()
        if request.json_schema is not None and (fenced := _FENCE.match(text)):
            text = fenced[1]
        return text, _usage(data.get("usage"))


def _usage(usage: Any) -> TokenUsage | None:
    """What the host counted. The answer is everything that is not the question, because a host
    may count the thoughts in the total only."""
    try:
        asked, written = int(usage["prompt_tokens"]), int(usage["completion_tokens"])
        whole = int(usage.get("total_tokens") or 0)
        return TokenUsage(input_tokens=asked, output_tokens=max(written, whole - asked))
    except (KeyError, TypeError, ValueError):
        return None
