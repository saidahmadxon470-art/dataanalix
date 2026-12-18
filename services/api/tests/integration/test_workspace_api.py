"""Project and dataset management, history, saved charts and activity, against the real
local database. Every list is the caller's own; another user's ids are 404."""

import pytest
from test_charts_api import BAR
from test_charts_api import DATA as CHART_DATA
from test_charts_api import save as save_chart
from test_cleaning_api import DATA as CLEAN_DATA
from test_cleaning_api import look
from test_cleaning_api import save as save_clean
from test_preview_api import api, cache_dir, upload  # noqa: F401  (fixtures)

pytestmark = pytest.mark.integration

V1 = "/api/v1"


def get(api, user, path, **params):  # noqa: F811
    return api.get(f"{V1}{path}", params=params, headers=user.headers)


def ids(response):
    assert response.status_code == 200, response.text
    return [item["id"] for item in response.json()["items"]]


def seed_run(admin, tree, operation="summary", status="succeeded", error=None, result=None):
    """Runs are written by the system, so tests seed them as the administrator."""
    return str(
        admin.run(
            "insert into public.analysis_runs (workspace_id, dataset_id, operation,"
            " operation_version, status, error_message, result, started_at, finished_at)"
            " values (:w, :d, :op, '1', :s, :e, cast(:r as jsonb), now(), now()) returning id",
            w=tree.workspace["id"],
            d=tree.dataset["id"],
            op=operation,
            s=status,
            e=error,
            r=result,
        )[0][0]
    )


# --- projects ---------------------------------------------------------------------------


def test_projects_carry_counts_and_can_be_searched_sorted_and_paged(api, make_tree):  # noqa: F811
    tree = make_tree()
    for name in ("Budget", "Alpha", "100% done"):
        response = api.post(
            f"{V1}/workspaces/{tree.workspace['id']}/projects",
            json={"name": name, "description": f"about {name.lower()}"},
            headers=tree.user.headers,
        )
        assert response.status_code == 201 and response.json()["datasets"] == 0

    page = get(api, tree.user, "/projects", sort="name", desc="false", limit=2).json()
    assert [p["name"] for p in page["items"]] == ["100% done", "Alpha"]
    assert page["total"] == 4 and page["limit"] == 2

    rest = get(api, tree.user, "/projects", sort="name", desc="false", limit=2, offset=2).json()
    assert [p["name"] for p in rest["items"]] == ["Budget", "Q4"]

    # A search is a plain phrase: % and _ match themselves, not "anything".
    assert [p["name"] for p in get(api, tree.user, "/projects", q="%").json()["items"]] == [
        "100% done"
    ]
    assert get(api, tree.user, "/projects", q="a_p").json()["total"] == 0
    assert get(api, tree.user, "/projects", q="about bud").json()["total"] == 1
    assert get(api, tree.user, "/projects", q="x" * 101).status_code == 422
    assert get(api, tree.user, "/projects", sort="password").status_code == 422

    mine = get(api, tree.user, "/projects", q="Q4").json()["items"][0]
    assert (mine["datasets"], mine["charts"], mine["analyses"]) == (1, 0, 1)  # the seeded run
    assert mine["last_activity_at"] >= mine["updated_at"]


def test_project_counts_and_last_activity_follow_the_work(api, admin, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, CHART_DATA)
    assert save_chart(api, tree.user, dataset["id"]).status_code == 201
    seed_run(admin, tree)  # a summary
    seed_run(admin, tree, "clean")  # cleaning is not an analysis

    project = get(api, tree.user, f"/projects/{tree.project['id']}").json()
    assert (project["datasets"], project["charts"], project["analyses"]) == (2, 1, 2)
    assert project["runs"] == 3  # the cleaning run is a record too
    assert project["last_activity_at"] > project["created_at"]


def test_a_project_is_renamed_and_deleted_with_everything_in_it(api, admin, make_tree):  # noqa: F811
    tree = make_tree()
    upload(api, tree, CHART_DATA)
    url = f"{V1}/projects/{tree.project['id']}"

    renamed = api.patch(url, json={"name": "  Renamed  "}, headers=tree.user.headers)
    assert renamed.status_code == 200 and renamed.json()["name"] == "Renamed"
    assert renamed.json()["datasets"] == 2
    assert api.patch(url, json={"name": " "}, headers=tree.user.headers).status_code == 422
    assert api.patch(url, json={}, headers=tree.user.headers).status_code == 422

    assert api.delete(url, headers=tree.user.headers).status_code == 204
    assert api.get(url, headers=tree.user.headers).status_code == 404
    for table in ("datasets", "analysis_runs", "charts"):
        left = admin.run(
            f"select count(*) from public.{table} where workspace_id = :w", w=tree.workspace["id"]
        )[0][0]
        assert left == 0, table
    # The trail of who deleted what stays, and holds no contents.
    deleted = admin.run(
        "select count(*) from public.audit_logs where table_name = 'projects'"
        " and action = 'delete' and record_id = :p",
        p=tree.project["id"],
    )[0][0]
    assert deleted == 1


