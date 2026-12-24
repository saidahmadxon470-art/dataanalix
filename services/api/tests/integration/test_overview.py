"""The dashboard endpoints: counts and lists across workspaces, only ever the caller's."""

import pytest

pytestmark = pytest.mark.integration

LISTS = ["/api/v1/projects", "/api/v1/datasets", "/api/v1/analysis-runs"]


def test_overview_and_lists_show_only_the_callers_rows(api, make_tree):
    mine, theirs = make_tree(), make_tree()

    overview = api.get("/api/v1/overview", headers=mine.user.headers)
    assert overview.status_code == 200
    assert overview.json() == {
        "workspaces": 1,
        "projects": 1,
        "datasets": 1,
        "analysis_runs": 1,
        "charts": 0,
    }

    expected = [mine.project["id"], mine.dataset["id"], mine.run]
    hidden = [theirs.project["id"], theirs.dataset["id"], theirs.run]
    for path, own, other in zip(LISTS, expected, hidden, strict=True):
        ids = [item["id"] for item in api.get(path, headers=mine.user.headers).json()["items"]]
        assert ids == [own]
        assert other not in ids


def test_a_new_user_sees_zeroes_and_empty_lists(api, make_user):
    user = make_user()
    overview = api.get("/api/v1/overview", headers=user.headers).json()
    assert set(overview.values()) == {0}
    for path in LISTS:
        assert api.get(path, headers=user.headers).json()["items"] == []


@pytest.mark.parametrize("path", ["/api/v1/overview", *LISTS])
def test_needs_a_token(api, path):
    assert api.get(path).status_code == 401
