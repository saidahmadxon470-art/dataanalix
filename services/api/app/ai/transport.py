"""What the adapters share: one JSON request over HTTPS, its retries, and failures in our words.

Only an adapter knows its provider's format. The key is sent in one header and is never put in a
log line, an error or a response. An error body may quote the request, so it is read for its code
only and is never logged or passed on.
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
EMPTY_ACCOUNT = "The AI provider account has no capacity left."


class HttpProvider:
    """The base of an adapter. The adapter says where to ask (`path`), what to send (`_body`) and
    how to read an answer (`_read`: its text, and the tokens the provider counted)."""

    name: str
    path: str

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str,
        timeout: float = 30,
        max_retries: int = 2,
        client: httpx2.AsyncClient | None = None,
        sleep=asyncio.sleep,
    ):
        self.model = model
        self._url = f"{base_url.rstrip('/')}{self.path}"
        self._headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        self._timeout = timeout
        self._retries = max_retries
        self._client = client
        self._sleep = sleep

    def _body(self, request: CompletionRequest) -> dict[str, Any]:
        raise NotImplementedError

    def _read(
        self, data: dict[str, Any], request: CompletionRequest
    ) -> tuple[str, TokenUsage | None]:
        raise NotImplementedError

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
        code = _error_code(response)
        logger.warning("AI provider answered %s (%s)", status, code or "no code")
        if status in (401, 403):
            raise AIMisconfigured()
        if status == 402:
            raise AIMisconfigured(EMPTY_ACCOUNT)
        if status == 404:
            raise AIMisconfigured("The configured AI model was not found.")
        if status == 429:
            if code and ("quota" in code or "balance" in code or "spend" in code):
                raise AIMisconfigured(EMPTY_ACCOUNT)
            raise AIRateLimited(retry_after=_retry_after(response))
        if status in (400, 413, 422):
            raise AIBadRequest()
        if status in (408, 409) or status >= 500:
            error = AIUnavailable("The AI provider had a problem. Try again shortly.")
            error.retry_after = _retry_after(response)
            raise error
        raise AIProviderError()

    def _parse(
        self, data: dict[str, Any], request: CompletionRequest, started: float
    ) -> CompletionResponse:
        text, usage = self._read(data, request)
        if not text:
            raise AIBadResponse()
        if request.json_schema is not None:
            try:
                parsed = json.loads(text)
            except ValueError:
                raise AIBadResponse() from None
            if not isinstance(parsed, dict | list):
                raise AIBadResponse()
        return CompletionResponse(
            text=text,
            provider=self.name,
            model=str(data.get("model") or self.model),
            usage=usage,
            request_id=str(data["id"])[:100] if data.get("id") else None,
            latency_ms=round((time.perf_counter() - started) * 1000),
        )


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
