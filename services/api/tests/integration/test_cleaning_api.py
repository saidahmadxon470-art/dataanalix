"""Cleaning uploaded files, against the real local database and Storage."""

import hashlib
import time

import httpx2
import pytest
from helpers import SUPABASE_URL
from test_preview_api import api, cache_dir, preview, upload  # noqa: F401  (fixtures)
from test_uploads import queued

pytestmark = pytest.mark.integration

DATA = (
    b"city,sales,sold_on,code\n"
    b" Toshkent ,10,05.01.2026,007\n"
    b"buxoro,,2026-02-01,008\n"
    b" Toshkent ,10,05.01.2026,007\n"
    b"Buxoro,n/a,2026-02-30,009\n"
    b",50,2026-03-01,010\n"
)
STEPS = [
    {"op": "trim", "columns": []},
    {"op": "drop_duplicates"},
    {"op": "case", "columns": [0], "mode": "title"},
    {"op": "blank_placeholders", "columns": [1]},
    {"op": "fill", "column": 1, "method": "mean"},
    {"op": "convert", "column": 2, "to": "date", "invalid": "empty"},
    {"op": "drop_missing", "columns": [0]},
]


def post(api, user, dataset_id, path, body):  # noqa: F811
    """Asks until the file has been read."""
    for _ in range(100):
        response = api.post(
            f"/api/v1/datasets/{dataset_id}/cleaning{path}", json=body, headers=user.headers
        )
        if response.status_code == 200 and response.json()["status"] == "preparing":
            time.sleep(0.05)
            continue
        return response
    raise AssertionError("still preparing")


def look(api, user, dataset_id, steps=STEPS, sheet=0):  # noqa: F811
    response = post(api, user, dataset_id, "/preview", {"sheet": sheet, "steps": steps})
    assert response.status_code == 200, response.text
    return response.json()


def save(api, user, dataset_id, token, steps=STEPS, name="Clean sales"):  # noqa: F811
    body = {"sheet": 0, "steps": steps, "token": token, "name": name}
    return post(api, user, dataset_id, "", body)


def get(api, user, path):  # noqa: F811
    return api.get(f"/api/v1{path}", headers=user.headers)


def test_preview_says_what_would_change_and_saves_nothing(api, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)

    body = look(api, tree.user, dataset["id"])
    summary = body["summary"]
    assert body["status"] == "ready" and len(body["token"]) == 64
    assert (summary["rows_before"], summary["rows_after"], summary["rows_removed"]) == (5, 3, 2)
    assert [(s["op"], s["cells_changed"], s["rows_removed"]) for s in summary["steps"]] == [
        ("trim", 2, 0),
        ("drop_duplicates", 0, 1),
        ("case", 1, 0),
        ("blank_placeholders", 1, 0),
        ("fill", 2, 0),
        ("convert", 2, 0),
        ("drop_missing", 0, 1),
    ]
    assert [c["changed"] for c in summary["columns"]] == [2, 2, 2, 0]
    sales = summary["columns"][1]
    assert (sales["type_before"], sales["type_after"]) == ("text", "integer")
    assert (sales["missing_before"], sales["missing_after"]) == (1, 0)
    assert {"row": 1, "column": 0, "before": " Toshkent ", "after": "Toshkent"} in summary[
        "changed_examples"
    ]
    assert [r["row"] for r in summary["removed_examples"]] == [3, 5]
    assert get(api, tree.user, f"/datasets/{dataset['id']}/versions").json() == []


