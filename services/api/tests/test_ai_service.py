"""The AI service: limits, error translation and what is recorded. A fake provider, no network."""

import asyncio
import uuid

import pytest

from app.ai.base import (
    AIRateLimited,
    CompletionRequest,
    CompletionResponse,
    Message,
    TokenUsage,
)
from app.ai.disabled import DisabledProvider
from app.ai.service import AIService, RateLimiter
from app.errors import AIRejected
from app.models import Principal

USER = Principal(user_id=uuid.uuid4())
WORKSPACE = uuid.uuid4()


def ask(text="hi"):
    return CompletionRequest(messages=[Message(role="user", content=text)])


class Fake:
    name, model = "fake", "m"

    def __init__(self, error=None):
        self.error, self.seen = error, []

    async def complete(self, request):
        self.seen.append(request)
        if self.error:
            raise self.error
        return CompletionResponse(
            text="x", provider="fake", model="m", usage=TokenUsage(input_tokens=2, output_tokens=1)
        )


class Recording(AIService):
    """No database: the workspace check passes and records are kept in a list."""

    def __init__(self, provider, **kwargs):
        super().__init__(
            provider,
            None,
            None,
            **{"max_input_chars": 50, "max_output_tokens": 100, "requests_per_minute": 3} | kwargs,
        )
        self.records = []

    async def _own_workspace(self, principal, workspace_id):
        return None

    async def _finish(self, principal, reservation, purpose, response, error):
        self.records.append((purpose, response, error))


def call(service, request=None):
    return asyncio.run(service.complete(USER, WORKSPACE, "test", request or ask()))


def test_a_call_is_clamped_and_recorded():
    fake = Fake()
    service = Recording(fake)
    request = ask().model_copy(update={"max_output_tokens": 5000})
    assert call(service, request).text == "x"
    assert fake.seen[0].max_output_tokens == 100
    assert service.records[0][2] is None and service.records[0][1].usage.output_tokens == 1


def test_too_long_input_is_refused_before_the_provider_is_called():
    fake = Fake()
    with pytest.raises(AIRejected) as caught:
        call(Recording(fake), ask("x" * 51))
    assert caught.value.code == "ai_input_too_large" and fake.seen == []


def test_no_provider_means_unavailable_not_made_up_output():
    service = Recording(DisabledProvider())
    with pytest.raises(AIRejected) as caught:
        call(service)
    assert (caught.value.code, caught.value.status_code) == ("ai_unavailable", 503)
    assert not service.available


def test_a_provider_failure_becomes_a_safe_error_and_is_recorded_as_failed():
    service = Recording(Fake(AIRateLimited()))
    with pytest.raises(AIRejected) as caught:
        call(service)
    assert (caught.value.code, caught.value.status_code) == ("ai_rate_limited", 429)
    assert service.records == [("test", None, "ai_rate_limited")]


def test_an_unexpected_adapter_error_never_leaks_its_text():
    service = Recording(Fake(RuntimeError("sk-secret in here")))
    with pytest.raises(AIRejected) as caught:
        call(service)
    assert caught.value.code == "ai_failed" and "sk-secret" not in caught.value.message


def test_each_user_has_a_request_limit():
    service = Recording(Fake())
    for _ in range(3):
        call(service)
    with pytest.raises(AIRejected) as caught:
        call(service)
    assert caught.value.code == "ai_too_many_requests"


def test_the_limiter_counts_per_user_and_forgets_old_calls():
    now = [0.0]
    limiter = RateLimiter(2, window=60, clock=lambda: now[0])
    a, b = uuid.uuid4(), uuid.uuid4()
    assert limiter.allow(a) and limiter.allow(a) and not limiter.allow(a)
    assert limiter.allow(b)
    now[0] = 61
    assert limiter.allow(a)
