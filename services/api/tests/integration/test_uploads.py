"""Uploads against the real local Supabase database and Storage."""

import gzip
import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from files import CSV, XLSX_TYPE, xlsx
from helpers import ADMIN_DB_URL, API_DB_URL, SUPABASE_URL, make_settings, upload_as
from pg8000.native import Connection

from app.db.database import connection_arguments
from app.main import create_app

pytestmark = pytest.mark.integration

OBJECTS = f"{SUPABASE_URL}/storage/v1/object"


def send(api, user, project_id, name="sales.csv", content=CSV, content_type="text/csv"):
    return upload_as(api, user, project_id, name, content, content_type)


def start(api, tree):
    """The first of the three steps: where the file goes."""
    response = api.post(
        f"/api/v1/projects/{tree.project['id']}/uploads",
        json={"filename": "sales.csv", "size_bytes": len(CSV), "content_type": "text/csv"},
        headers=tree.user.headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def put(target, content=CSV, headers=None):
    """The second step, as a browser takes it: straight to Storage, with no token or cookie."""
    return httpx2.put(
        SUPABASE_URL + target["path"],
        content=content,
        headers={"Content-Type": target["content_type"]} | (headers or {}),
        timeout=20,
    )


def end(api, user, target, method="post"):
    """The third step, or giving up."""
    url = f"/api/v1/datasets/{target['dataset_id']}/upload"
    return api.request(method, url, headers=user.headers)


def ids(api, user) -> set[str]:
    items = api.get("/api/v1/datasets", headers=user.headers).json()["items"]
    return {item["id"] for item in items}


@pytest.fixture
def stored(admin):
    """Paths in the bucket under a user's folder."""

    def paths(user) -> list[str]:
        rows = admin.run(
            "select name from storage.objects"
            " where bucket_id = 'datasets' and name like :prefix order by name",
            prefix=f"{user.id}/%",
        )
        return [row[0] for row in rows]

    return paths


@pytest.fixture
def row(admin):
    def read(dataset_id: str) -> str:
        return admin.run("select storage_path from public.datasets where id = :i", i=dataset_id)[0][
            0
        ]

    return read


def queued(admin, user) -> int:
    return admin.run("select count(*) from public.file_deletions where owner_id = :o", o=user.id)[
        0
    ][0]


@pytest.mark.parametrize(
    "name, content, content_type, stored_type",
    [
        ("savdo 2026.csv", CSV, "application/vnd.ms-excel", "text/csv"),
        ("hisobot.xlsx", xlsx(), XLSX_TYPE, XLSX_TYPE),
    ],
)
def test_upload_keeps_the_original_and_records_it(
    api, make_tree, stored, row, name, content, content_type, stored_type
):
    tree = make_tree()
    response = send(api, tree.user, tree.project["id"], name, content, content_type)
    assert response.status_code == 200, response.text
    dataset = response.json()

    assert dataset["original_filename"] == name
    assert dataset["name"] == name.rsplit(".", 1)[0]
    assert dataset["source_format"] == name.rsplit(".", 1)[1]
    assert (dataset["size_bytes"], dataset["status"]) == (len(content), "ready")
    assert dataset["content_sha256"] == hashlib.sha256(content).hexdigest()
    assert dataset["owner_id"] == tree.user.id
    assert dataset["project_id"] == tree.project["id"]
    assert dataset["uploaded_at"]
    # Left for profiling in a later phase.
    assert (dataset["row_count"], dataset["column_count"], dataset["column_names"]) == (
        None,
        None,
        None,
    )
    assert "storage_path" not in dataset

    path = row(dataset["id"])
    assert stored(tree.user) == [path]
    assert path.startswith(f"{tree.user.id}/{tree.project['id']}/")
    assert path.endswith(f"/original.{dataset['source_format']}")
    original = httpx2.get(
        f"{OBJECTS}/authenticated/datasets/{path}", headers=tree.user.data_api_headers
    )
    assert original.content == content
    assert original.headers["content-type"].startswith(stored_type)

    download = api.get(f"/api/v1/datasets/{dataset['id']}/file", headers=tree.user.headers)
    assert download.content == content
    assert download.headers["content-type"].startswith(stored_type)
    assert download.headers["content-disposition"] == f"attachment; filename*=UTF-8''{quote(name)}"


def test_the_same_file_name_twice_gives_two_files(api, make_tree, stored):
    tree = make_tree()
    first = send(api, tree.user, tree.project["id"])
    second = send(api, tree.user, tree.project["id"], content=CSV + b"Bukhara,5\n")

    assert (first.status_code, second.status_code) == (200, 200)
    assert first.json()["id"] != second.json()["id"]
    assert len(set(stored(tree.user))) == 2


def test_a_path_in_the_file_name_goes_nowhere(api, make_tree, stored):
    tree = make_tree()
    response = send(api, tree.user, tree.project["id"], "../../another-user/x.csv")

    assert response.json()["original_filename"] == "x.csv"
    assert stored(tree.user)[0].startswith(f"{tree.user.id}/")


@pytest.mark.parametrize(
    "name, content, content_type, status, code",
    [
        ("notes.txt", CSV, "text/plain", 415, "unsupported_type"),
        ("photo.csv", b"\x89PNG\r\n\x1a\n", "text/csv", 415, "unsupported_type"),
        ("a.csv", CSV, "image/png", 415, "unsupported_type"),
        ("empty.csv", b"", "text/csv", 422, "empty_file"),
        ("broken.csv", b'a,b\n"open,1\n', "text/csv", 422, "malformed_csv"),
        ("latin.csv", b"a\n\xff\n", "text/csv", 422, "not_utf8"),
        ("broken.xlsx", xlsx()[:300], XLSX_TYPE, 422, "invalid_xlsx"),
        ("renamed.xlsx", CSV, XLSX_TYPE, 422, "invalid_xlsx"),
    ],
)
def test_refused_files_leave_nothing_behind(
    api, admin, make_tree, stored, name, content, content_type, status, code
):
    tree = make_tree()
    response = send(api, tree.user, tree.project["id"], name, content, content_type)

    assert (response.status_code, response.json()["error"]["code"]) == (status, code)
    assert stored(tree.user) == []
    assert ids(api, tree.user) == {tree.dataset["id"]}


def small_api(publishable_key, **settings):
    return TestClient(
        create_app(
            make_settings(
                database_url=API_DB_URL,
                supabase_url=SUPABASE_URL,
                supabase_publishable_key=publishable_key,
                **settings,
            )
        )
    )


def test_a_person_is_told_the_largest_file_that_their_plan_takes(publishable_key, make_tree):
    tree = make_tree()
    with small_api(publishable_key) as api:
        told = api.get("/api/v1/uploads/limits", headers=tree.user.headers).json()["max_bytes"]
        usage = api.get("/api/v1/usage", headers=tree.user.headers).json()
    [plan] = [item["limit"] for item in usage["limits"] if item["metric"] == "file_bytes"]
    assert told == plan == 26214400  # the server itself would take 50 MB


def test_oversized_files_are_refused_before_they_are_sent(publishable_key, make_tree):
    tree = make_tree()
    with small_api(publishable_key, max_upload_mb=1) as api:
        assert api.get("/api/v1/uploads/limits", headers=tree.user.headers).json() == {
            "max_bytes": 1048576,
            "formats": ["csv", "xlsx"],
        }
        response = send(api, tree.user, tree.project["id"], content=b"a" * 1_200_000)

    assert (response.status_code, response.json()["error"]["code"]) == (413, "file_too_large")


def test_the_storage_quota(publishable_key, make_tree, stored):
    tree = make_tree()
    content = b"a\n" + b"1\n" * 400_000  # 0.8 MB
    with small_api(publishable_key, user_storage_quota_mb=1) as api:
        first = send(api, tree.user, tree.project["id"], content=content)
        second = send(api, tree.user, tree.project["id"], content=content)

        cancelled = send(api, tree.user, tree.project["id"], content=b"a\n1\n")
    assert first.status_code == 200, first.text
    assert (second.status_code, second.json()["error"]["code"]) == (409, "quota_exceeded")
    assert cancelled.status_code == 200  # the refused file does not count
    assert len(stored(tree.user)) == 2


# --- the address that takes the file ---------------------------------------------------------


def test_the_address_takes_only_the_file_that_was_announced(api, make_tree, stored):
    tree = make_tree()
    target = start(api, tree)

    assert set(target) == {"dataset_id", "path", "content_type"}
    for content in (CSV + b"x", CSV[:-1], b"", iter([CSV, b"x" * 100_000])):
        assert put(target, content).is_error
    assert put(target, headers={"Content-Type": "text/html"}).is_error
    elsewhere = target["path"].replace("/original.csv", "/another.csv")
    assert put({**target, "path": elsewhere}).is_error
    assert stored(tree.user) == []

    assert put(target).is_success
    assert end(api, tree.user, target).json()["status"] == "ready"


def test_an_upload_that_is_not_finished_is_not_a_dataset_yet(api, make_tree, stored):
    tree = make_tree()
    target = start(api, tree)
    url = f"/api/v1/datasets/{target['dataset_id']}"
    assert put(target).is_success

    dataset = api.get(url, headers=tree.user.headers).json()
    assert (dataset["status"], dataset["uploaded_at"]) == ("uploading", None)
    assert api.get(f"{url}/file", headers=tree.user.headers).status_code == 404
    assert api.get(f"{url}/preview", headers=tree.user.headers).status_code == 404


def test_a_finished_file_cannot_be_replaced_through_its_address(api, make_tree, stored, row):
    """Not even through one that the owner made with their own token, asking to replace."""
    tree = make_tree()
    target = start(api, tree)
    path = row(target["dataset_id"])
    signed = httpx2.post(
        f"{OBJECTS}/upload/sign/datasets/{path}",
        headers=tree.user.data_api_headers | {"x-upsert": "true"},
        json={},
    )
    own = {**target, "path": f"/storage/v1{signed.json()['url']}"}
    changed = CSV.replace(b"120", b"999")
    assert put(own, changed).is_success and put(own).is_success  # until the file is checked

    assert end(api, tree.user, target).status_code == 200
    for address in (target, own):
        assert put(address, changed, {"x-upsert": "true"}).is_error
    download = api.get(f"/api/v1/datasets/{target['dataset_id']}/file", headers=tree.user.headers)
    assert download.content == CSV


@pytest.mark.parametrize("how", ["cancelled", "deleted"])
def test_the_address_of_an_upload_that_was_given_up_takes_nothing(
    api, admin, make_tree, stored, how
):
    tree = make_tree()
    before, after = start(api, tree), start(api, tree)
    assert put(before).is_success  # sent, but never finished
    for target in (before, after):
        if how == "cancelled":
            assert end(api, tree.user, target, "delete").status_code == 204
        else:
            url = f"/api/v1/datasets/{target['dataset_id']}"
            assert api.delete(url, headers=tree.user.headers).status_code == 204
        assert put(target).is_error

    assert stored(tree.user) == [] and queued(admin, tree.user) == 0
    assert ids(api, tree.user) == {tree.dataset["id"]}


def test_an_upload_is_finished_once_and_only_by_its_owner(api, make_tree, make_user, stored):
    tree, other = make_tree(), make_user()
    target = start(api, tree)
    assert put(target).is_success

    for method in ("post", "delete"):
        assert end(api, other, target, method).status_code == 404
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda _: end(api, tree.user, target), range(4)))
    assert sorted(a.status_code for a in answers) == [200, 409, 409, 409]
    assert end(api, tree.user, target, "delete").status_code == 404  # a dataset now
    assert len(stored(tree.user)) == 1
    assert end(api, tree.user, {"dataset_id": tree.dataset["id"]}).status_code == 409  # no file


