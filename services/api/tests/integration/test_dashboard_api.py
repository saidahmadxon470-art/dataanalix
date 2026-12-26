"""The desk of a file against the real local database and Storage."""

import time

import pytest
from test_preview_api import api, cache_dir, upload  # noqa: F401  (fixtures)

pytestmark = pytest.mark.integration

DATA = "Sana,Mahsulot,Soni,Summa,To'lov\n" + "".join(
    f"2026-10-{day:02d},{good},{n},{n * price},{pay}\n"
    for day in range(1, 29)
    for good, price, n, pay in (("Non", 4000, 1 + day % 3, "Naqd"), ("Choy", 30000, 1, "Karta"))
)


def desk(api, user, dataset_id, **body):  # noqa: F811
    """Asks until everything has been calculated."""
    for _ in range(100):
        response = api.post(
            f"/api/v1/datasets/{dataset_id}/dashboard", json=body, headers=user.headers
        )
        found = response.json()
        if response.status_code == 200 and (
            found["status"] == "preparing" or (found["status"] == "ready" and not found["complete"])
        ):
            time.sleep(0.05)
            continue
        return response
    raise AssertionError("still preparing")


@pytest.fixture
def file(api, make_tree):  # noqa: F811
    tree = make_tree()
    return tree, upload(api, tree, DATA.encode())["id"]


def test_the_desk_of_an_uploaded_file(api, file):  # noqa: F811
    tree, dataset = file
    found = desk(api, tree.user, dataset).json()
    lines = [line.split(",") for line in DATA.splitlines()[1:]]
    assert found["dataset_id"] == dataset and found["measure"] == "money"
    sales = next(card for card in found["cards"] if card["id"] == "sales")
    assert sales["value"] == sum(int(line[3]) for line in lines)
    assert found["checks"]["verified"] >= 4 and found["checks"]["failed"] == 0

    naqd = desk(api, tree.user, dataset, filters=[{"column": 4, "value": "Naqd"}]).json()
    sales = next(card for card in naqd["cards"] if card["id"] == "sales")
    assert sales["value"] == sum(int(line[3]) for line in lines if line[4] == "Naqd")


def test_the_desk_leaves_nothing_in_the_history(api, file):  # noqa: F811
    tree, dataset = file
    desk(api, tree.user, dataset)
    runs = api.get(f"/api/v1/datasets/{dataset}/analysis-runs", headers=tree.user.headers)
    assert runs.status_code == 200 and runs.json()["items"] == []


def test_nobody_else_gets_it(api, file, make_tree):  # noqa: F811
    _, dataset = file
    stranger = make_tree().user
    answer = api.post(f"/api/v1/datasets/{dataset}/dashboard", json={}, headers=stranger.headers)
    assert answer.status_code == 404
    assert api.post(f"/api/v1/datasets/{dataset}/dashboard", json={}).status_code == 401


def test_what_cannot_be_asked(api, file):  # noqa: F811
    tree, dataset = file
    for body in (
        {"days": 7, "first": "2026-10-01"},
        {"first": "2026-10-09", "last": "2026-10-01"},
        {"days": 0},
        {"filters": [{"column": 0, "value": "x"}] * 7},
        {"columns": {"amount": -1}},
        {"unknown": 1},
    ):
        assert desk(api, tree.user, dataset, **body).status_code == 422, body
    wrong = desk(api, tree.user, dataset, columns={"amount": 1}).json()
    assert (wrong["status"], wrong["error_code"]) == ("failed", "dashboard_bad_columns")
