"""The OpenAI adapter against a fake server. No network and no paid call."""

import asyncio
import json
import logging

import httpx2
import pytest
from helpers import make_settings

from app.ai.base import (
    AIBadRequest,
    AIBadResponse,
    AIMisconfigured,
    AIRateLimited,
    AITimeout,
    AIUnavailable,
    CompletionRequest,
    Message,
)
from app.ai.openai import OpenAIProvider
from app.ai.registry import create_provider

KEY = "sk-test-SECRET-1234567890"
ASK = CompletionRequest(messages=[Message(role="user", content="private question")])
OK = {
    "id": "resp_1",
    "status": "completed",
    "model": "m-1",
    "output": [{"type": "message", "content": [{"type": "output_text", "text": "hello"}]}],
    "usage": {"input_tokens": 7, "output_tokens": 3, "total_tokens": 10},
}


def provider(handler, retries=2):
    sleeps: list[float] = []

    async def sleep(seconds):
        sleeps.append(seconds)

    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    adapter = OpenAIProvider(KEY, "m-1", client=client, max_retries=retries, sleep=sleep)
    return adapter, sleeps


def run(adapter, request=ASK):
    return asyncio.run(adapter.complete(request))


def test_a_good_answer_is_parsed_with_usage_and_ids():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx2.Response(200, json=OK)

    answer = run(provider(handler)[0])
    assert (answer.text, answer.provider, answer.request_id) == ("hello", "openai", "resp_1")
    assert (answer.usage.input_tokens, answer.usage.output_tokens) == (7, 3)
    assert seen["url"] == "https://api.openai.com/v1/responses"
    assert seen["auth"] == f"Bearer {KEY}"
    assert seen["body"]["store"] is False and seen["body"]["model"] == "m-1"
    assert seen["body"]["input"] == [{"role": "user", "content": "private question"}]


def test_structured_output_sends_the_schema_and_checks_the_answer():
    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}}
    request = CompletionRequest(
        messages=ASK.messages, json_schema=schema, schema_name="check", max_output_tokens=20
    )
    sent = {}

    def handler(r):
        sent.update(json.loads(r.content))
        text = '{"ok": true}'
        return httpx2.Response(
            200,
            json=OK
            | {"output": [{"type": "message", "content": [{"type": "output_text", "text": text}]}]},
        )

    answer = run(provider(handler)[0], request)
    assert json.loads(answer.text) == {"ok": True}
    assert (
        sent["text"]["format"]["type"] == "json_schema"
        and sent["text"]["format"]["name"] == "check"
    )
    assert sent["max_output_tokens"] == 20

    def not_json(r):
        return httpx2.Response(200, json=OK)  # "hello" is not JSON

    with pytest.raises(AIBadResponse):
        run(provider(not_json)[0], request)


@pytest.mark.parametrize(
    ("status", "error"),
    [(401, AIMisconfigured), (403, AIMisconfigured), (404, AIMisconfigured), (400, AIBadRequest)],
)
def test_errors_that_retrying_cannot_fix_are_not_retried(status, error):
    calls = []

    def handler(request):
        calls.append(1)
        return httpx2.Response(status, json={"error": {"message": "echo private question"}})

    adapter, sleeps = provider(handler)
    with pytest.raises(error) as caught:
        run(adapter)
    assert len(calls) == 1 and sleeps == []
    assert "private question" not in str(caught.value) and KEY not in str(caught.value)


def test_a_rate_limit_waits_as_told_then_succeeds():
    answers = iter(
        [httpx2.Response(429, headers={"retry-after": "3"}), httpx2.Response(200, json=OK)]
    )
    adapter, sleeps = provider(lambda r: next(answers))
    assert run(adapter).text == "hello"
    assert 3 <= sleeps[0] < 3.5


def test_a_rate_limit_that_persists_is_reported_after_the_retries():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx2.Response(429)

    adapter, _ = provider(handler, retries=2)
    with pytest.raises(AIRateLimited):
        run(adapter)
    assert len(calls) == 3


def test_an_empty_account_is_not_retried_and_says_so():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx2.Response(429, json={"error": {"code": "insufficient_quota"}})

    with pytest.raises(AIMisconfigured):
        run(provider(handler)[0])
    assert len(calls) == 1


def test_server_errors_are_retried_and_then_reported_as_unavailable():
    answers = iter([httpx2.Response(503), httpx2.Response(500), httpx2.Response(200, json=OK)])
    assert run(provider(lambda r: next(answers))[0]).text == "hello"
    with pytest.raises(AIUnavailable):
        run(provider(lambda r: httpx2.Response(502))[0])


def test_timeouts_and_connection_failures_are_translated():
    def slow(request):
        raise httpx2.ReadTimeout("took too long", request=request)

    def down(request):
        raise httpx2.ConnectError("no route", request=request)

    with pytest.raises(AITimeout):
        run(provider(slow, retries=1)[0])
    with pytest.raises(AIUnavailable):
        run(provider(down, retries=0)[0])


@pytest.mark.parametrize(
    "response",
    [
        httpx2.Response(200, content=b"<html>not json</html>"),
        httpx2.Response(200, json=[1, 2]),
        httpx2.Response(200, json=OK | {"output": []}),
        httpx2.Response(200, json=OK | {"status": "incomplete"}),
        httpx2.Response(
            200,
            json=OK
            | {"output": [{"type": "message", "content": [{"type": "refusal", "refusal": "no"}]}]},
        ),
    ],
)
def test_malformed_unfinished_or_refused_answers_are_not_used(response):
    with pytest.raises(AIBadResponse):
        run(provider(lambda r: response)[0])


def test_missing_usage_is_allowed_but_not_invented():
    answer = run(
        provider(
            lambda r: httpx2.Response(200, json={k: v for k, v in OK.items() if k != "usage"})
        )[0]
    )
    assert answer.usage is None


def test_the_key_and_the_prompt_never_reach_the_log(caplog):
    caplog.set_level(logging.DEBUG)
    body = {"error": {"message": "bad key sk-test-SECRET-1234567890 for private question"}}
    with pytest.raises(AIMisconfigured):
        run(provider(lambda r: httpx2.Response(401, json=body))[0])
    assert KEY not in caplog.text and "private question" not in caplog.text


# --- configuration ----------------------------------------------------------------------


def test_openai_needs_a_key_and_a_model_and_the_error_names_no_value():
    with pytest.raises(ValueError, match="OPENAI_API_KEY and OPENAI_MODEL") as caught:
        create_provider("openai", make_settings(ai_provider="openai"))
    assert KEY not in str(caught.value)
    with pytest.raises(ValueError, match="OPENAI_MODEL"):
        create_provider("openai", make_settings(ai_provider="openai", openai_api_key=KEY))
    adapter = create_provider(
        "openai", make_settings(ai_provider="openai", openai_api_key=KEY, openai_model="m-1")
    )
    assert adapter.name == "openai" and adapter.model == "m-1"


def test_the_key_is_hidden_when_settings_are_printed():
    settings = make_settings(ai_provider="openai", openai_api_key=KEY, openai_model="m-1")
    assert KEY not in repr(settings) and KEY not in str(settings.model_dump())


@pytest.mark.parametrize(
    "url", ["http://api.example.com/v1", "ftp://x", "https://u:p@api.example.com"]
)
def test_the_base_url_must_be_https_without_credentials(url):
    with pytest.raises(ValueError, match="OPENAI_BASE_URL"):
        make_settings(openai_base_url=url)
    assert make_settings(openai_base_url="http://127.0.0.1:9/v1")
