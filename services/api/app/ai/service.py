"""The AI service the rest of the application calls.

It adds what no provider adapter should: who may call, how often, how much, and a record of
what it cost. The provider underneath can be replaced without changing any caller.

What is recorded in `usage_events` is metadata only (provider, model, token counts, time,
outcome, the purpose). Prompts and answers are never stored here or written to a log.

Accounting (Phase 21): before the provider is called, the call is reserved against the user's
daily and monthly limits with an upper-bound estimate of its tokens; afterwards the reservation
is settled with what the provider reported (or released when the provider did nothing). See
docs/usage.md for how failed and cancelled calls are counted.
"""

import logging
import threading
import time
from collections import deque
from uuid import UUID

import anyio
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
from app.usage.meter import AI, Cost, Meter, Reservation

logger = logging.getLogger("dataanalix.ai")
# The provider refused or never started the work, so there was nothing to pay for. Every other
# failure (a timeout, an unusable answer, an adapter error, a cancelled call) may have been
# processed and billed: the request still counts, but no tokens are invented for it.
NOT_PROCESSED = frozenset(
    {"ai_unavailable", "ai_misconfigured", "ai_bad_request", "ai_rate_limited"}
)
CHARS_PER_TOKEN = 3  # a deliberately low figure: an estimate of the input must not be too small


def estimate_tokens(request: CompletionRequest, max_output: int) -> int:
    """An upper bound reserved before the call and replaced by the provider's own count."""
    chars = sum(len(m.content) for m in request.messages)
    if request.json_schema:
        chars += len(str(request.json_schema))
    return -(-chars // CHARS_PER_TOKEN) + max_output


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
        meter: Meter | None = None,
        *,
        max_input_chars: int,
        max_output_tokens: int,
        requests_per_minute: int,
    ):
        self.provider = provider
        self._database = database
        self._meter = meter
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
        reservation = await self._reserve(principal, workspace_id, purpose, request)
        try:
            response = await self.provider.complete(request)
        except AIProviderError as exc:
            await self._finish(principal, reservation, purpose, None, exc.code)
            raise AIRejected(exc.code) from None
        except anyio.get_cancelled_exc_class():
            # The caller went away. The provider may have done the work: the request counts.
            with anyio.CancelScope(shield=True):
                await self._finish(principal, reservation, purpose, None, "cancelled")
            raise
        except Exception as exc:
            # An adapter bug must not leak vendor text; only its type is logged.
            logger.error("AI adapter failed: %s", type(exc).__name__)
            await self._finish(principal, reservation, purpose, None, "ai_failed")
            raise AIRejected("ai_failed") from None
        await self._finish(principal, reservation, purpose, response, None)
        return response

    async def _own_workspace(self, principal: Principal, workspace_id: UUID) -> None:
        def check() -> None:
            assert self._database is not None
            with self._database.session(principal) as db:
                workspaces.get(db, workspace_id)

        await to_thread.run_sync(check)

    async def _reserve(
        self, principal, workspace_id, purpose: str, request: CompletionRequest
    ) -> Reservation | None:
        """Takes the call's share of the user's limits, or raises (nothing is charged)."""
        if self._meter is None:
            return None
        meter = self._meter
        estimate = estimate_tokens(request, request.max_output_tokens or self._max_output)
        metadata = {
            "provider": self.provider.name,
            "model": self.provider.model,
            "purpose": purpose[:60],
            "status": "pending",
            "tokens_reserved": estimate,
        }
        return await to_thread.run_sync(
            lambda: meter.reserve(
                principal, AI, quantity=estimate, workspace_id=workspace_id, metadata=metadata
            )
        )

    async def _finish(self, principal, reservation, purpose, response, error) -> None:
        """Losing the record must not hide an answer that was already paid for."""
        if reservation is None or self._meter is None:
            return
        meter = self._meter
        usage = response.usage if response else None
        provider = self.provider.name
        model = response.model if response else self.provider.model

        def write() -> None:
            if error in NOT_PROCESSED:
                meter.release(
                    reservation,
                    principal,
                    reason=error,
                    metadata={"status": "error", "error_code": error},
                )
                return
            if error:
                # May have been processed; what it used is unknown, so no tokens are counted.
                meter.settle(
                    reservation,
                    principal,
                    quantity=0,
                    metadata={"status": "error", "error_code": error},
                    cost=Cost(provider, model, None, None),
                )
                return
            meter.settle(
                reservation,
                principal,
                # Without the provider's count the reserved estimate stays as the charge to the
                # quota (never to the totals shown as used tokens): see `tokens_estimated`.
                quantity=(usage.input_tokens + usage.output_tokens) if usage else None,
                metadata={
                    "status": "ok",
                    "model": model,
                    "input_tokens": usage.input_tokens if usage else None,
                    "output_tokens": usage.output_tokens if usage else None,
                    "tokens_estimated": usage is None,
                    "latency_ms": response.latency_ms,
                    "request_id": response.request_id,
                },
                cost=Cost(
                    provider,
                    model,
                    usage.input_tokens if usage else None,
                    usage.output_tokens if usage else None,
                ),
                request_id=response.request_id,
            )

        try:
            await to_thread.run_sync(write)
        except Exception as exc:
            logger.error("Could not record AI usage: %s", type(exc).__name__)