# --- datasets ---------------------------------------------------------------------------


def make_cleaned(api, tree, original):  # noqa: F811
    token = look(api, tree.user, original["id"])["token"]
    response = save_clean(api, tree.user, original["id"], token)
    assert response.status_code == 201, response.text
    return response.json()["dataset"]


def test_originals_and_cleaned_versions_are_told_apart_and_linked(api, make_tree):  # noqa: F811
    tree = make_tree()
    original = upload(api, tree, CLEAN_DATA, name="orders.csv")
    cleaned = make_cleaned(api, tree, original)

    kinds = {
        kind: ids(get(api, tree.user, "/datasets", kind=kind)) for kind in ("original", "cleaned")
    }
    assert original["id"] in kinds["original"] and cleaned["id"] not in kinds["original"]
    assert kinds["cleaned"] == [cleaned["id"]]

    shown = get(api, tree.user, f"/datasets/{cleaned['id']}").json()
    assert shown["parent_id"] == original["id"] and shown["parent_name"] == original["name"]
    assert shown["project_name"] == "Q4"
    top = get(api, tree.user, f"/datasets/{original['id']}").json()
    assert top["parent_name"] is None and top["versions"] == 1

    by_parent = get(api, tree.user, f"/datasets/{original['id']}/impact").json()
    assert by_parent == {
        "versions": 1,
        "charts": 0,
        "analyses": 1,
        "conversations": 0,
        "reports": 0,
    }  # the cleaning run

    ready = get(api, tree.user, "/datasets", status="ready", q="orders.csv").json()
    assert original["id"] in [d["id"] for d in ready["items"]]
    assert get(api, tree.user, "/datasets", status="done").status_code == 422
    assert get(api, tree.user, "/datasets", sort="size", desc="false").status_code == 200


def test_a_dataset_is_renamed_and_its_owner_and_file_stay_the_same(api, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, CHART_DATA)
    renamed = api.patch(
        f"{V1}/datasets/{dataset['id']}", json={"name": "Better name"}, headers=tree.user.headers
    )
    assert renamed.status_code == 200
    body = renamed.json()
    assert body["name"] == "Better name"
    assert body["original_filename"] == dataset["original_filename"]
    assert body["content_sha256"] == dataset["content_sha256"]
    assert body["owner_id"] == tree.user.id
    forged = api.patch(
        f"{V1}/datasets/{dataset['id']}",
        json={"name": "x", "status": "failed"},
        headers=tree.user.headers,
    )
    assert forged.status_code == 422


def test_deleting_a_dataset_takes_what_depends_on_it_and_leaves_no_orphans(  # noqa: F811
    api,  # noqa: F811
    admin,
    make_tree,
):
    tree = make_tree()
    original = upload(api, tree, CLEAN_DATA, name="orders.csv")
    cleaned = make_cleaned(api, tree, original)
    chart = api.post(
        f"{V1}/datasets/{original['id']}/charts",
        json={"name": "On the original", "config": BAR | {"x": 0, "y": {"fn": "count"}}},
        headers=tree.user.headers,
    )
    assert chart.status_code == 201, chart.text
    impact = get(api, tree.user, f"/datasets/{original['id']}/impact").json()
    assert impact == {
        "versions": 1, "charts": 1, "analyses": 1, "conversations": 0, "reports": 0,
    }  # fmt: skip

    assert (
        api.delete(f"{V1}/datasets/{original['id']}", headers=tree.user.headers).status_code == 204
    )
    for path in (f"/datasets/{original['id']}", f"/datasets/{cleaned['id']}"):
        assert get(api, tree.user, path).status_code == 404
    assert get(api, tree.user, f"/charts/{chart.json()['id']}").status_code == 404
    orphans = admin.run(
        "select (select count(*) from public.charts c"
        "   where not exists (select 1 from public.datasets d where d.id = c.dataset_id)),"
        " (select count(*) from public.analysis_runs r"
        "   where not exists (select 1 from public.datasets d where d.id = r.dataset_id)),"
        " (select count(*) from public.datasets d"
        "   where d.parent_id is not null"
        "   and not exists (select 1 from public.datasets p where p.id = d.parent_id))"
    )[0]
    assert list(orphans) == [0, 0, 0]
    audit = admin.run(
        "select count(*) from public.audit_logs where table_name = 'datasets' and action = 'delete'"
        " and record_id in (:a, :b)",
        a=original["id"],
        b=cleaned["id"],
    )[0][0]
    assert audit == 2


# --- analysis history -------------------------------------------------------------------


