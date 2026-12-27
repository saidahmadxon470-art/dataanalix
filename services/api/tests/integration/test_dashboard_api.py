"""The desk of a file against the real local database and Storage."""

import time

import httpx2
import pytest
from helpers import SUPABASE_URL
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


# --- what the owner chose -----------------------------------------------------------------------

GOODS = (("Non", 4000, 3000), ("Choy", 30000, 21000))  # what one is sold for, and what it cost
SALES = [(d, *good, 1 + (d + at) % 4) for d in range(1, 29) for at, good in enumerate(GOODS)]
OWED = "Sana,Mahsulot,Soni,Summa,Qarz summasi,Zavodga\n" + "".join(
    f"2026-10-{day:02d},{good},{n},{n * price},{n * price // 10},{cost}\n"
    for day, good, price, cost, n in SALES
)
CHOICE = {"sheet": 0, "columns": {"amount": 4, "cost": 5}}


@pytest.fixture
def owed(api, make_tree):  # noqa: F811
    tree = make_tree()
    return tree.user, upload(api, tree, OWED.encode())["id"]


def test_what_the_owner_sets_right_is_kept_until_it_is_given_back(api, owed):  # noqa: F811
    user, dataset = owed

    def amount(**body):
        found = desk(api, user, dataset, **body).json()
        return found["roles"]["amount"], found["chosen"]

    assert amount() == (3, [])
    assert amount(**CHOICE) == (4, ["amount", "cost"])
    assert amount() == (3, [])  # that was only a look
    assert amount(**CHOICE, remember=True) == (4, ["amount", "cost"])
    assert amount() == amount(days=7) == (4, ["amount", "cost"])

    reports = f"/api/v1/datasets/{dataset}/report-columns"
    assert api.get(reports, headers=user.headers).json()["detected"]["amount"] == 4
    assert amount(remember=False) == (3, []) == amount()
    assert api.get(reports, headers=user.headers).json()["detected"]["amount"] == 3


def test_a_calculation_and_its_check_go_by_the_cost_that_was_chosen(api, owed):  # noqa: F811
    user, dataset = owed
    said = {"sheet": 0, "columns": {"cost": 5}, "remember": True}
    profit = sum(n * (price - cost) for _, _, price, cost, n in SALES)
    made = desk(api, user, dataset, **said).json()
    assert next(card for card in made["cards"] if card["id"] == "profit")["value"] == profit

    body = {"operation": "aggregate", "measures": [{"fn": "sum", "column": 6}]}
    done = api.post(f"/api/v1/datasets/{dataset}/analysis", json=body, headers=user.headers).json()
    assert done["data"]["totals"] == [profit]
    run = f"/api/v1/analysis-runs/{done['run_id']}/verify"
    assert api.post(run, headers=user.headers).json()["status"] == "verified"


def test_only_the_api_writes_down_a_choice(api, owed, make_tree):  # noqa: F811
    user, dataset = owed
    direct = httpx2.patch(
        f"{SUPABASE_URL}/rest/v1/datasets?id=eq.{dataset}",
        headers=user.data_api_headers,
        json={"desk_choice": {"sheet": 3}},
    )
    assert direct.status_code == 403
    stranger = make_tree().user
    answer = api.post(
        f"/api/v1/datasets/{dataset}/dashboard",
        json=CHOICE | {"remember": True},
        headers=stranger.headers,
    )
    assert answer.status_code == 404
    assert desk(api, user, dataset).json()["chosen"] == []


def test_a_cleaned_copy_goes_by_the_same_choice(api, owed):  # noqa: F811
    user, dataset = owed
    desk(api, user, dataset, **CHOICE, remember=True)
    body = {"sheet": 0, "steps": [{"op": "case", "columns": [1], "mode": "upper"}]}
    place = f"/api/v1/datasets/{dataset}/cleaning"
    ready = api.post(f"{place}/preview", json=body, headers=user.headers).json()
    body |= {"token": ready["token"], "name": "Cleaned"}
    copy = api.post(place, json=body, headers=user.headers).json()["dataset"]["id"]
    found = desk(api, user, copy).json()
    assert found["chosen"] == ["amount", "cost"] and found["roles"]["amount"] == 4