def test_finishing_without_a_file_leaves_nothing(api, make_tree):
    tree = make_tree()
    response = end(api, tree.user, start(api, tree))

    assert (response.status_code, response.json()["error"]["code"]) == (503, "service_unavailable")
    assert ids(api, tree.user) == {tree.dataset["id"]}


def test_uploads_left_behind_are_removed_by_a_later_one(api, admin, make_tree, stored):
    tree = make_tree()
    old, recent = start(api, tree), start(api, tree)
    assert put(old).is_success
    admin.run(
        "update public.datasets set created_at = now() - interval '181 minutes' where id = :i",
        i=old["dataset_id"],
    )
    last = start(api, tree)

    assert ids(api, tree.user) == {tree.dataset["id"], recent["dataset_id"], last["dataset_id"]}
    assert stored(tree.user) == [] and queued(admin, tree.user) == 0


def test_a_dataset_deleted_while_its_file_arrives_takes_the_file_with_it(
    api, admin, make_tree, stored, row
):
    """Storage records a file in a transaction of its own; a deletion must not slip by it."""
    tree = make_tree()
    target = start(api, tree)
    url = f"/api/v1/datasets/{target['dataset_id']}"
    storage = Connection(**connection_arguments(ADMIN_DB_URL))
    try:
        storage.run("begin")
        storage.run(
            "insert into storage.objects (bucket_id, name, metadata)"
            " values ('datasets', :n, jsonb_build_object('size', cast(:s as bigint)))",
            n=row(target["dataset_id"]),
            s=len(CSV),
        )
        with ThreadPoolExecutor(1) as pool:
            deleted = pool.submit(api.delete, url, headers=tree.user.headers)
            time.sleep(0.5)
            assert not deleted.done()  # it waits for the file, and then removes it
            storage.run("commit")
            assert deleted.result(20).status_code == 204
        assert stored(tree.user) == [] and queued(admin, tree.user) == 0
    finally:
        storage.close()