def test_history_separates_failed_completed_and_unfinished_runs(api, admin, make_tree):  # noqa: F811
    tree = make_tree()  # its seeded run was never started: queued
    done = seed_run(admin, tree, "trend", result='{"data": {"periods": []}, "rows_used": 5}')
    broken = seed_run(admin, tree, "outliers", "failed", error="analysis_wrong_type")
    waiting = seed_run(admin, tree, "ranking", "running")

    assert ids(get(api, tree.user, "/analysis-runs", outcome="succeeded")) == [done]
    assert ids(get(api, tree.user, "/analysis-runs", outcome="failed")) == [broken]
    assert set(ids(get(api, tree.user, "/analysis-runs", outcome="unfinished"))) == {
        waiting,
        tree.run,
    }
    assert get(api, tree.user, "/analysis-runs", outcome="running").status_code == 422

    assert ids(get(api, tree.user, "/analysis-runs", operation="trend")) == [done]
    assert ids(get(api, tree.user, "/analysis-runs", q="outl")) == [broken]
    assert ids(get(api, tree.user, "/analysis-runs", q="orders", operation="ranking")) == [waiting]
    assert ids(get(api, tree.user, "/analysis-runs", project_id=tree.project["id"], q="trend")) == [
        done
    ]
    assert get(api, tree.user, "/analysis-runs", since="2999-01-01").json()["total"] == 0
    today = get(api, tree.user, "/analysis-runs", since="2000-01-01", until="2999-12-31")
    assert today.json()["total"] == 4

    item = next(i for i in get(api, tree.user, "/analysis-runs").json()["items"] if i["id"] == done)
    assert item["rows_used"] == 5 and item["dataset_name"] == "Orders"
    assert "result" not in item  # a list never carries results; each is opened on its own


def test_a_failed_run_never_shows_a_result_as_if_it_had_succeeded(api, admin, make_tree):  # noqa: F811
    tree = make_tree()
    broken = seed_run(admin, tree, "outliers", "failed", error="analysis_wrong_type")
    shown = get(api, tree.user, f"/analysis-runs/{broken}").json()
    assert shown["status"] == "failed" and shown["result"] is None
    assert shown["error_message"] == "analysis_wrong_type"


def test_history_can_be_paged(api, admin, make_tree):  # noqa: F811
    tree = make_tree()
    for _ in range(4):
        seed_run(admin, tree)
    first = get(api, tree.user, "/analysis-runs", limit=3).json()
    second = get(api, tree.user, "/analysis-runs", limit=3, offset=3).json()
    assert first["total"] == second["total"] == 5
    assert len(first["items"]) == 3 and len(second["items"]) == 2
    assert not {i["id"] for i in first["items"]} & {i["id"] for i in second["items"]}


# --- saved charts -----------------------------------------------------------------------


def test_charts_are_listed_with_their_source_and_can_be_filtered(api, make_tree):  # noqa: F811
    tree = make_tree()
    dataset = upload(api, tree, CHART_DATA)
    assert save_chart(api, tree.user, dataset["id"], name="Sales by city").status_code == 201
    line = {"type": "line", "x": 2, "period": "month", "y": {"fn": "sum", "column": 1}}
    assert save_chart(api, tree.user, dataset["id"], line, "Monthly").status_code == 201

    listed = get(api, tree.user, "/charts").json()
    assert listed["total"] == 2
    first = listed["items"][0]
    assert first["dataset_name"] == dataset["name"] and first["project_name"] == "Q4"
    assert first["project_id"] == tree.project["id"] and first["dataset_status"] == "ready"

    assert [c["name"] for c in get(api, tree.user, "/charts", type="line").json()["items"]] == [
        "Monthly"
    ]
    assert get(api, tree.user, "/charts", q="sales by").json()["total"] == 1
    assert get(api, tree.user, "/charts", project_id=tree.project["id"]).json()["total"] == 2
    assert get(api, tree.user, "/charts", dataset_id=dataset["id"]).json()["total"] == 2
    assert get(api, tree.user, "/charts", dataset_id=tree.dataset["id"]).json()["total"] == 0
    assert (
        get(api, tree.user, f"/datasets/{dataset['id']}/charts", q="monthly").json()["total"] == 1
    )


# --- activity ---------------------------------------------------------------------------


