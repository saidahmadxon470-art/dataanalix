# ruff: noqa: F811, E501
"""Phase 24: unusual files and repeated or simultaneous requests, through the whole chain.

A file goes upload > preview > profile > analysis > report columns > delete. Whatever the file,
each step either works or refuses in the documented way; none may fail with a server error.
"""

import time
from urllib.parse import quote

import pytest
from test_preview_api import api, cache_dir  # noqa: F401  (fixtures)

pytestmark = pytest.mark.integration
V1 = "/api/v1"

# name -> (content, accepted at upload?)
FILES = {
    "header_only": b"a,b\n",
    "one_column": b"a\n1\n2\n",
    "all_missing_column": b"a,b\n1,\n2,\n3,\n",
    "duplicate_headers": b"a,a,b\n1,2,3\n",
    "blank_header": b"a,,c\n1,2,3\n",
    "short_rows": b"a,b,c\n1,2\n3,4,5\n",
    "bom_and_semicolons": b"\xef\xbb\xbfa;b\n1;2\n3;4\n",
    "unicode": "shahar,summa\nToshkent,100\nSamarqand – Łódź,200\n".encode(),
    "mixed_types": b"v\n1\nabc\n2.5\n\n2026-01-01\n",
    "leading_zeros": b"id\n007\n010\n",
    "very_wide": (
        ",".join(f"c{i}" for i in range(300)) + "\n" + ",".join("1" for _ in range(300)) + "\n"
    ).encode(),
    "many_duplicate_rows": b"a,b\n" + b"1,2\n" * 5000,
    "long_cell": b"a\n" + b"x" * 100_000 + b"\n",
    "quoted_newlines": b'a,b\n"line1\nline2","x,y"\n',
    "extreme_numbers": b"n\n1e308\n-1e308\n99999999999999999999999999\n0.000000000000001\n",
    "only_blank_lines": b"a,b\n\n\n\n",
    "tabs": b"a\tb\n1\t2\n",
    "dates_in_many_forms": b"d,v\n2026-01-05,1\n05/01/2026,2\n5 Jan 2026,3\n,4\n",
}


def poll(api, user, method, url, **kwargs):
    """Repeats while the file is being read; returns the last response."""
    for _ in range(200):
        response = api.request(method, url, headers=user.headers, **kwargs)
        if response.status_code != 200 or response.json().get("status") != "preparing":
            return response
        time.sleep(0.05)
    raise AssertionError(f"still preparing: {url}")


@pytest.mark.parametrize("name", FILES)
def test_an_unusual_file_never_causes_a_server_error_anywhere_in_the_chain(api, make_tree, name):
    tree = make_tree()
    outcome = {}
    upload = api.post(
        f"{V1}/projects/{tree.project['id']}/uploads",
        content=FILES[name],
        headers=tree.user.headers
        | {"X-File-Name": quote(f"{name}.csv"), "Content-Type": "text/csv"},
    )
    outcome["upload"] = upload.status_code
    assert upload.status_code < 500, upload.text
    if upload.status_code != 201:
        assert upload.json()["error"]["code"] in {
            "empty_file", "malformed_csv", "too_many_columns", "unsupported_type", "not_utf8",
        }, upload.text  # fmt: skip
        return
    dataset = upload.json()["id"]
    steps = {
        "preview": ("GET", f"{V1}/datasets/{dataset}/preview", {}),
        "profile": ("GET", f"{V1}/datasets/{dataset}/profile", {}),
        "rows": ("POST", f"{V1}/datasets/{dataset}/analysis", {"json": {"operation": "rows", "columns": [0]}}),
        "summary": ("POST", f"{V1}/datasets/{dataset}/analysis", {"json": {"operation": "summary", "columns": [0]}}),
        "report_columns": ("GET", f"{V1}/datasets/{dataset}/report-columns", {}),
    }  # fmt: skip
    for step, (method, url, kwargs) in steps.items():
        response = poll(api, tree.user, method, url, **kwargs)
        outcome[step] = (response.status_code, response.json().get("status"))
        if response.json().get("status") == "failed":  # a refusal, not a crash
            assert response.json()["error_code"].startswith("analysis_"), response.text
        assert response.status_code < 500, (name, step, response.text)
    assert all(
        o[1] in {"ready", "succeeded", "failed"} for k, o in outcome.items() if k != "upload"
    ), outcome
    deleted = api.delete(f"{V1}/datasets/{dataset}", headers=tree.user.headers)
    assert deleted.status_code in (200, 204), deleted.text
    assert api.get(f"{V1}/datasets/{dataset}", headers=tree.user.headers).status_code == 404


