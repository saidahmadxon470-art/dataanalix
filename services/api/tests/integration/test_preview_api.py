"""Previews of uploaded files, against the real local database and Storage."""

import time

import httpx2
import pytest
from fastapi.testclient import TestClient
from files import CSV, XLSX_TYPE, xlsx
from helpers import API_DB_URL, SUPABASE_URL, make_settings, upload_as

from app.main import create_app

pytestmark = pytest.mark.integration


@pytest.fixture
def cache_dir(tmp_path):
    return tmp_path / "previews"


@pytest.fixture
def api(publishable_key, cache_dir):
    settings = make_settings(
        database_url=API_DB_URL,
        supabase_url=SUPABASE_URL,
        supabase_publishable_key=publishable_key,
        preview_cache_dir=cache_dir,
    )
    with TestClient(create_app(settings)) as client:
        yield client


def upload(api, tree, content=CSV, name="sales.csv", content_type="text/csv"):
    response = upload_as(api, tree.user, tree.project["id"], name, content, content_type)
    assert response.status_code == 200, response.text
    return response.json()


def preview(api, user, dataset_id, **params):
    """Asks until the file has been read."""
    url = f"/api/v1/datasets/{dataset_id}/preview"
    until = time.monotonic() + 60  # a laptop on its battery reads a large file slowly
    while time.monotonic() < until:
        response = api.get(url, params=params, headers=user.headers)
        assert response.status_code == 200, response.text
        if response.json()["status"] != "preparing":
            return response.json()
        time.sleep(0.05)
    raise AssertionError("still preparing")


def test_csv_preview_search_sort_and_the_recorded_size(api, make_tree):
    tree = make_tree()
    dataset = upload(api, tree)

    body = preview(api, tree.user, dataset["id"])
    assert body["status"] == "ready"
    assert [(c["name"], c["type"]) for c in body["columns"]] == [
        ("region", "text"),
        ("sales", "integer"),
    ]
    assert body["rows"] == [
        {"n": 1, "values": ["Tashkent", "120"]},
        {"n": 2, "values": ["Samarkand", "80"]},
    ]
    assert (body["total_rows"], body["matched_rows"], body["page"]) == (2, 2, 1)
    assert "storage" not in str(body).lower()

    sorted_body = preview(api, tree.user, dataset["id"], sort=1, order="asc")
    assert [row["n"] for row in sorted_body["rows"]] == [2, 1]
    found = preview(api, tree.user, dataset["id"], search="TASH")
    assert (found["matched_rows"], found["rows"][0]["n"]) == (1, 1)

    recorded = api.get(f"/api/v1/datasets/{dataset['id']}", headers=tree.user.headers).json()
    assert (recorded["row_count"], recorded["column_count"]) == (2, 2)
    assert recorded["column_names"] == ["region", "sales"]
    original = api.get(f"/api/v1/datasets/{dataset['id']}/file", headers=tree.user.headers)
    assert original.content == CSV


def test_xlsx_preview(api, make_tree):
    tree = make_tree()
    dataset = upload(api, tree, xlsx(), "book.xlsx", XLSX_TYPE)

    body = preview(api, tree.user, dataset["id"])
    assert (body["sheets"], body["columns"]) == (["Sales"], [{"name": "sales", "type": "integer"}])
    assert body["rows"] == [{"n": 1, "values": ["120"]}]


def test_only_the_owner_sees_rows_even_once_prepared(api, make_tree, make_user):
    tree, other = make_tree(), make_user()
    dataset = upload(api, tree)
    preview(api, tree.user, dataset["id"])  # the index now exists
    url = f"/api/v1/datasets/{dataset['id']}/preview"

    assert api.get(url).status_code == 401
    response = api.get(url, headers=other.headers)
    assert response.status_code == 404 and "Tashkent" not in response.text


def test_a_record_without_a_file_has_no_preview(api, make_tree):
    tree = make_tree()

    url = f"/api/v1/datasets/{tree.dataset['id']}/preview"
    assert api.get(url, headers=tree.user.headers).status_code == 404


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"limit": 201},
        {"order": "asc; drop table x"},
        {"sort": "region"},
        {"sort": -1},
        {"search": "x" * 201},
        {"sheet": 50},
    ],
)
def test_bad_parameters_are_refused(api, make_tree, params):
    tree = make_tree()
    dataset = upload(api, tree)

    url = f"/api/v1/datasets/{dataset['id']}/preview"
    assert api.get(url, params=params, headers=tree.user.headers).status_code == 422


def test_a_column_or_sheet_the_file_does_not_have(api, make_tree):
    tree = make_tree()
    dataset = upload(api, tree)
    preview(api, tree.user, dataset["id"])

    url = f"/api/v1/datasets/{dataset['id']}/preview"
    for params in ({"sort": 2}, {"sheet": 1}):
        response = api.get(url, params=params, headers=tree.user.headers)
        assert (response.status_code, response.json()["error"]["code"]) == (422, "invalid_value")


@pytest.mark.parametrize("what", ["dataset", "project"])
def test_deleting_removes_the_prepared_copy(api, make_tree, cache_dir, what):
    tree = make_tree()
    dataset = upload(api, tree)
    preview(api, tree.user, dataset["id"])
    assert len(list(cache_dir.glob("*.sqlite"))) == 1

    target = dataset["id"] if what == "dataset" else tree.project["id"]
    api.delete(f"/api/v1/{what}s/{target}", headers=tree.user.headers)

    assert list(cache_dir.iterdir()) == []


def test_storage_being_down_is_reported_and_retried(api, make_tree):
    tree = make_tree()
    dataset = upload(api, tree)
    storage = api.app.state.storage._client
    working = storage.base_url
    storage.base_url = "http://127.0.0.1:1"

    failed = preview(api, tree.user, dataset["id"])
    assert (failed["status"], failed["error_code"], failed["rows"]) == (
        "failed",
        "unavailable",
        [],
    )
    storage.base_url = working
    assert preview(api, tree.user, dataset["id"])["status"] == "ready"


def test_the_size_cannot_be_written_through_the_data_api(api, make_tree):
    tree = make_tree()
    response = httpx2.patch(
        f"{SUPABASE_URL}/rest/v1/datasets?id=eq.{tree.dataset['id']}",
        headers=tree.user.data_api_headers,
        json={"row_count": 999},
    )
    assert response.status_code in (401, 403)


def test_a_waiting_server_answers_at_once_and_from_any_instance(
    api, make_tree, publishable_key, tmp_path
):
    """As on a host whose instances share nothing and stop when their answer is out."""
    tree = make_tree()
    url = f"/api/v1/datasets/{upload(api, tree)['id']}"
    total = {"operation": "aggregate", "measures": [{"fn": "sum", "column": 1}]}
    for number, (method, path, body, done) in enumerate(
        [
            ("GET", "preview", None, "ready"),
            ("GET", "profile", None, "ready"),
            ("GET", "report-columns", None, "ready"),
            ("POST", "analysis", total, "succeeded"),
        ]
    ):
        settings = make_settings(
            database_url=API_DB_URL,
            supabase_url=SUPABASE_URL,
            supabase_publishable_key=publishable_key,
            preview_cache_dir=tmp_path / f"instance-{number}",
            preview_wait_seconds=20,
        )
        with TestClient(create_app(settings)) as instance:
            answer = instance.request(method, f"{url}/{path}", json=body, headers=tree.user.headers)
            assert (path, answer.json()["status"]) == (path, done)
