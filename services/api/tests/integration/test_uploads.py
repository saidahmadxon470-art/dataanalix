"""Uploads against the real local Supabase database and Storage."""

import hashlib
from urllib.parse import quote
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from files import CSV, XLSX_TYPE, xlsx
from helpers import API_DB_URL, SUPABASE_URL, make_settings

from app.main import create_app

pytestmark = pytest.mark.integration

OBJECTS = f"{SUPABASE_URL}/storage/v1/object"


def send(api, user, project_id, name="sales.csv", content=CSV, content_type="text/csv"):
    return api.post(
        f"/api/v1/projects/{project_id}/uploads",
        content=content,
        headers=(user.headers if user else {})
        | {"X-File-Name": quote(name), "Content-Type": content_type},
    )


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
    assert response.status_code == 201, response.text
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

    assert (first.status_code, second.status_code) == (201, 201)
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
    datasets = api.get("/api/v1/datasets", headers=tree.user.headers).json()["items"]
    assert [d["id"] for d in datasets] == [tree.dataset["id"]]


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


def test_oversized_files_are_refused_with_or_without_a_declared_size(
    publishable_key, make_tree, stored
):
    tree = make_tree()
    big = b"a\n" + b"1\n" * 600_000  # 1.2 MB
    url = f"/api/v1/projects/{tree.project['id']}/uploads"
    headers = tree.user.headers | {"X-File-Name": "big.csv", "Content-Type": "text/csv"}
    with small_api(publishable_key, max_upload_mb=1) as api:
        assert api.get("/api/v1/uploads/limits", headers=tree.user.headers).json() == {
            "max_bytes": 1048576,
            "formats": ["csv", "xlsx"],
        }
        declared = api.post(url, content=big, headers=headers)
        chunked = api.post(url, content=iter([big[:700_000], big[700_000:]]), headers=headers)

    for response in (declared, chunked):
        assert (response.status_code, response.json()["error"]["code"]) == (413, "file_too_large")
    assert stored(tree.user) == []


def test_the_storage_quota(publishable_key, make_tree, stored):
    tree = make_tree()
    content = b"a\n" + b"1\n" * 400_000  # 0.8 MB
    with small_api(publishable_key, user_storage_quota_mb=1) as api:
        first = send(api, tree.user, tree.project["id"], content=content)
        second = send(api, tree.user, tree.project["id"], content=content)

    assert first.status_code == 201, first.text
    assert (second.status_code, second.json()["error"]["code"]) == (409, "quota_exceeded")
    assert len(stored(tree.user)) == 1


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
    datasets = api.get("/api/v1/datasets", headers=tree.user.headers).json()["items"]
    assert [d["id"] for d in datasets] == [tree.dataset["id"]]
    assert stored(tree.user) == []


def test_without_a_key_uploads_say_so(make_tree):
    tree = make_tree()
    settings = make_settings(database_url=API_DB_URL, supabase_url=SUPABASE_URL)
    with TestClient(create_app(settings)) as api:
        response = send(api, tree.user, tree.project["id"])
    assert response.status_code == 503
    assert "SUPABASE_PUBLISHABLE_KEY" in response.json()["error"]["message"]