def test_only_a_signed_in_owner_can_upload(api, make_tree, make_user, stored):
    tree, stranger = make_tree(), make_user()

    assert send(api, None, tree.project["id"]).status_code == 401
    assert send(api, stranger, tree.project["id"]).status_code == 404
    assert send(api, tree.user, uuid4()).status_code == 404
    assert stored(tree.user) == [] and stored(stranger) == []


def test_another_user_cannot_see_or_delete_a_dataset_or_its_file(
    api, make_tree, make_user, stored, row
):
    tree, other = make_tree(), make_user()
    dataset = send(api, tree.user, tree.project["id"]).json()
    path = row(dataset["id"])
    url = f"/api/v1/datasets/{dataset['id']}"

    assert api.get(url, headers=other.headers).status_code == 404
    assert api.get(f"{url}/file", headers=other.headers).status_code == 404
    assert api.get(f"{url}/file").status_code == 401
    assert api.delete(url, headers=other.headers).status_code == 404

    headers = other.data_api_headers
    assert httpx2.get(f"{OBJECTS}/authenticated/datasets/{path}", headers=headers).is_error
    listed = httpx2.post(f"{OBJECTS}/list/datasets", headers=headers, json={"prefix": tree.user.id})
    assert listed.json() == []
    assert httpx2.post(
        f"{OBJECTS}/sign/datasets/{path}", headers=headers, json={"expiresIn": 60}
    ).is_error
    httpx2.request("DELETE", f"{OBJECTS}/datasets", headers=headers, json={"prefixes": [path]})
    assert stored(tree.user) == [path]
    assert httpx2.get(f"{SUPABASE_URL}/storage/v1/object/public/datasets/{path}").is_error


