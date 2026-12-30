"""Analysis of uploaded and cleaned files, against the real local database and Storage."""

import json
import time

import httpx2
import pytest
from helpers import SUPABASE_URL
from test_preview_api import api, cache_dir, preview, upload  # noqa: F401  (fixtures)

from app.analysis import service
from app.dashboard import source

pytestmark = pytest.mark.integration

DATA = (
    b"city,sales,sold_on\n"
    b"Tashkent,100,2026-01-05\n"
    b"Tashkent,200,2026-01-20\n"
    b"Samarkand,300,2026-02-03\n"
    b"Samarkand,400,2026-04-10\n"
    b"Bukhara,,2026-04-11\n"
    b",600,\n"
)
SUM = {"fn": "sum", "column": 1}


def ask(api, user, dataset_id, body):  # noqa: F811
    """Asks until the file has been read."""
    for _ in range(100):
        response = api.post(
            f"/api/v1/datasets/{dataset_id}/analysis", json=body, headers=user.headers
        )
        if response.status_code == 200 and response.json()["status"] == "preparing":
            time.sleep(0.05)
            continue
        return response
    raise AssertionError("still preparing")


def answer(api, user, dataset_id, body):  # noqa: F811
    response = ask(api, user, dataset_id, body)
    assert response.status_code == 200, response.text
    return response.json()


def get(api, user, path):  # noqa: F811
    return api.get(f"/api/v1{path}", headers=user.headers)


def stored_file(user, path):
    response = httpx2.get(
        f"{SUPABASE_URL}/storage/v1/object/authenticated/datasets/{path}",
        headers=user.data_api_headers,
    )
    assert response.status_code == 200, response.text
    return response.content


def test_a_result_is_calculated_and_recorded(api, make_tree, admin):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)

    body = answer(
        api,
        tree.user,
        dataset["id"],
        {"operation": "aggregate", "group_by": [0], "measures": [SUM], "sort_by": 0},
    )
    assert body["status"] == "succeeded" and body["engine"] == "pandas"
    assert body["data"]["totals"] == [1600]
    assert [(g["key"], g["values"]) for g in body["data"]["groups"]] == [
        (["Samarkand"], [700]),
        ([None], [600]),
        (["Tashkent"], [300]),
        (["Bukhara"], [None]),
    ]
    assert body["source"]["dataset_id"] == dataset["id"] and body["source"]["parent_id"] is None
    assert len(body["source"]["content_sha256"]) == 64
    assert [c["name"] for c in body["columns"]] == ["city", "sales"]
    assert (body["rows_total"], body["rows_used"]) == (6, 6)
    assert body["warnings"] == [
        {"code": "missing_excluded", "column": column, "count": 1} for column in (0, 1)
    ]

    run = get(api, tree.user, f"/analysis-runs/{body['run_id']}").json()
    assert (run["operation"], run["operation_version"], run["status"]) == (
        "aggregate",
        service.VERSION,
        "succeeded",
    )
    assert run["parameters"]["measures"] == [SUM] and run["parameters"]["filters"] == []
    assert run["result"]["data"] == body["data"]
    assert run["result"]["source"]["content_sha256"] == body["source"]["content_sha256"]
    assert run["warnings"] == ["missing_excluded"]
    assert run["started_at"] <= run["finished_at"]

    # Reading never changes the file.
    [[path]] = admin.run(
        "select storage_path from public.datasets where id = :id", id=dataset["id"]
    )
    assert stored_file(tree.user, path) == DATA