# --- the size limit of a stored report ----------------------------------------------------------

from test_reports_api import leftovers, make, shop  # noqa: E402,F401  (fixture)

from app.reports import service as reports  # noqa: E402


def padded(monkeypatch, padding):
    """The real report, with `padding` added to what is stored."""
    real = reports._content

    def build(*args, **kwargs):
        content = real(*args, **kwargs)
        content["padding"] = padding
        return content

    monkeypatch.setattr(reports, "_content", build)


def test_a_report_whose_text_is_too_large_is_refused_cleanly(api, admin, shop, monkeypatch):
    tree, dataset = shop
    padded(monkeypatch, "x" * (reports.MAX_CONTENT_BYTES + 1))
    response = make(api, tree, dataset)
    assert response.status_code == 413, response.text
    assert response.json()["error"]["code"] == "report_too_large"
    assert leftovers(admin, tree.user.id) == (0, 0)


def test_a_report_small_as_text_but_large_as_stored_is_refused_cleanly(
    api, admin, shop, monkeypatch
):
    """Numbers take about six times their text size in the database's JSON type, so a body under
    the text limit can still be over the database's own 1 MiB limit."""
    tree, dataset = shop
    padded(monkeypatch, [1] * 290_000)  # about 870 kB as text
    response = make(api, tree, dataset)
    assert response.status_code == 413, response.text
    assert response.json()["error"]["code"] == "report_too_large"
    assert leftovers(admin, tree.user.id) == (0, 0)


def test_a_report_with_a_fair_amount_of_extra_content_still_works(api, admin, shop, monkeypatch):
    tree, dataset = shop
    padded(monkeypatch, "x" * 200_000)
    response = make(api, tree, dataset)
    assert response.status_code == 201, response.text
    assert leftovers(admin, tree.user.id)[0] == 1


# --- simultaneous and repeated requests -----------------------------------------------------------

from concurrent.futures import ThreadPoolExecutor  # noqa: E402


def together(count, call):
    """Runs `call(i)` `count` times at once and returns the responses."""
    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(call, range(count)))


def dataset_rows(admin, user_id):
    return admin.run("select count(*) from public.datasets where owner_id = :u", u=user_id)[0][0]


def stored_files(admin, user_id):
    return admin.run(
        "select count(*) from storage.objects where bucket_id = 'datasets' and name like :p",
        p=f"{user_id}/%",
    )[0][0]


def test_the_same_file_sent_many_times_at_once_leaves_one_file_per_record(api, admin, make_tree):
    tree = make_tree()
    url = f"{V1}/projects/{tree.project['id']}/uploads"

    def send(i):
        return api.post(
            url,
            content=b"a,b\n1,2\n",
            headers=tree.user.headers | {"X-File-Name": "same.csv", "Content-Type": "text/csv"},
        )

    responses = together(8, send)
    codes = sorted(r.status_code for r in responses)
    assert all(code in (201, 503) for code in codes), codes  # created, or "too many uploads"
    assert codes.count(201) >= 1
    for refused in (r for r in responses if r.status_code == 503):
        assert refused.json()["error"]["code"] == "upload_busy"
    created = codes.count(201)
    assert dataset_rows(admin, tree.user.id) == created + 1  # the tree's own empty record
    assert stored_files(admin, tree.user.id) == created  # no file without a record, or the reverse


def test_a_dataset_deleted_twice_at_once_is_deleted_once(api, admin, make_tree):
    tree = make_tree()
    dataset = tree.dataset["id"]
    responses = together(
        5, lambda i: api.delete(f"{V1}/datasets/{dataset}", headers=tree.user.headers)
    )
    codes = sorted(r.status_code for r in responses)
    assert all(code < 500 for code in codes), codes
    assert sum(code in (200, 204) for code in codes) == 1, codes
    assert all(code == 404 for code in codes if code not in (200, 204))
    assert api.get(f"{V1}/datasets/{dataset}", headers=tree.user.headers).status_code == 404


def test_repeated_identical_changes_all_succeed_and_agree(api, make_tree):
    tree = make_tree()
    responses = together(
        8,
        lambda i: api.patch(
            f"{V1}/projects/{tree.project['id']}", json={"name": "Same"}, headers=tree.user.headers
        ),
    )
    assert [r.status_code for r in responses] == [200] * 8
    shown = api.get(f"{V1}/projects/{tree.project['id']}", headers=tree.user.headers).json()
    assert shown["name"] == "Same"