def test_storage_cannot_be_used_around_the_api(api, make_tree, stored, row):
    """A user's own token, used against Storage directly."""
    tree = make_tree()
    dataset = send(api, tree.user, tree.project["id"]).json()
    path = row(dataset["id"])
    headers = tree.user.data_api_headers | {"Content-Type": "text/csv"}

    unregistered = f"{tree.user.id}/{tree.project['id']}/{uuid4()}/original.csv"
    assert httpx2.post(f"{OBJECTS}/datasets/{unregistered}", headers=headers, content=CSV).is_error
    # The original cannot be replaced, nor removed while the dataset exists.
    for method in ("POST", "PUT"):
        answer = httpx2.request(
            method,
            f"{OBJECTS}/datasets/{path}",
            headers=headers | {"x-upsert": "true"},
            content=b"changed\n",
        )
        assert answer.is_error
    httpx2.request(
        "DELETE",
        f"{OBJECTS}/datasets",
        headers=tree.user.data_api_headers,
        json={"prefixes": [path]},
    )
    assert stored(tree.user) == [path]
    original = httpx2.get(
        f"{OBJECTS}/authenticated/datasets/{path}", headers=tree.user.data_api_headers
    )
    assert original.content == CSV


def test_the_data_api_cannot_write_file_columns(api, make_tree):
    tree = make_tree()
    response = httpx2.post(
        f"{SUPABASE_URL}/rest/v1/datasets",
        headers=tree.user.data_api_headers,
        json={
            "workspace_id": tree.workspace["id"],
            "project_id": tree.project["id"],
            "name": "forged",
            "storage_path": "someone-else/file.csv",
            "status": "ready",
        },
    )
    assert response.status_code in (401, 403)
    queue = httpx2.get(f"{SUPABASE_URL}/rest/v1/file_deletions", headers=tree.user.data_api_headers)
    assert queue.status_code in (401, 403)


