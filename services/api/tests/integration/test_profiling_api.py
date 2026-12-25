"""Profiles of uploaded files, against the real local database and Storage."""

import hashlib
import io
import time

import httpx2
import pytest
from files import XLSX_TYPE
from helpers import SUPABASE_URL
from openpyxl import Workbook
from test_preview_api import api, cache_dir, preview, upload  # noqa: F401  (fixtures)

pytestmark = pytest.mark.integration

DATA = (
    b"city,sales,sold_on\n"
    b"Toshkent,10,2026-01-05\n"
    b"Buxoro,20,2026-02-01\n"
    b"Toshkent,10,2026-01-05\n"
    b"toshkent,,2026-02-30\n"
    b"Buxoro,30\n"
)


def profile(api, user, dataset_id):  # noqa: F811
    """Asks until the work is done."""
    for _ in range(200):
        response = api.get(f"/api/v1/datasets/{dataset_id}/profile", headers=user.headers)
        assert response.status_code == 200, response.text
        if response.json()["status"] != "preparing":
            return response.json()
        time.sleep(0.05)
    raise AssertionError("still preparing")


def data_api(user, publishable_key, method, query="", **kwargs):
    return httpx2.request(
        method,
        f"{SUPABASE_URL}/rest/v1/dataset_profiles{query}",
        headers=user.data_api_headers,
        **kwargs,
    )


def test_a_csv_is_profiled_and_the_file_is_left_alone(api, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)

    body = profile(api, tree.user, dataset["id"])
    assert body["status"] == "ready"
    [sheet] = body["sheets"]
    assert (sheet["rows"], sheet["cells"], sheet["missing_cells"]) == (5, 15, 2)
    assert (sheet["duplicate_rows"], sheet["duplicate_percent"]) == (1, 20.0)
    assert sheet["duplicate_examples"] == [1]
    city, sales, sold_on = sheet["columns"]
    assert city["unique"] == 3
    assert [f["code"] for f in city["findings"]] == ["inconsistent_spelling"]
    assert sales["numeric"]["mean"] == 17.5 and sales["numeric"]["median"] == 15
    assert (sales["empties"], sold_on["nulls"]) == (1, 1)
    assert sold_on["read_as"] is None  # 3 of 4 filled cells are dates: not nearly all
    assert [f["code"] for f in sold_on["findings"]] == ["high_missing", "invalid_date"]

    original = api.get(f"/api/v1/datasets/{dataset['id']}/file", headers=tree.user.headers)
    assert hashlib.sha256(original.content).digest() == hashlib.sha256(DATA).digest()


def test_the_profile_tells_the_key_and_the_column_that_was_calculated(api, make_tree):  # noqa: F811
    tree = make_tree()
    rows = "".join(f"{n},{500 + n % 7 * 100},{1 + n % 3}\n" for n in range(1, 31))
    dataset = upload(api, tree, f"id,price,quantity\n{rows}".encode())
    [sheet] = profile(api, tree.user, dataset["id"])["sheets"]
    assert sheet["key_column"] == 0 and sheet["made"] == 3
    assert [column["name"] for column in sheet["columns"]][3] == "price × quantity"

    # Nothing tells these sales apart, so equal ones are not called copies.
    rows = "".join(f"non,{500 + n % 3 * 100}\n" for n in range(30))
    dataset = upload(api, tree, f"product,sales\n{rows}".encode(), name="plain.csv")
    [sheet] = profile(api, tree.user, dataset["id"])["sheets"]
    assert sheet["key_column"] is None and sheet["made"] is None and sheet["duplicate_rows"] == 27


def test_every_sheet_of_a_workbook_and_an_empty_one(api, make_tree):  # noqa: F811
    tree = make_tree()
    book = Workbook()
    book.active.title = "Sales"
    book.active.append(["city", "sales"])
    book.active.append(["Buxoro", 5])
    book.create_sheet("Nothing")
    content = io.BytesIO()
    book.save(content)
    dataset = upload(api, tree, content.getvalue(), "book.xlsx", XLSX_TYPE)

    sheets = profile(api, tree.user, dataset["id"])["sheets"]
    assert [(s["name"], s["rows"], len(s["columns"])) for s in sheets] == [
        ("Sales", 1, 2),
        ("Nothing", 0, 0),
    ]
    assert sheets[1]["complete_percent"] is None


def test_the_profile_is_computed_once_and_survives_the_cache(api, make_tree, cache_dir):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    first = profile(api, tree.user, dataset["id"])
    for path in cache_dir.glob("*.sqlite"):
        path.unlink()

    again = api.get(f"/api/v1/datasets/{dataset['id']}/profile", headers=tree.user.headers)
    assert again.json() == first
    assert not list(cache_dir.glob("*.sqlite"))  # the file was not read a second time


def test_only_the_owner_can_read_it_and_nobody_can_write_it(api, make_tree, publishable_key):  # noqa: F811
    tree, other = make_tree(), make_tree()
    dataset = upload(api, tree, DATA)
    url = f"/api/v1/datasets/{dataset['id']}/profile"

    assert api.get(url).status_code == 401
    assert api.get(url, headers=other.user.headers).status_code == 404
    profile(api, tree.user, dataset["id"])
    assert api.get(url, headers=other.user.headers).status_code == 404

    query = f"?dataset_id=eq.{dataset['id']}"
    mine = data_api(tree.user, publishable_key, "GET", query)
    assert len(mine.json()) == 1
    assert data_api(other.user, publishable_key, "GET", query).json() == []
    forged = data_api(tree.user, publishable_key, "PATCH", query, json={"profile": {}})
    assert forged.status_code == 403
    assert data_api(tree.user, publishable_key, "DELETE", query).status_code == 403

    gone = api.delete(f"/api/v1/datasets/{dataset['id']}", headers=tree.user.headers)
    assert gone.status_code == 204
    assert data_api(tree.user, publishable_key, "GET", query).json() == []


def test_storage_being_down_is_reported_and_retried(api, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    storage = api.app.state.storage._client
    working = storage.base_url
    storage.base_url = "http://127.0.0.1:1"

    failed = profile(api, tree.user, dataset["id"])
    assert failed == {"status": "failed", "error_code": "unavailable", "sheets": []}
    storage.base_url = working
    assert profile(api, tree.user, dataset["id"])["status"] == "ready"