def test_two_workspaces_with_the_same_name_can_be_made_at_once(api, make_user):
    user = make_user()
    responses = together(
        6, lambda i: api.post(f"{V1}/workspaces", json={"name": "Twin"}, headers=user.headers)
    )
    assert all(r.status_code < 500 for r in responses), [r.text for r in responses]


def test_deleting_an_account_twice_at_once_ends_with_no_account_and_no_server_error(
    api, admin, make_tree
):
    tree = make_tree()
    user = tree.user
    responses = together(
        3,
        lambda i: api.post(
            f"{V1}/me/deletion", json={"confirm_email": user.email}, headers=user.headers
        ),
    )
    codes = [r.status_code for r in responses]
    assert codes.count(204) >= 1, codes
    assert all(code in (204, 401, 404, 409, 503) for code in codes), codes
    # whichever one finished it, nothing of the user is left
    deadline = time.time() + 10
    while time.time() < deadline:
        left = admin.run("select count(*) from auth.users where id = :u", u=user.id)[0][0]
        if left == 0:
            break
        api.post(f"{V1}/me/deletion", json={"confirm_email": user.email}, headers=user.headers)
    assert admin.run("select count(*) from auth.users where id = :u", u=user.id)[0][0] == 0
    assert dataset_rows(admin, user.id) == 0 and stored_files(admin, user.id) == 0


def test_many_reports_at_once_finish_or_say_busy_and_leave_no_half_report(api, admin, shop):
    tree, dataset = shop
    responses = together(5, lambda i: make(api, tree, dataset))
    codes = sorted(r.status_code for r in responses)
    assert all(code in (201, 503, 429) for code in codes), codes
    assert codes.count(201) >= 1
    made_ok = codes.count(201)
    reports_left, files_left = leftovers(admin, tree.user.id)
    assert reports_left == made_ok and files_left == 2 * made_ok


# --- a large file through the whole chain ----------------------------------------------------------


def large_csv(rows):
    products = ("Apple", "Banana", "Cherry", "Date", "Elder")
    cities = ("Tashkent", "Samarkand", "Bukhara", "Andijan")
    lines = ["sold_on,product,city,qty,revenue,note"]
    for i in range(rows):
        day = 1 + i % 28
        lines.append(
            f"2026-{1 + i % 12:02d}-{day:02d},{products[i % 5]},{cities[i % 4]},"
            f"{1 + i % 9},{100 + i % 900},synthetic row {i}"
        )
    return ("\n".join(lines) + "\n").encode()


def test_a_large_file_can_be_read_analysed_reported_and_removed(api, admin, make_tree):
    from test_analysis_api import answer
    from test_preview_api import preview, upload
    from test_reports_api import made

    tree = make_tree()
    content = large_csv(300_000)
    assert len(content) > 12 * 1024 * 1024  # a synthetic file of about 13 MB
    started = time.time()
    dataset = upload(api, tree, content, name="large.csv")
    shown = preview(api, tree.user, dataset["id"])
    assert shown["status"] == "ready" and shown["total_rows"] == 300_000
    total = answer(
        api,
        tree.user,
        dataset["id"],
        {"operation": "aggregate", "group_by": [2], "measures": [{"fn": "sum", "column": 4}]},
    )
    assert total["status"] == "succeeded" and len(total["data"]["groups"]) == 4
    report = made(api, tree, dataset["id"])
    assert report["status"] == "ready"
    assert report["content"]["verification"]["overall"] in {"verified", "partially_verified"}
    assert time.time() - started < 300  # slow is allowed, hanging is not
    assert api.delete(f"{V1}/datasets/{dataset['id']}", headers=tree.user.headers).status_code in (
        200,
        204,
    )
    assert stored_files(admin, tree.user.id) == 0


def test_the_upload_limit_is_exact_to_the_byte(publishable_key, make_tree):
    from test_uploads import small_api

    tree = make_tree()
    limit = 1024 * 1024
    url = f"{V1}/projects/{tree.project['id']}/uploads"
    headers = tree.user.headers | {"X-File-Name": "edge.csv", "Content-Type": "text/csv"}
    body = b"a\n" + b"1\n" * ((limit - 2) // 2)
    assert len(body) == limit
    with small_api(publishable_key, max_upload_mb=1) as small:
        exact = small.post(url, content=body, headers=headers)
        over = small.post(url, content=body + b"1", headers=headers)
        over_chunked = small.post(url, content=iter([body, b"1"]), headers=headers)
    assert exact.status_code == 201, exact.text
    for refused in (over, over_chunked):
        assert (refused.status_code, refused.json()["error"]["code"]) == (413, "file_too_large")