def test_activity_lists_what_happened_newest_first_and_only_what_exists(api, admin, make_tree):  # noqa: F811
    tree = make_tree()
    original = upload(api, tree, CLEAN_DATA, name="orders.csv")
    make_cleaned(api, tree, original)
    chart = save_chart(api, tree.user, upload(api, tree, CHART_DATA)["id"])
    assert chart.status_code == 201
    seed_run(admin, tree, "trend")
    seed_run(admin, tree, "clean", "failed", error="clean_bad_column")

    body = get(api, tree.user, "/activity", limit=50).json()
    kinds = [(i["kind"], i["status"]) for i in body["items"]]
    for expected in (
        ("project", "succeeded"),
        ("upload", "succeeded"),
        ("cleaning", "succeeded"),
        ("cleaning", "failed"),
        ("analysis", "succeeded"),
        ("chart", "succeeded"),
    ):
        assert expected in kinds, expected
    times = [i["at"] for i in body["items"]]
    assert times == sorted(times, reverse=True)
    assert {i["project_id"] for i in body["items"]} == {tree.project["id"]}
    # Cleaning is not listed twice, and a cleaned copy is not an upload.
    assert [k for k, _ in kinds].count("upload") == 2

    one_chart = next(i for i in body["items"] if i["kind"] == "chart")
    assert one_chart["id"] == chart.json()["id"] and one_chart["title"] == "Sales by city"

    page = get(api, tree.user, "/activity", limit=2, offset=1).json()["items"]
    assert [i["id"] for i in page] == [i["id"] for i in body["items"][1:3]]

    # What was deleted is gone from the feed with the record.
    api.delete(f"{V1}/charts/{chart.json()['id']}", headers=tree.user.headers)
    after = get(api, tree.user, "/activity", limit=50).json()["items"]
    assert chart.json()["id"] not in [i["id"] for i in after]


def test_activity_is_per_project_and_a_new_user_has_none(api, make_user, make_tree):  # noqa: F811
    tree = make_tree()
    other = api.post(
        f"{V1}/workspaces/{tree.workspace['id']}/projects",
        json={"name": "Other"},
        headers=tree.user.headers,
    ).json()
    mine = get(api, tree.user, "/activity", project_id=tree.project["id"]).json()["items"]
    assert {i["project_id"] for i in mine} == {tree.project["id"]}
    assert [
        i["kind"] for i in get(api, tree.user, "/activity", project_id=other["id"]).json()["items"]
    ] == ["project"]
    assert get(api, make_user(), "/activity").json()["items"] == []


# --- ownership --------------------------------------------------------------------------


def test_nobody_reaches_or_changes_another_users_workspace(api, admin, make_tree):  # noqa: F811
    mine, theirs = make_tree(), make_tree()
    their_data = upload(api, theirs, CHART_DATA)
    their_chart = save_chart(api, theirs.user, their_data["id"]).json()
    their_run = seed_run(admin, theirs)

    for path in (
        f"/projects/{theirs.project['id']}",
        f"/datasets/{their_data['id']}",
        f"/datasets/{their_data['id']}/impact",
        f"/analysis-runs/{their_run}",
        f"/charts/{their_chart['id']}",
        f"/datasets/{their_data['id']}/charts",
    ):
        assert get(api, mine.user, path).status_code == 404, path

    for path, params in (
        ("/projects", {"q": "Q4"}),
        ("/datasets", {"q": "sales"}),
        ("/analysis-runs", {"q": "summary"}),
        ("/charts", {"q": "sales"}),
        ("/activity", {}),
    ):
        listed = get(api, mine.user, path, **params).json()["items"]
        text = str(listed)
        assert theirs.project["id"] not in text.replace(mine.project["id"], ""), path
        assert their_data["id"] not in text and their_run not in text, path
    # Their project, dataset and run cannot be used as a filter either.
    for path, params in (
        ("/datasets", {}),
        ("/analysis-runs", {"project_id": theirs.project["id"]}),
        ("/analysis-runs", {"dataset_id": their_data["id"]}),
        ("/charts", {"project_id": theirs.project["id"]}),
        ("/charts", {"dataset_id": their_data["id"]}),
        ("/activity", {"project_id": theirs.project["id"]}),
    ):
        response = get(api, mine.user, path, **params)
        assert response.status_code in (200, 404), (path, params)
        if response.status_code == 200:
            assert their_data["id"] not in str(response.json()), (path, params)

    url = f"{V1}/projects/{theirs.project['id']}"
    assert api.patch(url, json={"name": "mine now"}, headers=mine.user.headers).status_code == 404
    assert api.delete(url, headers=mine.user.headers).status_code == 404
    data_url = f"{V1}/datasets/{their_data['id']}"
    assert api.patch(data_url, json={"name": "x"}, headers=mine.user.headers).status_code == 404
    assert api.delete(data_url, headers=mine.user.headers).status_code == 404
    assert get(api, theirs.user, f"/projects/{theirs.project['id']}").json()["name"] == "Q4"


@pytest.mark.parametrize(
    "path", ["/activity", "/projects", "/datasets", "/analysis-runs", "/charts"]
)
def test_the_new_endpoints_need_a_token(api, path):  # noqa: F811
    assert api.get(f"{V1}{path}").status_code == 401
