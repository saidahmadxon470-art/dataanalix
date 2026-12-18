"""The Phase 19 experiment code (experiments/): no model, network or GPU needed."""

import asyncio
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments"))

from lab import monitor, providers, run  # noqa: E402

from app.ai import registry  # noqa: E402
from app.ai.base import AIBadResponse, CompletionRequest, Message  # noqa: E402
from app.evaluation import cases, runner  # noqa: E402

REQUEST = CompletionRequest(
    messages=[Message(role="system", content="s"), Message(role="user", content="q")],
    json_schema={"type": "object"},
    schema_name="analysis_plan",
)


def test_pinned_artifacts_are_complete_and_open_licensed():
    for pin in run.PINNED["models"].values():
        assert len(pin["sha256"]) == 64 and int(pin["sha256"], 16) >= 0
        assert len(pin["revision"]) == 40  # a commit, never "main"
        assert pin["license"] == "apache-2.0"
    runtime = run.PINNED["runtime"]["llama.cpp"]
    assert "@sha256:" in runtime["image"] and runtime["license"] == "MIT"


def test_the_model_server_is_reachable_only_locally_and_cannot_write_the_models(tmp_path):
    command = run.server_command(tmp_path / "m.gguf", threads=4, context=4096)
    assert command[command.index("--publish") + 1] == f"127.0.0.1:{run.PORT}:8080"
    assert command[command.index("--volume") + 1].endswith(":/models:ro")
    assert "ALL" == command[command.index("--cap-drop") + 1]
    assert run.PINNED["runtime"]["llama.cpp"]["image"] in command


def test_container_memory_is_read_from_docker_units():
    assert monitor.parse_size_mb("1.5GiB ") == 1536
    assert monitor.parse_size_mb("812.4MiB") == 812.4
    assert monitor.parse_size_mb("--") is None


def test_a_changed_or_missing_file_is_refused(tmp_path):
    path = tmp_path / "model.gguf"
    path.write_bytes(b"abc")
    assert run.verified(path, hashlib.sha256(b"abc").hexdigest()) == path
    with pytest.raises(SystemExit):
        run.verified(path, "0" * 64)
    with pytest.raises(SystemExit):
        run.verified(tmp_path / "missing", "0" * 64)


def test_experiment_adapter_stays_on_this_computer_and_out_of_the_application():
    with pytest.raises(ValueError):
        providers.OpenAICompatible("m", "http://models.example.com/v1")
    assert not {"llama.cpp", "transformers"} & set(registry._PROVIDERS)


def test_adapter_constrains_the_output_or_says_the_schema_in_the_prompt():
    constrained = providers.OpenAICompatible("m").body(REQUEST)
    assert constrained["response_format"]["json_schema"]["schema"] == {"type": "object"}
    free = providers.OpenAICompatible("m", constrain=False).body(REQUEST)
    assert "response_format" not in free and '"type": "object"' in free["messages"][0]["content"]
    assert constrained["temperature"] == 0 and constrained["seed"] == 0


@pytest.mark.parametrize("content, ok", [('{"a": 1}', True), ('{"a": ', False), ("[1]", False)])
def test_adapter_records_timing_and_rejects_what_is_not_an_object(monkeypatch, content, ok):
    body = {
        "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 7, "completion_tokens": 3},
        "timings": {"predicted_per_second": 12.5},
    }

    class Client:
        def __init__(self, **_):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return False

        async def post(self, url, json):
            return providers.httpx2.Response(200, json=body)

    monkeypatch.setattr(providers.httpx2, "AsyncClient", Client)
    provider = providers.OpenAICompatible("m")
    if ok:
        answer = asyncio.run(provider.complete(REQUEST))
        assert answer.usage.input_tokens == 7 and answer.text == content
    else:
        with pytest.raises(AIBadResponse):
            asyncio.run(provider.complete(REQUEST))
    assert provider.timings[0]["valid_json"] is ok
    assert run.timing_summary(provider.timings)["median_output_tokens_per_second"] == 12.5


def test_an_interrupted_run_does_not_ask_the_model_again(monkeypatch, tmp_path):
    calls = []
    body = {"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}], "usage": {}}

    class Client:
        def __init__(self, **_):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return False

        async def post(self, url, json):
            calls.append(url)
            return providers.httpx2.Response(200, json=body)

    monkeypatch.setattr(providers.httpx2, "AsyncClient", Client)
    for key in ("model-a", "model-a", "model-b"):
        provider = providers.OpenAICompatible("m", cache=tmp_path, cache_key=key)
        assert asyncio.run(provider.complete(REQUEST)).text == "{}"
    assert len(calls) == 2  # the second run of model-a came from disk, model-b did not
    assert not list(tmp_path.glob("*.part"))


def test_a_limited_run_covers_categories_and_both_languages():
    _, every = cases.load()
    chosen = runner.select(every, real=True, limit=20)
    assert len(chosen) == 20
    assert {c.language for c in chosen} == {"en", "uz"}
    assert len({c.category for c in chosen}) >= 5
    assert [c.id for c in chosen] == [c.id for c in runner.select(every, real=True, limit=20)]


def test_failures_name_the_first_thing_that_went_wrong():
    results = [
        {"status": "passed", "checks": [], "detail": {}},
        {"status": "error", "checks": [], "detail": {"exception": "AIBadResponse"}},
        {
            "status": "failed",
            "detail": {},
            "checks": [{"name": "numbers", "ok": False}, {"name": "intent_status", "ok": False}],
        },
    ]
    assert run.failures(results) == {"error:AIBadResponse": 1, "intent_status": 1}


def test_an_experiment_records_what_ran_and_on_what(monkeypatch):
    class Refuses:
        name, model, timings = "stub", "stub-1", []

        async def complete(self, request):
            raise AIBadResponse()

    monkeypatch.setattr(monitor, "gpus", lambda: [])
    done = run.experiment(Refuses(), settings={"label": "stub"}, limit=2)
    assert done["meta"]["model"] == "stub-1" and done["meta"]["prompt_version"]
    assert done["experiment"]["hardware"]["gpus"] == []
    assert done["experiment"]["failures"] == {"error:AIBadResponse": 2}
    json.dumps(done)


def test_memory_of_a_process_can_be_read():
    if os.name != "nt" and not Path("/proc/self/status").exists():
        pytest.skip("No way to read memory here")
    child = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    try:
        assert monitor.process_memory_mb(child.pid) > 1
    finally:
        child.communicate(b"\n", timeout=10)


def test_a_paid_run_can_never_exceed_its_approved_request_count():
    from app.ai.base import AIUnavailable, CompletionResponse, TokenUsage
    from app.evaluation.models import Recorder

    class Provider:
        name, model, sent = "p", "m-1", 0

        async def complete(self, request):
            self.sent += 1
            usage = TokenUsage(input_tokens=5, output_tokens=2)
            return CompletionResponse(text="{}", provider="p", model="m-2", usage=usage)

    inner = Provider()
    recorder = Recorder(inner, max_requests=2)
    for _ in range(2):
        asyncio.run(recorder.complete(REQUEST))
    with pytest.raises(AIUnavailable):
        asyncio.run(recorder.complete(REQUEST))
    assert inner.sent == 2 and len(recorder.calls) == 2
    assert recorder.calls[0]["input_tokens"] == 5 and recorder.model == "m-2"
