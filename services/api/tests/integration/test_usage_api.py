# ruff: noqa: F811
"""Usage and limits against the real local database, with fake providers (no network, no cost).

What is tested: usage is recorded for what was really done and never for what was refused;
limits are enforced on the server, in parallel too; windows are UTC days and months; costs are
estimates and never invented; a user cannot change their own limits or usage and cannot see
anyone else's; every administrator change needs a reason and leaves a trail.
"""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from unittest.mock import Mock
from uuid import UUID

import httpx2
import pytest
from helpers import SUPABASE_URL, upload_as
from pg8000.exceptions import DatabaseError
from test_ai_api import Fake, check, use  # noqa: F401  (fixture)
from test_analyst_api import DATA as ANALYST_DATA
from test_analyst_api import Model, explained, ready, start, sum_by_city
from test_analyst_api import use as use_model  # noqa: F401  (fixture)
from test_preview_api import api, cache_dir, preview, upload  # noqa: F401  (fixtures)
from test_reports_api import DATA as SHOP_DATA
from test_reports_api import made, make

from app.ai.base import (
    AIBadResponse,
    AIRateLimited,
    AITimeout,
    CompletionRequest,
    CompletionResponse,
    Message,
    TokenUsage,
)
from app.ai.service import AIService
from app.db.database import Database
from app.errors import LimitReached, NotFound, sqlstate
from app.models import Principal
from app.uploads import service as uploads
from app.uploads.storage import Storage, StorageError
from app.usage.meter import AI, REPORT, Meter

pytestmark = pytest.mark.integration
USAGE = "/api/v1/usage"
ADMIN = "/api/v1/admin/usage"
FORBIDDEN = (401, 403, 404)


def principal(user) -> Principal:
    return Principal(user_id=UUID(user.id))


def limit(admin, user_id, metric, period, value):
    """What an administrator's override would be, set directly so tests need not be one."""
    admin.run(
        "insert into public.user_limit_overrides (user_id, metric, period, limit_value, reason,"
        " set_by) values (:u, :m, :p, :v, 'test', :u)"
        " on conflict (user_id, metric, period) do update set limit_value = excluded.limit_value",
        u=user_id, m=metric, p=period, v=value,
    )  # fmt: skip


def events(admin, user_id, kind=None):
    rows = admin.run(
        "select event_type, state, quantity, metadata, cost_micros, cost_basis, provider_request_id"
        " from public.usage_events where user_id = :u and (cast(:k as text) is null"
        " or event_type = :k) order by created_at",
        u=user_id, k=kind,
    )  # fmt: skip
    return [
        {
            "type": r[0], "state": r[1], "quantity": int(r[2]), "metadata": r[3],
            "cost_micros": r[4], "cost_basis": r[5], "request_id": r[6],
        }
        for r in rows
    ]  # fmt: skip


