"""Security pieces that need no database: the limiter and the headers."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from helpers import make_settings

from app.main import create_app
from app.ratelimit import RateLimiter


def test_the_limiter_counts_per_user_inside_a_window_only():
    now = [0.0]
    limiter = RateLimiter(3, window=60, clock=lambda: now[0])
    first, second = uuid4(), uuid4()
    assert [limiter.allow(first) for _ in range(4)] == [True, True, True, False]
    assert limiter.allow(second)  # someone else is not affected
    now[0] = 61
    assert limiter.allow(first)  # the window passed


def test_the_limiter_forgets_users_who_went_quiet():
    now = [0.0]
    limiter = RateLimiter(5, window=60, clock=lambda: now[0])
    for _ in range(1000):
        limiter.allow(uuid4())
    assert len(limiter._calls) == 1000
    now[0] = 120
    limiter.allow(uuid4())
    assert len(limiter._calls) == 1  # memory does not grow with every visitor ever seen


@pytest.mark.parametrize("value", [0, 9, -1])
def test_a_limit_too_small_to_use_the_app_is_refused_at_start(value):
    with pytest.raises(ValueError):
        make_settings(api_requests_per_minute=value)


def test_headers_are_on_every_answer_and_the_policy_is_strict():
    with TestClient(create_app(make_settings())) as client:
        for response in (client.get("/api/v1/health"), client.get("/api/v1/nothing")):
            assert response.headers["x-content-type-options"] == "nosniff"
            assert response.headers["x-frame-options"] == "DENY"
            assert response.headers["cache-control"] == "no-store"
            assert response.headers["content-security-policy"] == (
                "default-src 'none'; frame-ancestors 'none'"
            )


def test_only_the_development_documentation_is_exempt_from_the_policy():
    with TestClient(create_app(make_settings())) as client:
        docs = client.get("/docs")
        assert docs.status_code == 200
        assert "content-security-policy" not in docs.headers
        assert docs.headers["x-content-type-options"] == "nosniff"
