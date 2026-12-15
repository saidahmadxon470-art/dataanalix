"""The AI service the rest of the application calls.

It adds what no provider adapter should: who may call, how often, how much, and a record of
what it cost. The provider underneath can be replaced without changing any caller.

What is recorded in `usage_events` is metadata only (provider, model, token counts, time,
outcome, the purpose). Prompts and answers are never stored here or written to a log.
"""

import json
import logging
import threading
import time
from collections import deque
from uuid import UUID

from anyio import to_thread

from app.ai.base import (
    AIProvider,
    AIProviderError,
    CompletionRequest,
    CompletionResponse,
)
from app.db.database import Database
from app.errors import AIRejected
from app.models import Principal
from app.services import workspaces

logger = logging.getLogger("dataanalix.ai")
EVENT_TYPE = "ai_completion"


class RateLimiter:
    """At most `limit` calls per user in any `window` seconds. In memory, per process."""

    def __init__(self, limit: int, window: float = 60.0, clock=time.monotonic):
        self._limit, self._window, self._clock = limit, window, clock
        self._calls: dict[UUID, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, user_id: UUID) -> bool:
        now = self._clock()
        with self._lock:
            calls = self._calls.setdefault(user_id, deque())
            while calls and now - calls[0] >= self._window:
                calls.popleft()
            if len(calls) >= self._limit:
                return False
            calls.append(now)
            return True


class AIService:
    def __init__(
        self,
        provider: AIProvider,
        database: Database | None,
        *,
        max_input_chars: int,
        max_output_tokens: int,
        requests_per_minute: int,
    ):
        self.provider = provider
        self._database = database
        self._max_input = max_input_chars
        self._max_output = max_output_tokens
        self._limiter = RateLimiter(requests_per_minute)

    @property
    def available(self) -> bool:
        return self.provider.name != "none"

    async def complete(
        self,
        principal: Principal,
        workspace_id: UUID,
        purpose: str,
        request: CompletionRequest,
    ) -> CompletionResponse:
        """One provider call for the caller's own workspace; raises AIRejected on any failure."""
        if sum(len(m.content) for m in request.messages) > self._max_input:
            raise AIRejected("ai_input_too_large")
        if not self.available:
            raise AIRejected("ai_unavailable")
        await self._own_workspace(principal, workspace_id)  # 404 for anyone else's
        if not self._limiter.allow(principal.user_id):
            raise AIRejected("ai_too_many_requests")
        request = request.model_copy(
            update={
                "max_output_tokens": min(
                    request.max_output_tokens or self._max_output, self._max_output
                )
            }
        )
        try:
            response = await self.provider.complete(request)
        except AIProviderError as exc:
            await self._record(principal, workspace_id, purpose, None, exc.code)
            raise AIRejected(exc.code) from None
        except Exception as exc:
            # An adapter bug must not leak vendor text; only its type is logged.
            logger.error("AI adapter failed: %s", type(exc).__name__)
            await self._record(principal, workspace_id, purpose, None, "ai_failed")
            raise AIRejected("ai_failed") from None
        await self._record(principal, workspace_id, purpose, response, None)
        return response

    async def _own_workspace(self, principal: Principal, workspace_id: UUID) -> None:
        def check() -> None:
            assert self._database is not None
            with self._database.session(principal) as db:
                workspaces.get(db, workspace_id)

        await to_thread.run_sync(check)

    async def _record(self, principal, workspace_id, purpose, response, error) -> None:
        """Losing the record must not hide an answer that was already paid for."""
        usage = response.usage if response else None
        metadata = {
            "provider": self.provider.name,
            "model": (response.model if response else self.provider.model),
            "purpose": purpose[:60],
            "status": "error" if error else "ok",
            "error_code": error,
            "input_tokens": usage.input_tokens if usage else None,
            "output_tokens": usage.output_tokens if usage else None,
            "latency_ms": response.latency_ms if response else None,
            "request_id": response.request_id if response else None,
        }
        quantity = (usage.input_tokens + usage.output_tokens) if usage else 0

        def write() -> None:
            assert self._database is not None
            with self._database.session(principal) as db, db.writer():
                db.all(
                    "insert into public.usage_events (user_id, workspace_id, event_type, quantity,"
                    " metadata) values (:user, :workspace, :kind, :quantity,"
                    " cast(:metadata as jsonb))",
                    user=principal.user_id,
                    workspace=workspace_id,
                    kind=EVENT_TYPE,
                    quantity=quantity,
                    metadata=json.dumps(metadata),
                )

        try:
            await to_thread.run_sync(write)
        except Exception as exc:
            logger.error("Could not record AI usage: %s", type(exc).__name__)