@pytest.mark.parametrize("what", ["dataset", "project", "workspace"])
def test_deleting_removes_the_files(api, admin, make_tree, stored, what):
    tree = make_tree()
    dataset = send(api, tree.user, tree.project["id"]).json()
    send(api, tree.user, tree.project["id"], "b.xlsx", xlsx(), XLSX_TYPE)
    ids = {"dataset": dataset["id"], "project": tree.project["id"]}
    target = ids.get(what, tree.workspace["id"])

    assert api.delete(f"/api/v1/{what}s/{target}", headers=tree.user.headers).status_code == 204
    assert len(stored(tree.user)) == (1 if what == "dataset" else 0)
    assert queued(admin, tree.user) == 0


def test_a_file_stays_queued_while_storage_is_down_and_is_removed_later(
    api, admin, publishable_key, make_tree, stored
):
    tree = make_tree()
    first = send(api, tree.user, tree.project["id"]).json()
    second = send(api, tree.user, tree.project["id"]).json()

    with small_api(publishable_key) as broken:
        broken.app.state.storage._client.base_url = "http://127.0.0.1:1"
        answer = broken.delete(f"/api/v1/datasets/{first['id']}", headers=tree.user.headers)
    assert answer.status_code == 204
    assert queued(admin, tree.user) == 1
    assert len(stored(tree.user)) == 2

    api.delete(f"/api/v1/datasets/{second['id']}", headers=tree.user.headers)
    assert queued(admin, tree.user) == 0
    assert stored(tree.user) == []


def test_a_storage_failure_leaves_no_record(api, make_tree, stored):
    tree = make_tree()
    api.app.state.storage._client.base_url = "http://127.0.0.1:1"
    response = send(api, tree.user, tree.project["id"])

    assert (response.status_code, response.json()["error"]["code"]) == (503, "service_unavailable")
    assert ids(api, tree.user) == {tree.dataset["id"]}
    assert stored(tree.user) == []


def test_without_a_key_uploads_say_so(make_tree):
    tree = make_tree()
    settings = make_settings(database_url=API_DB_URL, supabase_url=SUPABASE_URL)
    with TestClient(create_app(settings)) as api:
        response = send(api, tree.user, tree.project["id"])
    assert response.status_code == 503
    assert "SUPABASE_PUBLISHABLE_KEY" in response.json()["error"]["message"]


def test_a_csv_sent_compressed_is_read_and_given_back_as_itself(api, make_tree):
    tree = make_tree()
    small = gzip.compress(CSV)
    response = send(api, tree.user, tree.project["id"], content=small)
    assert response.status_code == 200, response.text
    dataset = response.json()
    # The size and the checksum are those of what is stored.
    assert (dataset["size_bytes"], dataset["status"]) == (len(small), "ready")
    assert dataset["content_sha256"] == hashlib.sha256(small).hexdigest()

    back = api.get(f"/api/v1/datasets/{dataset['id']}/file", headers=tree.user.headers)
    assert back.status_code == 200 and back.content == CSV

    for _ in range(100):
        page = api.get(f"/api/v1/datasets/{dataset['id']}/preview", headers=tree.user.headers)
        if page.json().get("status") != "preparing":
            break
        time.sleep(0.2)
    assert page.json()["status"] == "ready", page.text


def test_compressed_nonsense_is_refused_and_leaves_nothing(api, make_tree, stored):
    tree = make_tree()
    response = send(api, tree.user, tree.project["id"], content=b"\x1f\x8b" + b"nonsense" * 4)
    assert response.status_code == 415, response.text
    assert stored(tree.user) == [] and ids(api, tree.user) == {tree.dataset["id"]}
