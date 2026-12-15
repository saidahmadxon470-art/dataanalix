"""OpenAI through the Responses API (POST {base}/responses).

Only this file knows OpenAI's wire format. The key is sent in one header and is never put in
a log line, an error or a response. Requests ask OpenAI not to store the exchange
(`store: false`); customer data is not used for training by this application.
"""

import asyncio
import json
import logging
import random
import time
from typing import Any

import httpx2

from app.ai.base import (
    AIBadRequest,
    AIBadResponse,
    AIMisconfigured,
    AIProviderError,
    AIRateLimited,
    AITimeout,
    AIUnavailable,
    CompletionRequest,
    CompletionResponse,
    TokenUsage,
)

logger = logging.getLogger("dataanalix.ai")
MAX_BACKOFF = 8.0  # seconds; also the longest Retry-After that is honoured


class OpenAIProvider:
    name = "openai"

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 30,
        max_retries: int = 2,
        client: httpx2.AsyncClient | None = None,
        sleep=asyncio.sleep,
    ):
        self.model = model
        self._url = f"{base_url.rstrip('/')}/responses"
        self._headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        self._timeout = timeout
        self._retries = max_retries
        self._client = client
        self._sleep = sleep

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

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        body = self._body(request)
        started = time.perf_counter()
        attempt = 0
        while True:
            try:
                return self._parse(await self._post(body), request, started)
            except AIProviderError as exc:
                if not exc.retryable or attempt >= self._retries:
                    raise
                delay = min(exc.retry_after or 0.5 * 2**attempt, MAX_BACKOFF)
                await self._sleep(delay + random.uniform(0, 0.25))  # noqa: S311
                attempt += 1

    async def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        try:
            if self._client is not None:
                response = await self._client.post(
                    self._url, headers=self._headers, json=body, timeout=self._timeout
                )
            else:
                async with httpx2.AsyncClient() as client:
                    response = await client.post(
                        self._url, headers=self._headers, json=body, timeout=self._timeout
                    )
        except httpx2.TimeoutException:
            raise AITimeout() from None
        except httpx2.HTTPError:
            raise AIUnavailable("The AI provider could not be reached.") from None
        return self._check(response)

    def _check(self, response: httpx2.Response) -> dict[str, Any]:
        status = response.status_code
        if status == 200:
            try:
                data = response.json()
            except ValueError:
                raise AIBadResponse() from None
            if not isinstance(data, dict):
                raise AIBadResponse()
            return data
        # The error body is read for its code only. It may quote the request, so it is
        # never logged or passed on.
        code = _error_code(response)
        logger.warning("AI provider answered %s (%s)", status, code or "no code")
        if status in (401, 403):
            raise AIMisconfigured()
        if status == 404:
            raise AIMisconfigured("The configured AI model was not found.")
        if status == 429:
            if code and ("quota" in code or "balance" in code or "spend" in code):
                raise AIMisconfigured("The AI provider account has no capacity left.")
            raise AIRateLimited(retry_after=_retry_after(response))
        if status in (400, 413, 422):
            raise AIBadRequest()
        if status in (408, 409, 500, 502, 503, 504):
            error = AIUnavailable("The AI provider had a problem. Try again shortly.")
            error.retry_after = _retry_after(response)
            raise error
        raise AIProviderError()

    def _parse(
        self, data: dict[str, Any], request: CompletionRequest, started: float
    ) -> CompletionResponse:
        if data.get("status") not in (None, "completed"):
            raise AIBadResponse("The AI provider did not finish its answer.")
        text = _output_text(data)
        if not text:
            raise AIBadResponse()
        if request.json_schema is not None:
            try:
                parsed = json.loads(text)
            except ValueError:
                raise AIBadResponse() from None
            if not isinstance(parsed, dict | list):
                raise AIBadResponse()
        usage = data.get("usage")
        tokens = None
        if isinstance(usage, dict):
            try:
                tokens = TokenUsage(
                    input_tokens=int(usage.get("input_tokens", 0)),
                    output_tokens=int(usage.get("output_tokens", 0)),
                )
            except (TypeError, ValueError):
                tokens = None
        return CompletionResponse(
            text=text,
            provider=self.name,
            model=str(data.get("model") or self.model),
            usage=tokens,
            request_id=str(data["id"])[:100] if data.get("id") else None,
            latency_ms=round((time.perf_counter() - started) * 1000),
        )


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


def _error_code(response: httpx2.Response) -> str | None:
    try:
        error = response.json().get("error")
        code = error.get("code") if isinstance(error, dict) else None
        return str(code)[:80] if code else None
    except (ValueError, AttributeError):
        return None


def _retry_after(response: httpx2.Response) -> float | None:
    try:
        return max(0.0, float(response.headers.get("retry-after", "")))
    except ValueError:
        return None