def test_filters_trend_and_the_same_answer_twice(api, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    body = {
        "operation": "trend",
        "column": 2,
        "period": "quarter",
        "measure": SUM,
        "filters": [{"column": 0, "op": "in", "value": ["Tashkent", "Samarkand"]}],
    }
    first = answer(api, tree.user, dataset["id"], body)
    assert [(p["period"], p["result"]) for p in first["data"]["series"]] == [
        ("2026-Q1", 600),
        ("2026-Q2", 400),
    ]
    assert first["rows_used"] == 4
    assert answer(api, tree.user, dataset["id"], body)["data"] == first["data"]


def test_history_does_not_keep_copies_of_rows(api, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    body = answer(api, tree.user, dataset["id"], {"operation": "rows", "columns": [0, 1]})
    assert body["data"]["rows"][0] == {"row": 1, "values": ["Tashkent", "100"]}
    run = get(api, tree.user, f"/analysis-runs/{body['run_id']}").json()
    assert run["result"]["data"] == {"columns": [0, 1], "matched": 6}
    assert "Tashkent" not in json.dumps(run)


def test_a_cleaned_version_is_analysed_as_itself(api, make_tree):  # noqa: F811
    tree = make_tree()
    source = upload(api, tree, DATA)
    steps = [{"op": "drop_missing", "columns": [0, 1]}]
    url = f"/api/v1/datasets/{source['id']}/cleaning"
    for _ in range(100):
        look = api.post(f"{url}/preview", json={"steps": steps}, headers=tree.user.headers).json()
        if look["status"] != "preparing":
            break
        time.sleep(0.05)
    saved = api.post(
        url,
        json={"steps": steps, "token": look["token"], "name": "Clean"},
        headers=tree.user.headers,
    ).json()["dataset"]

    total = {"operation": "aggregate", "measures": [SUM]}
    cleaned = answer(api, tree.user, saved["id"], total)
    assert cleaned["data"]["totals"] == [1000] and cleaned["rows_total"] == 4
    assert cleaned["source"]["parent_id"] == source["id"]
    assert answer(api, tree.user, source["id"], total)["data"]["totals"] == [1600]


def test_a_refused_analysis_says_why_and_is_recorded(api, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    body = answer(
        api, tree.user, dataset["id"], {"operation": "outliers", "column": 0, "method": "mad"}
    )
    assert (body["status"], body["error_code"], body["error_column"]) == (
        "failed",
        "analysis_wrong_type",
        0,
    )
    assert body["data"] is None
    run = get(api, tree.user, f"/analysis-runs/{body['run_id']}").json()
    assert (run["status"], run["error_message"], run["result"]) == (
        "failed",
        "analysis_wrong_type",
        None,
    )


def test_an_unexpected_failure_does_not_log_values(api, make_tree, monkeypatch, caplog):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)

    value = " ".join(["secret", "cell", "value"])  # not spelled out in any source line

    def broken(*_):
        raise ValueError(value)

    monkeypatch.setattr(service, "_execute", broken)
    body = answer(api, tree.user, dataset["id"], {"operation": "summary", "columns": [0]})
    assert (body["status"], body["error_code"]) == ("failed", "analysis_failed")
    assert "ValueError" in caplog.text and "secret cell value" not in caplog.text


def test_only_the_owner_can_analyse_a_dataset(api, make_tree, admin):  # noqa: F811
    tree, other = make_tree(), make_tree()
    dataset = upload(api, tree, DATA)
    body = {"operation": "summary", "columns": [1]}

    assert ask(api, other.user, dataset["id"], body).status_code == 404
    assert api.post(f"/api/v1/datasets/{dataset['id']}/analysis", json=body).status_code == 401
    [[count]] = admin.run(
        "select count(*) from public.analysis_runs where dataset_id = :id", id=dataset["id"]
    )
    assert count == 0

    done = answer(api, tree.user, dataset["id"], body)
    assert get(api, other.user, f"/analysis-runs/{done['run_id']}").status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"operation": "python", "code": "import os"},
        {"operation": "summary", "columns": [0], "sql": "select 1"},
        {"operation": "summary", "columns": ["city"]},
        {"operation": "rows", "columns": [0], "limit": 100_000},
        {"operation": "summary", "columns": [0], "filters": [{"column": 0, "op": "exec"}]},
        {
            "operation": "rows",
            "columns": [0],
            "filters": [{"column": 0, "op": "eq", "value": "a\u0000"}],
        },
    ],
)
def test_requests_outside_the_fixed_shapes_are_refused(api, make_tree, body):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    response = ask(api, tree.user, dataset["id"], body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_too_many_at_once(api, make_tree, monkeypatch):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    preview(api, tree.user, dataset["id"])

    class Full:
        def acquire(self, blocking):
            return False

    monkeypatch.setattr(service, "_slots", Full())
    monkeypatch.setattr(service, "QUEUE_SECONDS", 0)
    response = ask(api, tree.user, dataset["id"], {"operation": "summary", "columns": [0]})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "analysis_busy"


def test_a_large_table_is_analysed_on_disk(api, make_tree, monkeypatch):  # noqa: F811
    """The same request, with the table counted as large enough for DuckDB."""
    tree = make_tree()
    dataset = upload(api, tree, DATA)

    class Large(source.IndexSource):
        def __init__(self, *args):
            super().__init__(*args)
            self.rows = 10**9

    monkeypatch.setattr(source, "IndexSource", Large)
    body = answer(api, tree.user, dataset["id"], {"operation": "aggregate", "measures": [SUM]})
    assert (body["status"], body["engine"]) == ("succeeded", "duckdb")
    assert body["data"]["totals"] == [1600]