def test_apply_makes_a_linked_copy_and_leaves_the_original(api, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    token = look(api, tree.user, dataset["id"])["token"]

    response = save(api, tree.user, dataset["id"], token)
    assert response.status_code == 201, response.text
    created, run = response.json()["dataset"], response.json()["run"]
    assert created["parent_id"] == dataset["id"] and created["name"] == "Clean sales"
    assert created["original_filename"] == "sales-cleaned.csv"

    saved = get(api, tree.user, f"/datasets/{created['id']}/file").content
    assert saved.decode("utf-8-sig").splitlines() == [
        "city,sales,sold_on,code",
        "Toshkent,10,2026-01-05,007",
        "Buxoro,30,2026-02-01,008",
        "Buxoro,30,,009",
    ]
    original = get(api, tree.user, f"/datasets/{dataset['id']}/file").content
    assert hashlib.sha256(original).digest() == hashlib.sha256(DATA).digest()
    assert preview(api, tree.user, created["id"])["total_rows"] == 3

    assert (run["operation"], run["status"]) == ("clean", "succeeded")
    assert run["parameters"]["steps"][1] == {"op": "drop_duplicates"}
    assert run["result"]["result_dataset_id"] == created["id"]
    history = get(api, tree.user, f"/datasets/{dataset['id']}/analysis-runs").json()["items"]
    assert [item["id"] for item in history] == [run["id"]]
    versions = get(api, tree.user, f"/datasets/{dataset['id']}/versions").json()
    assert [v["id"] for v in versions] == [created["id"]]


def test_empty_cells_are_put_back_from_the_file_itself(api, make_tree):  # noqa: F811
    goods = [("Non", "Food", 4), ("Sovun", "Soap", 7), ("Choy", "Drinks", 15), ("Suv", "Drinks", 3)]
    rows = [
        [name, kind, str(1 + i % 5), str(price + i % 3), str((1 + i % 5) * (price + i % 3))]
        for i, (name, kind, price) in enumerate(goods * 6)
    ]
    whole = [",".join(row) for row in rows]
    rows[5][1] = rows[9][3] = rows[14][4] = ""
    text = "\n".join(["good,kind,pieces,price,sum", *(",".join(row) for row in rows)])
    tree = make_tree()
    dataset = upload(api, tree, text.encode())

    # Without a step nothing is changed: it is only told what is empty, and what fills it.
    first = look(api, tree.user, dataset["id"], [])["summary"]
    assert (first["cells_changed"], first["rows_removed"]) == (0, 0)
    assert [(gap["column"], gap["missing"], gap["restored"]) for gap in first["gaps"]] == [
        (1, 1, 1),
        (3, 1, 1),
        (4, 1, 1),
    ]
    steps = [gap["step"] for gap in first["gaps"]]
    after = look(api, tree.user, dataset["id"], steps)
    assert after["summary"]["gaps"] == []
    created = save(api, tree.user, dataset["id"], after["token"], steps).json()["dataset"]
    saved = get(api, tree.user, f"/datasets/{created['id']}/file").content.decode("utf-8-sig")
    assert saved.splitlines()[1:] == whole

    refused = save(api, tree.user, dataset["id"], after["token"], [])
    assert refused.status_code == 422  # there is nothing to save without a step


def test_deleting_the_original_removes_its_versions_and_files(api, make_tree, admin):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    token = look(api, tree.user, dataset["id"])["token"]
    created = save(api, tree.user, dataset["id"], token).json()["dataset"]
    second = look(api, tree.user, created["id"], [{"op": "case", "columns": [0], "mode": "upper"}])
    steps = [{"op": "case", "columns": [0], "mode": "upper"}]
    grandchild = save(api, tree.user, created["id"], second["token"], steps).json()["dataset"]

    gone = api.delete(f"/api/v1/datasets/{dataset['id']}", headers=tree.user.headers)
    assert gone.status_code == 204
    for item in (dataset, created, grandchild):
        assert get(api, tree.user, f"/datasets/{item['id']}").status_code == 404
    assert queued(admin, tree.user) == 0  # all three files left storage


def test_what_cannot_be_done_is_refused_and_changes_nothing(api, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    url = dataset["id"]

    for steps, code, step in [
        ([{"op": "fill", "column": 0, "method": "mean"}], "clean_wrong_type", 0),
        ([{"op": "trim"}, {"op": "drop_missing", "columns": [9]}], "clean_bad_column", 1),
        ([{"op": "fill", "column": 3, "method": "value", "value": "  "}], "clean_bad_value", 0),
    ]:
        body = look(api, tree.user, url, steps)
        assert (body["status"], body["error_code"], body["failed_step"]) == ("failed", code, step)

    unknown = {"steps": [{"op": "shuffle"}]}
    assert post(api, tree.user, url, "/preview", unknown).status_code == 422

    token = look(api, tree.user, url)["token"]
    stale = save(api, tree.user, url, token, STEPS[:2])
    assert (stale.status_code, stale.json()["error"]["code"]) == (409, "clean_stale")

    nothing = [{"op": "drop_missing", "columns": [3]}]
    refused = save(api, tree.user, url, look(api, tree.user, url, nothing)["token"], nothing)
    assert (refused.status_code, refused.json()["error"]["code"]) == (422, "clean_no_change")
    assert get(api, tree.user, f"/datasets/{url}/versions").json() == []


def test_a_failed_save_is_recorded_and_leaves_no_dataset(api, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    token = look(api, tree.user, dataset["id"])["token"]
    storage = api.app.state.storage._client
    working = storage.base_url
    storage.base_url = "http://127.0.0.1:1"
    try:
        response = save(api, tree.user, dataset["id"], token)
    finally:
        storage.base_url = working

    assert response.status_code == 503, response.text
    assert get(api, tree.user, f"/datasets/{dataset['id']}/versions").json() == []
    [run] = get(api, tree.user, f"/datasets/{dataset['id']}/analysis-runs").json()["items"]
    assert (run["status"], run["error_message"]) == ("failed", "service_unavailable")


def test_only_the_owner_can_clean_and_history_cannot_be_forged(api, make_tree):  # noqa: F811
    tree, other = make_tree(), make_tree()
    dataset = upload(api, tree, DATA)
    url = f"/api/v1/datasets/{dataset['id']}/cleaning/preview"
    body = {"steps": [{"op": "drop_duplicates"}]}

    assert api.post(url, json=body).status_code == 401
    assert api.post(url, json=body, headers=other.user.headers).status_code == 404
    assert save(api, other.user, dataset["id"], "0" * 64).status_code == 404
    assert get(api, other.user, f"/datasets/{dataset['id']}/versions").status_code == 404

    forged = httpx2.post(
        f"{SUPABASE_URL}/rest/v1/analysis_runs",
        headers=tree.user.data_api_headers,
        json={
            "workspace_id": dataset["workspace_id"],
            "dataset_id": dataset["id"],
            "operation": "clean",
            "operation_version": "1",
        },
    )
    assert forged.status_code == 403
    linked = httpx2.patch(
        f"{SUPABASE_URL}/rest/v1/datasets?id=eq.{dataset['id']}",
        headers=tree.user.data_api_headers,
        json={"parent_id": tree.dataset["id"]},
    )
    assert linked.status_code == 403


def test_text_that_looks_like_a_formula_is_warned_about_and_kept(api, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, b"note,amount\n=1+1,-5\n=1+1,-5\nplain,+7\n")
    steps = [{"op": "drop_duplicates"}]

    body = look(api, tree.user, dataset["id"], steps)
    assert body["summary"]["formula_cells"] == 1
    assert body["summary"]["warnings"] == ["formula_text"]

    created = save(api, tree.user, dataset["id"], body["token"], steps).json()["dataset"]
    saved = get(api, tree.user, f"/datasets/{created['id']}/file").content
    assert saved.decode("utf-8-sig").splitlines() == ["note,amount", "=1+1,-5", "plain,+7"]
