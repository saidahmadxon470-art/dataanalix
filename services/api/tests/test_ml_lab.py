"""The Phase 19 experiment code (experiments/): no model, network or GPU needed."""

import asyncio
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import httpx2
import pytest
from fake_openai_server import running

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments"))

from lab import hosted, monitor, providers, run  # noqa: E402

from app.ai import registry  # noqa: E402
from app.ai.base import AIBadResponse, CompletionRequest, Message  # noqa: E402
from app.ai.open_model import OpenModelProvider  # noqa: E402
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
    child = subprocess.Popen(
        [sys.executable, "-c", "print(flush=True); input()"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    try:
        child.stdout.readline()  # just started, a process holds next to nothing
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


# --- the exam at a free host -------------------------------------------------------------

KEY = "free-SECRET-987"
PIN = {
    "base_url": "https://free.example.com/v1",
    "model": "gemma",
    "reasoning": "minimal",
    "per_minute": {"requests": 15, "tokens": 15000},
}
BUSY = httpx2.Response(503, json=[{"error": {"code": 503, "status": "UNAVAILABLE"}}])


def too_many(quota: str) -> httpx2.Response:
    """As Google writes it: a list, and a short wait even when the day is over."""
    details = [{"violations": [{"quotaId": quota}]}, {"retryDelay": "34s"}]
    error = {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": KEY, "details": details}
    return httpx2.Response(429, json=[{"error": error}])


class Host:
    """A free host whose model plans exactly what each case expects, with its thoughts in front,
    as Google sends them. Time passes only while somebody waits or an answer is written."""

    def __init__(self, folder: Path):
        self.library = [c for c in cases.load()[1] if c.suite == "analysis"]
        self.setups = {n: runner.Setup(n, folder) for n in {c.dataset for c in self.library}}
        self.now = 0.0
        self.answered, self.asked = [], []  # questions; (when, tokens)
        self.refuse = lambda question: None

    async def sleep(self, seconds: float) -> None:
        self.now += seconds

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        assert request.headers["authorization"] == f"Bearer {KEY}"
        body = json.loads(request.content)
        schema = body["response_format"]["json_schema"]["name"]
        first, *_, last, _ = body["messages"][1]["content"].split("\n")
        about = json.loads(first.removeprefix("dataset = "))
        dataset = about.get("dataset", about)["name"]
        question = json.loads(last.removeprefix("QUESTION: "))
        tokens = len(request.content) // 4
        self.asked.append((self.now, tokens))
        if refusal := self.refuse(question):
            return refusal
        case = next(c for c in self.library if (c.dataset, c.question) == (dataset, question))
        self.answered.append((schema, dataset, question))
        told = {"en": "It is in the table.", "uz": "Javob jadvalda ko'rsatilgan."}
        said = {"answer": told[case.language], "method": "", "assumptions": [],
                "follow_ups": [], "domain_notes": []}  # fmt: skip
        if schema == "analysis_plan":
            steps = [runner.model_step(self.setups[dataset], s) for s in case.expected["steps"]]
            said = {"status": case.expected["status"], "message": "", "objective": "",
                    "assumptions": [], "steps": steps}  # fmt: skip
        self.now += 8
        text = f"<thought>I think.</thought>{json.dumps(said)}"
        choice = {"message": {"content": text}, "finish_reason": "stop"}
        usage = {"prompt_tokens": tokens, "completion_tokens": 100, "total_tokens": tokens + 100}
        return httpx2.Response(200, json={"choices": [choice], "usage": usage})

    def model(self, cache: Path | None, minute: hosted.Minute | None = None) -> hosted.Hosted:
        return hosted.Hosted(
            PIN, KEY, cache=cache, wire=httpx2.MockTransport(self), sleep=self.sleep,
            clock=lambda: self.now, minute=minute or self.minute(),
        )  # fmt: skip

    def minute(self) -> hosted.Minute:
        return hosted.Minute(PIN["per_minute"], lambda: self.now)


@pytest.fixture
def host(tmp_path):
    (tmp_path / "tables").mkdir()
    return Host(tmp_path / "tables")


@pytest.fixture
def sit(host, tmp_path, monkeypatch):
    """Sits the exam, and looks for the key in everything that is left on disk."""
    monkeypatch.setattr(monitor, "gpus", lambda: [])

    def exam(**selection):
        model = host.model(tmp_path / "cache")
        try:
            return run.experiment(model, memory=lambda: None, settings={"label": "x"}, **selection)
        finally:
            for path in (tmp_path / "cache").glob("*"):
                assert path.suffix == ".json" and KEY not in path.read_text(encoding="utf-8")

    return exam


def test_free_hosts_are_pinned_apart_and_cost_nothing():
    for pin in run.PINNED["hosted"].values():
        assert urlsplit(pin["base_url"]).hostname == registry.FREE_OF_CHARGE
        opened = pin["model"].startswith("gemma-")
        assert pin["license"].startswith("apache-2.0" if opened else "closed")
        assert pin["key"] == "EXAM_GOOGLE_KEY"
    assert not set(run.PINNED["hosted"]) & set(run.PINNED["models"])
    # The product does not know this name: only the owner's site at home is given the key.
    assert "exam_google_key" not in run.Settings.model_fields


def test_a_model_that_plans_as_expected_passes_the_whole_exam_within_the_limits(host, sit):
    """So a case that does not pass at a real host was missed by the model, not by the exam."""
    done = sit()
    totals = done["metrics"]["overall_cases"]
    assert (totals["passed"], totals["total"]) == (90, 90), done["experiment"]["failures"]
    assert done["meta"]["mode"] == "real" and done["meta"]["provider"] == "open_model"
    timing = done["experiment"]["timing"]
    assert timing["calls"] == timing["valid_json"] == len(host.answered) == 160
    assert timing["median_ms"] == 8000 and timing["longer_than_the_product_waits"] == 0
    for at, _ in host.asked:
        minute = [tokens for when, tokens in host.asked if at <= when < at + 60]
        assert len(minute) <= 15 and sum(minute) <= 15000
    assert KEY not in json.dumps(done)


def test_a_busy_host_is_waited_for_and_never_counts_as_a_mistake(host, sit):
    seen = set()

    def busy(question):
        if question in seen:
            return None
        seen.add(question)
        return [BUSY, too_many("PerMinutePerProject"), httpx2.Response(200, text="<html>")][
            len(seen) % 3
        ]

    host.refuse = busy
    done = sit(limit=9)
    assert done["metrics"]["overall_cases"]["passed"] == 9
    assert done["experiment"]["timing"]["median_ms"] == 8000  # the waiting is not the model's


def test_everybody_who_asks_at_the_same_time_shares_the_minute():
    now = [0.0]
    minute = hosted.Minute({"requests": 3, "tokens": 100}, lambda: now[0])
    first, _ = minute.enter(180)  # bytes: at first a token is taken to be three of them
    assert minute.enter(180) == (None, 60.1)  # too many tokens
    minute.count(first, 180, 45)  # the host counted four
    assert minute.enter(180)[0] and minute.enter(40)[0]
    now[0] = 20
    assert minute.enter(0) == (None, 40.1)  # too many questions
    now[0] = 60
    assert minute.enter(400)[0]


def test_what_the_host_refuses_counts_towards_its_limits(host, sit):
    host.refuse = lambda _: BUSY if len(host.asked) % 3 else None
    done = sit(limit=20)
    assert done["metrics"]["overall_cases"]["passed"] == 20
    for at, _ in host.asked:
        minute = [tokens for when, tokens in host.asked if at <= when < at + 60]
        assert len(minute) <= 15 and sum(minute) <= 15000


def test_several_cases_at_a_time_leave_the_same_answers_behind(host, sit, tmp_path):
    minute = host.minute()

    def student():
        return host.model(tmp_path / "cache", minute)

    host.refuse = lambda _: BUSY if len(host.asked) % 4 == 0 else None
    refusals = run.ahead(student, host.library, 3)
    assert refusals["503"] > 0
    assert len(host.answered) == len(set(host.answered)) == 160
    done = sit()  # reads the answers: nothing is asked again
    assert done["metrics"]["overall_cases"]["passed"] == 90 and len(host.answered) == 160
    assert not run.ahead(student, host.library[:2], 3)  # fewer cases than workers


def test_an_exam_that_had_to_stop_goes_on_without_asking_anything_twice(host, sit, capsys):
    host.refuse = lambda _: too_many("PerDayPerProject") if len(host.answered) == 30 else None
    with pytest.raises(SystemExit) as stopped:
        sit()
    said = str(stopped.value)
    assert "30 answers" in said and "goes on from there" in said and "day is used up" in said
    assert KEY not in said + capsys.readouterr().out
    host.refuse = lambda _: None
    done = sit()
    assert done["metrics"]["overall_cases"]["passed"] == 90
    assert len(host.answered) == len(set(host.answered)) == 160
    assert sum(c["cached"] for c in done["experiment"]["calls"]) == 30


@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_a_wrong_key_or_question_stops_the_exam_at_once(host, sit, status):
    error = {"error": {"message": f"No, {KEY}."}}
    host.refuse = lambda _: httpx2.Response(status, json=error)
    with pytest.raises(SystemExit, match=f"{status} No, ") as stopped:
        sit()
    assert len(host.asked) == 1 and KEY not in str(stopped.value)


def test_a_question_that_the_host_cannot_answer_is_left_out_but_a_silent_host_ends_it(
    host, sit, monkeypatch
):
    monkeypatch.setattr(hosted, "WAITS", (5, 15))
    lost = host.library[3].question
    host.refuse = lambda question: BUSY if question == lost else None
    done = sit()
    assert done["experiment"]["failures"] == {"error:AIUnavailable": 1}
    assert all(c["valid_json"] for c in done["experiment"]["calls"])
    host.refuse = lambda _: BUSY  # everything answered before is on disk, only one is asked again
    assert sit()["experiment"]["failures"] == {"error:AIUnavailable": 1}
    host.refuse = lambda question: BUSY if question != lost else None
    fresh = host.model(None)
    with pytest.raises(SystemExit, match="2 answers were read so far and are not kept"):
        run.experiment(fresh, settings={"label": "x"}, ids={c.id for c in host.library[3:]})


def test_a_busy_host_is_waited_for_from_the_first_question_but_no_connection_is_told_soon(host):
    host.refuse = lambda _: BUSY if len(host.asked) < 9 else None
    done = run.experiment(host.model(None), settings={"label": "x"}, limit=1)
    assert done["metrics"]["overall_cases"]["passed"] == 1
    host.asked.clear()

    def nobody(_):
        raise httpx2.ConnectError("no route")

    host.refuse = nobody
    with pytest.raises(SystemExit, match="ConnectError"):
        run.experiment(host.model(None), settings={"label": "x"}, limit=1)
    assert len(host.asked) == 4


def test_a_missed_case_is_shown_with_what_was_expected_and_what_was_planned(host, sit, capsys):
    asked = next(c for c in host.library if c.expected["steps"] and c.language == "uz")
    host.library = [c.model_copy(deep=True) for c in host.library]
    wrong = next(c for c in host.library if c.id == asked.id)
    wrong.expected["steps"] = [{"kind": "frequency", "by": "channel"}]
    done = sit(ids={asked.id})
    run.review(json.loads(json.dumps(done)))
    shown = capsys.readouterr().out
    assert asked.id in shown and asked.question in shown and "intent_operation" in shown
    assert '"kind": "frequency", "title": "frequency", "column": "channel"' in shown
    assert json.dumps(asked.expected["steps"], ensure_ascii=False) in shown


def test_the_exam_asks_over_a_real_connection_with_the_products_own_adapter(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor, "gpus", lambda: [])
    with running() as url:
        model = hosted.Hosted(PIN | {"base_url": url}, KEY, cache=tmp_path)
        assert isinstance(model, OpenModelProvider)
        done = run.experiment(model, memory=lambda: None, settings={"label": "x"}, limit=2)
    assert done["experiment"]["timing"]["valid_json"] >= 2  # one fixed plan, right or not
    assert "error" not in {r["status"] for r in done["results"]}


def test_the_free_key_is_read_under_its_own_name_and_asked_for_when_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(hosted, "ENV_FILE", tmp_path / ".env")
    monkeypatch.delenv("EXAM_GOOGLE_KEY", raising=False)
    with pytest.raises(SystemExit, match="EXAM_GOOGLE_KEY is not set"):
        hosted.key("EXAM_GOOGLE_KEY")
    (tmp_path / ".env").write_text("EXAM_GOOGLE_KEY= abc \n", encoding="utf-8")
    assert hosted.key("EXAM_GOOGLE_KEY") == "abc"
