"""OpenAI through the Responses API (POST {base}/responses).

Only this file knows OpenAI's wire format. Requests ask OpenAI not to store the exchange
(`store: false`); customer data is not used for training by this application.
"""

from typing import Any

from app.ai.base import AIBadResponse, CompletionRequest, TokenUsage
from app.ai.transport import HttpProvider


class OpenAIProvider(HttpProvider):
    name = "openai"
    path = "/responses"

    def __init__(
        self, api_key: str, model: str, base_url: str = "https://api.openai.com/v1", **options
    ):
        super().__init__(api_key, model, base_url, **options)

    def _body(self, request: CompletionRequest) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self.model,
            "input": [{"role": m.role, "content": m.content} for m in request.messages],
            "store": False,
        }
        if request.max_output_tokens:
            body["max_output_tokens"] = request.max_output_tokens
        if request.temperature is not None:
            body["temperature"] = request.temperature
        if request.json_schema is not None:
            body["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": request.schema_name,
                    "schema": request.json_schema,
                    "strict": True,
                }
            }
        return body

    def _read(
        self, data: dict[str, Any], request: CompletionRequest
    ) -> tuple[str, TokenUsage | None]:
        if data.get("status") not in (None, "completed"):
            raise AIBadResponse("The AI provider did not finish its answer.")
        return _output_text(data), _usage(data.get("usage"))


def _output_text(data: dict[str, Any]) -> str:
    """The assistant's text. A refusal or a tool call is not text."""
    parts = []
    for item in data.get("output") or []:
        if not isinstance(item, dict) or item.get("type") != "message":
            continue
        for part in item.get("content") or []:
            if isinstance(part, dict) and part.get("type") == "refusal":
                raise AIBadResponse("The AI provider declined to answer.")
            if isinstance(part, dict) and part.get("type") == "output_text":
                parts.append(str(part.get("text", "")))
    return "".join(parts).strip()


def _usage(usage: Any) -> TokenUsage | None:
    if not isinstance(usage, dict):
        return None
    try:
        return TokenUsage(
            input_tokens=int(usage.get("input_tokens", 0)),
            output_tokens=int(usage.get("output_tokens", 0)),
        )
    except (TypeError, ValueError):
        return None