def mine(api, user):
    response = api.get(USAGE, headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()


def row(usage, metric, period):
    (found,) = [x for x in usage["limits"] if x["metric"] == metric and x["period"] == period]
    return found


# --- what a user sees --------------------------------------------------------------------------


def test_a_new_user_sees_the_free_beta_plan_with_nothing_used(api, make_tree):
    tree = make_tree()
    usage = mine(api, tree.user)
    assert usage["plan"] == {"id": "free_beta", "name": "Free beta"}
    requests = row(usage, "ai_requests", "day")
    assert (requests["used"], requests["limit"], requests["remaining"]) == (0, 30, 30)
    assert requests["kind"] == "window" and requests["source"] == "plan"
    resets = datetime.fromisoformat(requests["resets_at"])
    now = datetime.now(UTC)
    assert resets.hour == resets.minute == resets.second == 0 and resets > now
    assert (resets - now).total_seconds() <= 86400
    month = datetime.fromisoformat(row(usage, "ai_requests", "month")["resets_at"])
    assert month.day == 1 and month > now
    assert row(usage, "projects", "total")["used"] == 1  # make_tree made one
    assert row(usage, "file_bytes", "each")["used"] is None
    assert row(usage, "file_bytes", "each")["limit"] == 26214400
    ai = usage["ai"]
    assert (ai["requests"], ai["input_tokens"], ai["cost_micros"], ai["models"]) == (0, 0, 0, [])
    assert ai["cost_basis"] == "estimated" and ai["currency"] == "USD"


def test_usage_needs_a_signed_in_user(api):
    assert api.get(USAGE).status_code == 401
    assert api.get(f"{ADMIN}/plans").status_code == 401


# --- AI: counted when done, refused at the limit, never charged when refused -------------------


def test_ai_calls_are_counted_and_the_limit_stops_the_next_one_before_the_provider(
    api, admin, make_tree, use
):
    tree = make_tree()
    fake = use(Fake(), per_minute=100)
    limit(admin, tree.user.id, "ai_requests", "day", 2)
    assert [check(api, tree).status_code for _ in range(3)] == [200, 200, 429]
    body = check(api, tree).json()["error"]
    assert body["code"] == "limit_ai_requests" and "AI request" in body["message"]
    detail = body["details"][0]
    assert (detail["metric"], detail["period"], detail["used"], detail["limit"]) == (
        "ai_requests", "day", 2, 2,
    )  # fmt: skip
    assert detail["resets_at"].endswith("+00:00")
    assert fake.calls == 2  # the refused ones never reached the provider
    assert [e["state"] for e in events(admin, tree.user.id)] == ["settled", "settled"]
    shown = row(mine(api, tree.user), "ai_requests", "day")
    assert (shown["used"], shown["remaining"], shown["source"]) == (2, 0, "override")


def test_a_token_limit_refuses_a_call_whose_ceiling_would_pass_it(api, admin, make_tree, use):
    tree = make_tree()
    fake = use(Fake())
    limit(admin, tree.user.id, "ai_tokens", "day", 10)
    body = check(api, tree).json()["error"]
    assert body["code"] == "limit_ai_tokens" and fake.calls == 0
    assert events(admin, tree.user.id) == []  # nothing was recorded for a refusal


def test_a_call_settles_to_the_providers_own_counts_not_the_reserved_estimate(
    api, admin, make_tree, use
):
    tree = make_tree()
    use(Fake())
    assert check(api, tree).status_code == 200
    (event,) = events(admin, tree.user.id)
    assert event["quantity"] == 15 and event["metadata"]["tokens_reserved"] > 15
    assert event["metadata"]["tokens_estimated"] is False
    assert event["request_id"] == "req_1"
    usage = mine(api, tree.user)
    ai = usage["ai"]
    assert (ai["requests"], ai["input_tokens"], ai["output_tokens"]) == (1, 11, 4)
    (shown,) = ai["models"]
    assert (shown["provider"], shown["model"], shown["requests"]) == ("fake", "fake-1", 1)
    assert row(usage, "ai_tokens", "day")["used"] == 15


class Quiet:
    """A provider that answers but reports nothing about tokens."""

    name, model = "fake", "fake-1"

    async def complete(self, request):
        return CompletionResponse(text='{"ok": true}', provider="fake", model="fake-1", usage=None)


def test_missing_token_counts_are_never_invented(api, admin, make_tree, use):
    tree = make_tree()
    use(Quiet())
    assert check(api, tree).status_code == 200
    (event,) = events(admin, tree.user.id)
    assert event["metadata"]["input_tokens"] is None and event["metadata"]["output_tokens"] is None
    assert event["metadata"]["tokens_estimated"] is True
    assert (event["cost_basis"], event["cost_micros"]) == ("unknown", None)
    # The quota keeps the reserved ceiling (a call is never free); the totals say what is known.
    assert event["quantity"] == event["metadata"]["tokens_reserved"]
    ai = mine(api, tree.user)["ai"]
    assert (ai["input_tokens"], ai["output_tokens"], ai["cost_micros"]) == (0, 0, 0)
    assert (ai["without_usage"], ai["cost_unknown"]) == (1, 1)


class Priced:
    name, model = "openai", "gpt-4.1"

    def __init__(self, reported):
        self.reported = reported

    async def complete(self, request):
        return CompletionResponse(
            text='{"ok": true}', provider="openai", model=self.reported,
            usage=TokenUsage(input_tokens=1000, output_tokens=500),
        )  # fmt: skip


@pytest.mark.parametrize(
    ("model", "micros", "basis"),
    [
        ("gpt-4.1", 6000, "estimated"),
        ("gpt-4.1-2025-04-14", 6000, "estimated"),  # a dated snapshot of a priced model
        ("gpt-4.1-mini", None, "unknown"),  # never priced by prefix as if it were gpt-4.1
        ("some-other-model", None, "unknown"),
    ],
)
def test_cost_is_an_estimate_from_the_configured_price_and_unknown_without_one(
    api, admin, make_tree, use, model, micros, basis
):
    tree = make_tree()
    use(Priced(model))
    assert check(api, tree).status_code == 200
    (event,) = events(admin, tree.user.id)
    assert (event["cost_micros"], event["cost_basis"]) == (micros, basis)
    ai = mine(api, tree.user)["ai"]
    assert ai["cost_micros"] == (micros or 0)
    assert ai["cost_unknown"] == (0 if micros else 1) and ai["cost_basis"] == "estimated"


@pytest.mark.parametrize(
    ("error", "code", "state"),
    [
        (AIRateLimited(), "ai_rate_limited", "released"),  # the provider did nothing
        (AIBadResponse(), "ai_bad_response", "settled"),  # it answered: the call counts
        (AITimeout(), "ai_timeout", "settled"),  # it may have worked: it counts
        (RuntimeError("sk-leak"), "ai_failed", "settled"),
    ],
)
def test_failed_calls_count_only_when_the_provider_may_have_done_the_work(
    api, admin, make_tree, use, error, code, state
):
    tree = make_tree()
    use(Fake(error=error))
    assert check(api, tree).json()["error"]["code"] == code
    (event,) = events(admin, tree.user.id)
    assert event["state"] == state and event["metadata"]["error_code"] == code
    if state == "settled":
        assert event["quantity"] == 0
    usage = mine(api, tree.user)
    assert row(usage, "ai_requests", "day")["used"] == (1 if state == "settled" else 0)
    assert row(usage, "ai_tokens", "day")["used"] == 0  # no tokens are made up for a failure
    assert usage["ai"]["failed"] == (1 if state == "settled" else 0)


def test_a_cancelled_call_is_recorded_as_a_request_without_invented_tokens(api, admin, make_tree):
    tree = make_tree()

    class Hangs:
        name, model = "fake", "fake-1"

        async def complete(self, request):
            await asyncio.sleep(60)

    service = AIService(
        Hangs(), api.app.state.database, api.app.state.meter,
        max_input_chars=1000, max_output_tokens=100, requests_per_minute=20,
    )  # fmt: skip
    request = CompletionRequest(messages=[Message(role="user", content="hello")])

    async def scenario():
        task = asyncio.create_task(
            service.complete(principal(tree.user), UUID(tree.workspace["id"]), "test", request)
        )
        for _ in range(200):
            await asyncio.sleep(0.05)
            if events(admin, tree.user.id):
                break
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(scenario())
    (event,) = events(admin, tree.user.id)
    assert event["state"] == "settled" and event["metadata"]["error_code"] == "cancelled"
    assert event["quantity"] == 0 and event["cost_basis"] == "unknown"
    assert row(mine(api, tree.user), "ai_requests", "day")["used"] == 1


def test_the_operator_wide_daily_ceiling_stops_ai_for_everyone_without_naming_numbers(
    api, admin, make_tree, use
):
    tree = make_tree()
    fake = use(Fake(), per_minute=100)
    today = admin.run(
        "select count(*) from public.usage_events where event_type = 'ai_completion'"
        " and state <> 'released' and created_at >= date_trunc('day', now() at time zone 'utc')"
        " at time zone 'utc'"
    )[0][0]
    meter = Meter(api.app.state.database, ai_global_daily=today + 2)
    api.app.state.ai._meter = meter
    assert [check(api, tree).status_code for _ in range(3)] == [200, 200, 429]
    body = check(api, tree).json()["error"]
    assert body["code"] == "limit_ai_global" and fake.calls == 2
    assert body["details"][0]["used"] is None and body["details"][0]["limit"] is None
    assert str(today + 2) not in body["message"]


# --- the other kinds of work -------------------------------------------------------------------


def test_analyses_are_counted_per_run_and_refused_at_the_limit(api, admin, make_tree):
    tree = make_tree()
    dataset = upload(api, tree, ANALYST_DATA)
    preview(api, tree.user, dataset["id"])
    limit(admin, tree.user.id, "analyses", "day", 2)
    url = f"/api/v1/datasets/{dataset['id']}/analysis"
    body = {"operation": "rows", "columns": [0, 1]}
    codes = [api.post(url, json=body, headers=tree.user.headers).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    refused = api.post(url, json=body, headers=tree.user.headers).json()["error"]
    assert refused["code"] == "limit_analyses" and refused["details"][0]["limit"] == 2
    assert [e["state"] for e in events(admin, tree.user.id, "analysis_run")] == [
        "settled",
        "settled",
    ]
    assert row(mine(api, tree.user), "analyses", "day")["used"] == 2


def test_a_dataset_that_is_not_yours_is_not_found_and_charges_nothing(api, admin, make_tree):
    mine_, theirs = make_tree(), make_tree()
    dataset = upload(api, theirs, ANALYST_DATA)
    response = api.post(
        f"/api/v1/datasets/{dataset['id']}/analysis",
        json={"operation": "rows", "columns": [0]},
        headers=mine_.user.headers,
    )
    assert response.status_code == 404
    assert events(admin, mine_.user.id) == []


def test_an_analyst_question_counts_one_analysis_and_a_refused_ai_call_counts_none(
    api, admin, make_tree, use_model
):
    tree = make_tree()
    dataset = upload(api, tree, ANALYST_DATA)
    api.get(f"/api/v1/datasets/{dataset['id']}/profile", headers=tree.user.headers)
    use_model(Model(plan=ready(sum_by_city()), explain=explained("Total 700.")))
    assert start(api, tree, dataset["id"]).status_code == 201
    assert row(mine(api, tree.user), "analyses", "day")["used"] == 1
    assert len(events(admin, tree.user.id, "ai_completion")) == 2  # the plan and the explanation

    limit(admin, tree.user.id, "ai_requests", "day", 2)  # already used up
    refused = start(api, tree, dataset["id"])
    assert refused.status_code == 429 and refused.json()["error"]["code"] == "limit_ai_requests"
    assert row(mine(api, tree.user), "analyses", "day")["used"] == 1  # the refused one is released


def test_uploads_are_counted_with_their_size_and_failures_are_not(
    api, admin, make_tree, monkeypatch
):
    tree = make_tree()
    first = upload(api, tree, b"a,b\n1,2\n", name="one.csv")
    usage = mine(api, tree.user)
    assert row(usage, "uploads", "day")["used"] == 1
    assert row(usage, "upload_bytes", "day")["used"] == first["size_bytes"]

    def broken(*args, **kwargs):
        raise StorageError("down")

    monkeypatch.setattr(Storage, "download", broken)
    project = tree.project["id"]
    assert upload_as(api, tree.user, project, "two.csv", b"a,b\n3,4\n").status_code == 503
    monkeypatch.undo()
    assert upload_as(api, tree.user, project, "empty.csv", b"").status_code == 422
    assert upload_as(api, tree.user, project, "bad.csv", b"a,b\n1,2,3\n").status_code == 422
    assert [e["state"] for e in events(admin, tree.user.id, "dataset_upload")] == ["settled"]
    assert row(mine(api, tree.user), "uploads", "day")["used"] == 1

    # Deleted by its owner while it was being recorded: the count is taken back.
    monkeypatch.setattr(uploads, "_ready", gone := Mock(side_effect=NotFound()))
    assert upload_as(api, tree.user, project, "three.csv", b"a,b\n5,6\n").status_code == 404
    assert gone.called
    assert [e["state"] for e in events(admin, tree.user.id, "dataset_upload")] == [
        "settled",
        "released",
    ]
    assert row(mine(api, tree.user), "uploads", "day")["used"] == 1


def test_the_daily_upload_count_and_the_file_size_cap_are_enforced(api, admin, make_tree):
    tree = make_tree()
    limit(admin, tree.user.id, "uploads", "day", 1)
    upload(api, tree, b"a,b\n1,2\n", name="one.csv")
    refused = upload_as(api, tree.user, tree.project["id"], "two.csv", b"a,b\n3,4\n")
    assert refused.status_code == 429 and refused.json()["error"]["code"] == "limit_uploads"
    [detail] = refused.json()["error"]["details"]
    assert (detail["used"], detail["limit"]) == (1, 1)
    assert datetime.fromisoformat(detail["resets_at"]) > datetime.now(UTC)

    other = make_tree()
    limit(admin, other.user.id, "file_bytes", "each", 20)
    big = upload_as(api, other.user, other.project["id"], "big.csv", b"a,b\n" + b"1,2\n" * 50)
    body = big.json()["error"]
    assert big.status_code == 429 and body["code"] == "limit_file_bytes"
    assert body["details"][0] | {"metric": 0, "period": 0} == {
        "metric": 0, "period": 0, "used": 204, "limit": 20, "resets_at": None,
    }  # fmt: skip
    assert events(admin, other.user.id) == []


def test_reports_count_when_made_and_a_failed_report_does_not(api, admin, make_tree):
    tree = make_tree()
    dataset = upload(api, tree, SHOP_DATA, name="shop.csv")
    preview(api, tree.user, dataset["id"])
    limit(admin, tree.user.id, "reports", "day", 2)
    failed = make(api, tree, dataset["id"], columns={"amount": 99})
    assert failed.status_code == 422
    assert [e["state"] for e in events(admin, tree.user.id, "report")] == ["released"]
    assert row(mine(api, tree.user), "reports", "day")["used"] == 0
    made(api, tree, dataset["id"])
    made(api, tree, dataset["id"])
    refused = make(api, tree, dataset["id"])
    assert refused.status_code == 429 and refused.json()["error"]["code"] == "limit_reports"
    assert row(mine(api, tree.user), "reports", "day")["used"] == 2


def test_projects_and_datasets_are_limited_by_the_database_itself(api, admin, make_tree):
    tree = make_tree()
    limit(admin, tree.user.id, "projects", "total", 2)
    limit(admin, tree.user.id, "datasets", "total", 1)
    headers = tree.user.headers
    workspace = tree.workspace["id"]
    projects = f"/api/v1/workspaces/{workspace}/projects"
    assert api.post(projects, json={"name": "B"}, headers=headers).status_code == 201
    third = api.post(projects, json={"name": "C"}, headers=headers)
    body = third.json()["error"]
    assert third.status_code == 429 and body["code"] == "limit_projects"
    assert (body["details"][0]["used"], body["details"][0]["limit"]) == (2, 2)
    refused = api.post(
        f"/api/v1/projects/{tree.project['id']}/datasets", json={"name": "More"}, headers=headers
    )
    assert refused.status_code == 429 and refused.json()["error"]["code"] == "limit_datasets"
    # The Data API goes through the same trigger: the limit is not only on our routes.
    direct = httpx2.post(
        f"{SUPABASE_URL}/rest/v1/projects",
        headers=tree.user.data_api_headers,
        json={"workspace_id": workspace, "name": "D"},
    )
    assert direct.status_code >= 400 and "limit_reached" in direct.text


# --- parallel requests -------------------------------------------------------------------------


def test_parallel_reservations_cannot_all_pass_the_last_units(api, admin, make_tree):
    tree = make_tree()
    limit(admin, tree.user.id, "reports", "day", 5)
    meter = api.app.state.meter

    def attempt(_):
        try:
            meter.reserve(principal(tree.user), REPORT, workspace_id=UUID(tree.workspace["id"]))
            return "ok"
        except LimitReached as exc:
            return exc.code

    with ThreadPoolExecutor(16) as pool:
        results = list(pool.map(attempt, range(16)))
    assert results.count("ok") == 5 and results.count("limit_reports") == 11
    assert [e["state"] for e in events(admin, tree.user.id, "report")] == ["reserved"] * 5


def test_parallel_http_requests_cannot_exceed_the_limit_either(api, admin, make_tree, use):
    tree = make_tree()
    fake = use(Fake(), per_minute=100)
    limit(admin, tree.user.id, "ai_requests", "day", 3)
    with ThreadPoolExecutor(10) as pool:
        codes = list(pool.map(lambda _: check(api, tree).status_code, range(10)))
    assert sorted(codes) == [200] * 3 + [429] * 7
    assert fake.calls == 3
    assert row(mine(api, tree.user), "ai_requests", "day")["used"] == 3


def test_parallel_inserts_cannot_exceed_a_total_limit(api, admin, make_tree):
    tree = make_tree()
    limit(admin, tree.user.id, "projects", "total", 3)  # one exists already
    database: Database = api.app.state.database

    def add(number):
        try:
            with database.session(principal(tree.user)) as db:
                db.one(
                    "insert into public.projects (workspace_id, name) values (:w, :n) returning id",
                    w=tree.workspace["id"], n=f"P{number}",
                )  # fmt: skip
            return "ok"
        except DatabaseError as exc:
            return sqlstate(exc)

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(add, range(8)))
    assert results.count("ok") == 2 and results.count("DL001") == 6


# --- no double counting ------------------------------------------------------------------------


def test_a_reservation_is_settled_once_and_only_by_its_owner(api, admin, make_tree):
    tree, other = make_tree(), make_tree()
    meter = api.app.state.meter
    held = meter.reserve(principal(tree.user), REPORT, workspace_id=UUID(tree.workspace["id"]))
    assert meter.settle(held, principal(other.user)) is False  # not theirs
    assert meter.release(held, principal(other.user), reason="x") is False
    assert meter.settle(held, principal(tree.user), metadata={"kind": "sales"}) is True
    assert meter.settle(held, principal(tree.user), quantity=99) is False  # already settled
    assert meter.release(held, principal(tree.user), reason="late") is False
    (event,) = events(admin, tree.user.id, "report")
    assert event["state"] == "settled" and event["quantity"] == 0
    assert event["metadata"]["kind"] == "sales"


def test_a_released_reservation_cannot_be_settled_afterwards(api, make_tree):
    tree = make_tree()
    meter = api.app.state.meter
    me = principal(tree.user)
    held = meter.reserve(me, REPORT, workspace_id=UUID(tree.workspace["id"]))
    assert meter.release(held, me, reason="never started") is True
    assert meter.settle(held, me) is False
    assert row(mine(api, tree.user), "reports", "day")["used"] == 0


def test_the_same_provider_request_is_recorded_once(api, admin, make_tree):
    tree = make_tree()
    meter = api.app.state.meter
    me = principal(tree.user)
    workspace = UUID(tree.workspace["id"])
    first = meter.reserve(me, AI, quantity=10, workspace_id=workspace)
    second = meter.reserve(me, AI, quantity=10, workspace_id=workspace)
    assert meter.settle(first, me, quantity=5, request_id="req-same") is True
    assert meter.settle(second, me, quantity=5, request_id="req-same") is True
    rows = events(admin, tree.user.id, "ai_completion")
    assert [r["request_id"] for r in rows] == ["req-same", None]
    assert rows[1]["metadata"]["duplicate_request_id"] is True


# --- windows are UTC days and months -----------------------------------------------------------


def overview_at(admin, user_id, moment, zone=None):
    admin.run(
        "select set_config('request.jwt.claims', :c, false)",
        c=json.dumps({"sub": user_id, "role": "authenticated"}),
    )
    try:
        if zone:
            admin.run(f"set time zone '{zone}'")
        return admin.run("select public.usage_overview(null, cast(:t as timestamptz))", t=moment)[
            0
        ][0]
    finally:
        admin.run("reset time zone")
        admin.run("select set_config('request.jwt.claims', '', false)")


def test_windows_are_utc_days_and_months_whatever_the_server_time_zone(admin, make_tree):
    tree = make_tree()
    for moment in (
        "2026-12-31T23:59:59Z",
        "2027-01-01T00:00:00Z",
        "2027-01-31T23:59:59Z",
        "2027-02-01T00:00:00Z",
    ):
        admin.run(
            "insert into public.usage_events (user_id, workspace_id, event_type, quantity,"
            " created_at) values (:u, :w, 'report', 1, cast(:t as timestamptz))",
            u=tree.user.id, w=tree.workspace["id"], t=moment,
        )  # fmt: skip

    def reports(moment, zone=None):
        usage = overview_at(admin, tree.user.id, moment, zone)
        return row(usage, "reports", "day"), row(usage, "reports", "month")

    def instants(pair):
        """The same moment can be written with another offset; compare moments, not text."""
        return [(r["used"], datetime.fromisoformat(r["resets_at"]).astimezone(UTC)) for r in pair]

    day, month = reports("2026-12-31T23:59:59Z")
    assert (day["used"], month["used"]) == (1, 1)
    assert day["resets_at"].startswith("2027-01-01T00:00:00")
    assert month["resets_at"].startswith("2027-01-01T00:00:00")
    day, month = reports("2027-01-01T00:00:00Z")
    assert (day["used"], month["used"]) == (1, 2)  # a new day; the month holds Jan 1 and Jan 31
    assert month["resets_at"].startswith("2027-02-01T00:00:00")
    day, month = reports("2027-02-01T00:00:00Z")
    assert (day["used"], month["used"]) == (1, 1)
    # The same instants give the same windows from a server in another time zone.
    assert instants(reports("2027-01-01T00:00:00Z", "Asia/Tashkent")) == instants(
        reports("2027-01-01T00:00:00Z")
    )
    assert instants(reports("2026-12-31T23:59:59Z", "Pacific/Kiritimati")) == instants(
        reports("2026-12-31T23:59:59Z")
    )


def test_old_events_can_be_pruned_but_an_open_reservation_is_kept(admin, make_tree):
    tree = make_tree()
    admin.run(
        "insert into public.usage_events (user_id, event_type, quantity, state, created_at)"
        " values (:u, 'report', 1, 'settled', now() - interval '500 days'),"
        " (:u, 'report', 1, 'released', now() - interval '500 days'),"
        " (:u, 'report', 1, 'reserved', now() - interval '500 days'),"
        " (:u, 'report', 1, 'settled', now() - interval '3 days')",
        u=tree.user.id,
    )
    deleted = admin.run("select public.usage_prune(interval '400 days')")[0][0]
    assert deleted >= 2
    states = [e["state"] for e in events(admin, tree.user.id, "report")]
    assert sorted(states) == ["reserved", "settled"]
    with pytest.raises(DatabaseError) as caught:
        admin.run("select public.usage_prune(interval '10 days')")
    assert sqlstate(caught.value) == "22023"


# --- plans -------------------------------------------------------------------------------------


def overview_now(admin, user_id):
    return overview_at(admin, user_id, datetime.now(UTC).isoformat())


def test_a_paid_plan_exists_but_cannot_be_given_and_inherits_until_it_has_limits(admin, make_tree):
    tree = make_tree()
    plans = dict(admin.run("select id, active from public.plans"))
    assert plans == {"free_beta": True, "pro": False, "enterprise": False}
    give = "insert into public.user_plans (user_id, plan_id) values (:u, 'pro')"
    with pytest.raises(DatabaseError) as caught:
        admin.run(give, u=tree.user.id)
    assert sqlstate(caught.value) == "23514"
    try:  # as if the plan were switched on later: nothing else has to change
        admin.run("update public.plans set active = true where id = 'pro'")
        admin.run(give, u=tree.user.id)
        assert row(overview_now(admin, tree.user.id), "ai_requests", "day")["limit"] == 30
        admin.run("insert into public.plan_limits values ('pro', 'ai_requests', 'day', 120)")
        usage = overview_now(admin, tree.user.id)
        assert usage["plan"]["id"] == "pro" and row(usage, "ai_requests", "day")["limit"] == 120
        assert row(usage, "ai_requests", "month")["limit"] == 400  # still the beta's
    finally:
        admin.run("delete from public.user_plans where user_id = :u", u=tree.user.id)
        admin.run("delete from public.plan_limits where plan_id = 'pro'")
        admin.run("update public.plans set active = false where id = 'pro'")


def test_a_limit_must_use_a_period_that_fits_its_metric(admin, make_tree):
    tree = make_tree()
    for metric, period in (("ai_requests", "total"), ("projects", "day"), ("file_bytes", "month")):
        with pytest.raises(DatabaseError) as caught:
            admin.run(
                "insert into public.user_limit_overrides (user_id, metric, period, limit_value,"
                " reason, set_by) values (:u, :m, :p, 1, 'test', :u)",
                u=tree.user.id, m=metric, p=period,
            )  # fmt: skip
        assert sqlstate(caught.value) == "23514"


# --- administrators ----------------------------------------------------------------------------


@pytest.fixture
def boss(admin, make_user):
    user = make_user()
    admin.run("insert into public.knowledge_admins (user_id) values (:u)", u=user.id)
    return user


def test_only_administrators_can_use_the_admin_endpoints(api, make_tree, boss):
    tree = make_tree()
    stranger = tree.user.headers
    body = {"metric": "reports", "period": "day", "limit": 1, "reason": "testing"}
    for call in (
        lambda h: api.get(f"{ADMIN}/plans", headers=h),
        lambda h: api.get(f"{ADMIN}/changes", headers=h),
        lambda h: api.get(f"{ADMIN}/users/{boss.id}", headers=h),
        lambda h: api.put(f"{ADMIN}/plans/free_beta/limits", json=body, headers=h),
        lambda h: api.put(f"{ADMIN}/users/{boss.id}/limits", json=body, headers=h),
        lambda h: api.delete(
            f"{ADMIN}/users/{boss.id}/limits/reports/day", params={"reason": "testing"}, headers=h
        ),
    ):
        response = call(stranger)
        assert response.status_code == 403 and response.json()["error"]["code"] == "forbidden"
    assert api.get(f"{ADMIN}/plans", headers=boss.headers).status_code == 200


def test_an_administrator_changes_a_users_limit_with_a_reason_and_it_is_recorded(
    api, admin, make_tree, boss
):
    tree = make_tree()
    url = f"{ADMIN}/users/{tree.user.id}/limits"
    body = {"metric": "reports", "period": "day", "limit": 3, "reason": "Trial for a customer"}
    assert api.put(url, json=body, headers=boss.headers).status_code == 204
    shown = row(mine(api, tree.user), "reports", "day")
    assert (shown["limit"], shown["source"]) == (3, "override")
    seen_by_boss = api.get(f"{ADMIN}/users/{tree.user.id}", headers=boss.headers).json()
    assert row(seen_by_boss, "reports", "day")["limit"] == 3

    body = body | {"limit": None, "reason": "Unlimited while we talk"}  # explicit no-limit
    assert api.put(url, json=body, headers=boss.headers).status_code == 204
    assert row(mine(api, tree.user), "reports", "day")["limit"] is None

    cleared = api.delete(
        f"{url}/reports/day", params={"reason": "Trial is over"}, headers=boss.headers
    )
    assert cleared.status_code == 204
    back = row(mine(api, tree.user), "reports", "day")
    assert (back["limit"], back["source"]) == (10, "plan")

    trail = api.get(f"{ADMIN}/changes", params={"limit": 50}, headers=boss.headers).json()
    ours = [c for c in trail if c["target_user_id"] == tree.user.id]
    assert [(c["action"], c["before"], c["after"], c["reason"]) for c in reversed(ours)] == [
        ("set", None, {"limit": 3}, "Trial for a customer"),
        ("set", {"limit": 3}, {"limit": None}, "Unlimited while we talk"),
        ("clear", {"limit": None}, None, "Trial is over"),
    ]
    assert all(c["actor_id"] == boss.id and c["scope"] == "user" for c in ours)


def test_changing_a_plan_limit_needs_a_reason_and_is_audited(api, admin, make_tree, boss):
    tree = make_tree()
    url = f"{ADMIN}/plans/free_beta/limits"
    ok = {"metric": "reports", "period": "day", "limit": 12, "reason": "Beta feedback"}
    try:
        for bad in ({"reason": "x"}, {"reason": "  "}, {"metric": "nope"}, {"period": "year"}):
            assert api.put(url, json=ok | bad, headers=boss.headers).status_code == 422
        # A period that does not fit the metric is refused by the database.
        mismatch = ok | {"metric": "ai_requests", "period": "total"}
        assert api.put(url, json=mismatch, headers=boss.headers).status_code == 422
        unknown = api.put(f"{ADMIN}/plans/nope/limits", json=ok, headers=boss.headers)
        assert unknown.status_code == 422
        assert api.put(url, json=ok, headers=boss.headers).status_code == 204
        assert row(mine(api, tree.user), "reports", "day")["limit"] == 12
        plans = api.get(f"{ADMIN}/plans", headers=boss.headers).json()
        beta = next(p for p in plans if p["id"] == "free_beta")
        assert {"metric": "reports", "period": "day", "limit": 12} in beta["limits"]
        assert next(p for p in plans if p["id"] == "pro")["active"] is False
        trail = api.get(f"{ADMIN}/changes", headers=boss.headers).json()
        ours = [c for c in trail if c["scope"] == "plan" and c["reason"] == "Beta feedback"]
        assert ours and ours[0]["before"] == {"limit": 10} and ours[0]["after"] == {"limit": 12}
    finally:
        admin.run(
            "update public.plan_limits set limit_value = 10"
            " where plan_id = 'free_beta' and metric = 'reports' and period = 'day'"
        )
        admin.run("delete from public.limit_changes where reason = 'Beta feedback'")


# --- nobody changes their own limits, usage or plan, or reads anyone else's --------------------


def data_api(user, method, table, **kwargs):
    return httpx2.request(
        method, f"{SUPABASE_URL}/rest/v1/{table}", headers=user.data_api_headers, **kwargs
    )


def test_a_user_cannot_change_their_own_limits_plan_or_usage(api, admin, make_tree):
    tree = make_tree()
    user = tree.user
    override = {
        "user_id": user.id, "metric": "reports", "period": "day", "limit_value": 99999,
        "reason": "mine", "set_by": user.id,
    }  # fmt: skip
    assert data_api(user, "POST", "user_limit_overrides", json=override).status_code in FORBIDDEN
    own_plan = {"user_id": user.id, "plan_id": "pro"}
    assert data_api(user, "POST", "user_plans", json=own_plan).status_code in FORBIDDEN
    unlimited = {"limit_value": None}
    beta = {"plan_id": "eq.free_beta"}
    assert (
        data_api(user, "PATCH", "plan_limits", params=beta, json=unlimited).status_code in FORBIDDEN
    )
    mine_ = {"user_id": f"eq.{user.id}"}
    assert (
        data_api(user, "PATCH", "usage_events", params=mine_, json={"quantity": 0}).status_code
        in FORBIDDEN
    )
    assert data_api(user, "DELETE", "usage_events", params=mine_).status_code in FORBIDDEN
    for table in ("limit_changes", "model_prices"):
        assert data_api(user, "GET", table).status_code in FORBIDDEN
    calls = {
        "usage_reserve": {"p_event_type": "report", "p_quantity": 0, "p_workspace": None,
                          "p_metadata": {}},
        "usage_settle": {"p_event": tree.workspace["id"], "p_quantity": 0, "p_metadata": {},
                         "p_cost_micros": None, "p_cost_basis": None, "p_request_id": None},
        "usage_admin_set_plan_limit": {"p_plan": "free_beta", "p_metric": "reports",
                                       "p_period": "day", "p_value": None, "p_reason": "mine"},
        "usage_admin_plans": {},
    }  # fmt: skip
    for function, payload in calls.items():
        response = data_api(user, "POST", f"rpc/{function}", json=payload)
        assert response.status_code in FORBIDDEN, function
    assert row(mine(api, user), "reports", "day")["limit"] == 10
    assert (
        admin.run("select count(*) from public.user_plans where user_id = :u", u=user.id)[0][0] == 0
    )


def test_a_user_reads_only_their_own_overrides(api, make_tree, boss):
    one, two = make_tree(), make_tree()
    body = {"metric": "reports", "period": "day", "limit": 7, "reason": "For one"}
    api.put(f"{ADMIN}/users/{one.user.id}/limits", json=body, headers=boss.headers)
    own = data_api(one.user, "GET", "user_limit_overrides").json()
    assert [r["limit_value"] for r in own] == [7]
    assert data_api(two.user, "GET", "user_limit_overrides").json() == []
    plans = {p["id"] for p in data_api(two.user, "GET", "plans").json()}
    assert plans == {"free_beta", "pro", "enterprise"}


def test_usage_is_private_to_its_owner(api, make_tree, use):
    alice, bob = make_tree(), make_tree()
    use(Fake(), per_minute=100)
    assert check(api, alice).status_code == 200
    assert mine(api, alice.user)["ai"]["requests"] == 1
    assert mine(api, bob.user)["ai"]["requests"] == 0
    assert data_api(bob.user, "GET", "usage_events").json() == []
    assert len(data_api(alice.user, "GET", "usage_events").json()) == 1
    # Not even through the function: asking for someone else's overview is refused.
    database: Database = api.app.state.database
    with pytest.raises(DatabaseError) as caught, database.session(principal(bob.user)) as db:
        db.one("select public.usage_overview(cast(:u as uuid)) as o", u=alice.user.id)
    assert sqlstate(caught.value) == "42501"


def test_nothing_in_a_usage_record_is_the_users_content(api, admin, make_tree, use):
    tree = make_tree()
    use(Fake(), per_minute=100)
    check(api, tree)
    recorded = events(admin, tree.user.id)
    text = json.dumps([e["metadata"] for e in recorded])
    assert "Return" not in text and "connection check" not in text
    assert set(recorded[0]["metadata"]) <= {
        "provider", "model", "purpose", "status", "tokens_reserved", "input_tokens",
        "output_tokens", "tokens_estimated", "latency_ms", "request_id", "error_code",
        "released_because", "duplicate_request_id",
    }  # fmt: skip
