"""AI endpoints against the real database, with a fake provider: no network, no paid call."""

import pytest
from test_preview_api import api, cache_dir  # noqa: F401  (fixtures)

from app.ai.base import (
    AIBadResponse,
    AIRateLimited,
    CompletionResponse,
    TokenUsage,
)
from app.ai.service import AIService

pytestmark = pytest.mark.integration
V1 = "/api/v1/ai"


class Fake:
    name, model = "fake", "fake-1"

    def __init__(self, text='{"ok": true}', error=None):
        self.text, self.error, self.calls = text, error, 0

    async def complete(self, request):
        self.calls += 1
        if self.error:
            raise self.error
        return CompletionResponse(
            text=self.text,
            provider="fake",
            model="fake-1",
            usage=TokenUsage(input_tokens=11, output_tokens=4),
            request_id="req_1",
            latency_ms=12,
        )


@pytest.fixture
def use(api, monkeypatch):  # noqa: F811
    def install(provider, per_minute=20):
        service = AIService(
            provider,
            api.app.state.database,
            api.app.state.meter,
            max_input_chars=1000,
            max_output_tokens=100,
            requests_per_minute=per_minute,
        )
        monkeypatch.setattr(api.app.state, "ai", service)
        return provider

    return install


def usage(admin, user_id):
    return admin.run(
        "select event_type, quantity, workspace_id, metadata from public.usage_events"
        " where user_id = :u order by created_at",
        u=user_id,
    )


def check(api, tree, workspace=None):  # noqa: F811
    return api.post(
        f"{V1}/check",
        json={"workspace_id": workspace or tree.workspace["id"]},
        headers=tree.user.headers,
    )


def test_status_says_whether_ai_is_configured_and_needs_sign_in(api, make_tree, use):  # noqa: F811
    tree = make_tree()
    assert api.get(f"{V1}/status").status_code == 401
    assert api.get(f"{V1}/status", headers=tree.user.headers).json() == {
        "available": False,
        "provider": None,
        "model": None,
        "models": [],
        "free_service": False,
    }
    use(Fake())
    shown = api.get(f"{V1}/status", headers=tree.user.headers).json()
    assert shown == {
        "available": True,
        "provider": "fake",
        "model": "fake-1",
        "models": ["fake-1"],
        "free_service": False,
    }


def test_without_a_provider_the_check_is_unavailable_and_records_nothing(api, admin, make_tree):  # noqa: F811
    tree = make_tree()
    response = check(api, tree)
    assert response.status_code == 503 and response.json()["error"]["code"] == "ai_unavailable"
    assert usage(admin, tree.user.id) == []


def test_a_check_makes_one_call_and_records_metadata_only(api, admin, make_tree, use):  # noqa: F811
    tree = make_tree()
    fake = use(Fake())
    response = check(api, tree)
    assert response.status_code == 200, response.text
    assert response.json() == {
        "ok": True,
        "provider": "fake",
        "model": "fake-1",
        "latency_ms": 12,
        "input_tokens": 11,
        "output_tokens": 4,
    }
    assert fake.calls == 1
    rows = usage(admin, tree.user.id)
    assert len(rows) == 1
    kind, quantity, workspace, metadata = rows[0]
    assert (kind, int(quantity), str(workspace)) == ("ai_completion", 15, tree.workspace["id"])
    assert metadata["status"] == "ok" and metadata["provider"] == "fake"
    assert (metadata["input_tokens"], metadata["output_tokens"]) == (11, 4)
    assert metadata["purpose"] == "connection_check" and metadata["request_id"] == "req_1"
    text = str(metadata)
    assert "connection check" not in text and "Return" not in text  # no prompt text


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (AIRateLimited(), 429, "ai_rate_limited"),
        (AIBadResponse(), 502, "ai_bad_response"),
        (RuntimeError("sk-leak"), 502, "ai_failed"),
    ],
)
def test_provider_failures_are_safe_errors_and_are_recorded(
    api,  # noqa: F811
    admin,
    make_tree,
    use,
    error,
    status,
    code,  # noqa: F811
):
    tree = make_tree()
    use(Fake(error=error))
    response = check(api, tree)
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)
    assert "sk-leak" not in response.text
    metadata = usage(admin, tree.user.id)[0][3]
    assert metadata["status"] == "error" and metadata["error_code"] == code


def test_an_answer_that_is_not_the_check_is_refused(api, make_tree, use):  # noqa: F811
    tree = make_tree()
    use(Fake(text="hello"))
    assert check(api, tree).json()["error"]["code"] == "ai_bad_response"


def test_a_workspace_that_is_not_yours_is_not_found_and_not_called(api, admin, make_tree, use):  # noqa: F811
    mine, theirs = make_tree(), make_tree()
    fake = use(Fake())
    response = check(api, mine, workspace=theirs.workspace["id"])
    assert response.status_code == 404
    assert fake.calls == 0 and usage(admin, mine.user.id) == []
    assert usage(admin, theirs.user.id) == []
    assert api.post(f"{V1}/check", json={"workspace_id": theirs.workspace["id"]}).status_code == 401
    assert check(api, mine, workspace="not-a-uuid").status_code == 422


def test_each_user_is_limited_and_the_limit_is_not_shared(api, make_tree, use):  # noqa: F811
    one, two = make_tree(), make_tree()
    use(Fake(), per_minute=2)
    assert [check(api, one).status_code for _ in range(3)] == [200, 200, 429]
    assert check(api, one).json()["error"]["code"] == "ai_too_many_requests"
    assert check(api, two).status_code == 200


def test_usage_is_the_users_own_and_cannot_be_forged(api, admin, make_tree, use):  # noqa: F811
    mine, theirs = make_tree(), make_tree()
    use(Fake())
    assert check(api, mine).status_code == 200
    assert len(usage(admin, mine.user.id)) == 1 and usage(admin, theirs.user.id) == []
    # The Data API role cannot add usage, so the numbers cannot be invented.
    import httpx2
    from helpers import SUPABASE_URL

    forged = httpx2.post(
        f"{SUPABASE_URL}/rest/v1/usage_events",
        headers=mine.user.data_api_headers,
        json={"user_id": mine.user.id, "event_type": "ai_completion", "quantity": 0},
    )
    assert forged.status_code in (401, 403)
