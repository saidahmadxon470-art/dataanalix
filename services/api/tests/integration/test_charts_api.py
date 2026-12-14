"""Charts drawn and saved against the real local database and Storage."""

import json
import time

import pytest
from test_preview_api import api, cache_dir, upload  # noqa: F401  (fixtures)

pytestmark = pytest.mark.integration

DATA = (
    b"city,sales,sold_on,refund\n"
    b"Tashkent,100,2026-01-05,5\n"
    b"Tashkent,200,2026-01-20,-50\n"
    b"Samarkand,300,2026-02-03,0\n"
    b"Samarkand,400,2026-04-10,1\n"
    b"Bukhara,,2026-04-11,2\n"
    b",600,,3\n"
)
SUM = {"fn": "sum", "column": 1}
BAR = {"type": "bar", "x": 0, "y": SUM}


def draw(api, user, dataset_id, config):  # noqa: F811
    """Asks until the file has been read."""
    for _ in range(100):
        response = api.post(
            f"/api/v1/datasets/{dataset_id}/charts/data",
            json={"config": config},
            headers=user.headers,
        )
        if response.status_code == 200 and response.json()["status"] == "preparing":
            time.sleep(0.05)
            continue
        assert response.status_code == 200, response.text
        return response.json()
    raise AssertionError("still preparing")


def save(api, user, dataset_id, config=BAR, name="Sales by city"):  # noqa: F811
    draw(api, user, dataset_id, config)
    return api.post(
        f"/api/v1/datasets/{dataset_id}/charts",
        json={"name": name, "config": config},
        headers=user.headers,
    )


@pytest.fixture
def file(api, make_tree):  # noqa: F811
    tree = make_tree()
    return tree, upload(api, tree, DATA)["id"]


def test_every_chart_type_is_calculated_from_the_file(api, file):  # noqa: F811
    tree, dataset = file

    def values(config):
        body = draw(api, tree.user, dataset, config)
        assert body["status"] == "succeeded", body
        return body["data"]

    bar = values(BAR)
    assert bar["categories"] == ["Samarkand", None, "Tashkent", "Bukhara"]
    assert bar["series"] == [{"name": None, "values": [700, 600, 300, None]}]

    line = values({"type": "line", "x": 2, "y": SUM})
    assert line["categories"] == ["2026-01", "2026-02", "2026-03", "2026-04"]
    assert line["series"][0]["values"] == [300, 300, 0, 400]

    stacked = values({"type": "stacked", "x": 2, "period": "quarter", "y": SUM, "split": 0})
    assert stacked["categories"] == ["2026-Q1", "2026-Q2"]
    assert [(s["name"], s["values"]) for s in stacked["series"]] == [
        ("Bukhara", [0, None]),
        ("Samarkand", [300, 400]),
        ("Tashkent", [300, 0]),
    ]

    pie = values({"type": "pie", "x": 0, "y": SUM, "limit": 2})
    assert pie["categories"] == ["Samarkand", None] and pie["other"] == 300

    scatter = values({"type": "scatter", "x": 1, "y": 3})
    assert [(p["x"], p["y"]) for p in scatter["points"]][:2] == [(100, 5), (200, -50)]

    histogram = values({"type": "histogram", "x": 1, "bins": 5})
    assert [b["count"] for b in histogram["histogram"]] == [1, 1, 1, 1, 1]

    [box] = values({"type": "box", "y": 1})["boxes"]
    assert (box["median"], box["whisker_low"], box["whisker_high"]) == (300, 100, 600)

    heat = values({"type": "heatmap", "columns": [1, 3]})
    assert heat["pairs"][0]["n"] == 5


def test_filters_apply_and_nothing_is_saved_by_looking(api, file, admin):  # noqa: F811
    tree, dataset = file
    config = BAR | {"filters": [{"column": 0, "op": "eq", "value": "Tashkent"}]}
    body = draw(api, tree.user, dataset, config)
    assert body["data"]["categories"] == ["Tashkent"] and body["rows_used"] == 2
    for table in ("charts", "analysis_runs"):
        [[count]] = admin.run(
            f"select count(*) from public.{table} where dataset_id = :id", id=dataset
        )
        assert count == 0, table


@pytest.mark.parametrize(
    ("config", "code"),
    [
        ({"type": "line", "x": 0, "y": SUM}, "chart_needs_order"),
        ({"type": "pie", "x": 0, "y": {"fn": "mean", "column": 1}}, "chart_not_additive"),
        ({"type": "pie", "x": 0, "y": {"fn": "sum", "column": 3}}, "chart_negative_values"),
        ({"type": "stacked", "x": 0, "y": SUM}, "chart_needs_split"),
        (
            {"type": "stacked", "x": 0, "split": 2, "y": {"fn": "median", "column": 1}},
            "chart_not_additive",
        ),
        ({"type": "bar", "x": 0, "y": {"fn": "sum", "column": 0}}, "analysis_wrong_type"),
        ({"type": "scatter", "x": 0, "y": 1}, "analysis_wrong_type"),
        ({"type": "histogram", "x": 2}, "analysis_wrong_type"),
        ({"type": "bar", "x": 9}, "analysis_bad_column"),
    ],
)
def test_misleading_or_impossible_charts_are_refused(api, file, config, code):  # noqa: F811
    tree, dataset = file
    body = draw(api, tree.user, dataset, config)
    assert (body["status"], body["error_code"]) == ("failed", code)
    refused = save(api, tree.user, dataset, config)
    assert refused.status_code == 422 and refused.json()["error"]["code"] == code


def test_save_reopen_edit_and_delete(api, file):  # noqa: F811
    tree, dataset = file
    config = BAR | {"title": "Savdo", "y_label": "so'm", "data_labels": True}
    created = save(api, tree.user, dataset, config)
    assert created.status_code == 201, created.text
    chart = created.json()
    assert chart["dataset_id"] == dataset and chart["name"] == "Sales by city"
    assert chart["config"]["title"] == "Savdo" and chart["config"]["limit"] == 20
    assert "categories" not in json.dumps(chart)  # a description, never values

    url = f"/api/v1/charts/{chart['id']}"
    assert api.get(url, headers=tree.user.headers).json() == chart
    for listed in ("/api/v1/charts", f"/api/v1/datasets/{dataset}/charts"):
        items = api.get(listed, headers=tree.user.headers).json()["items"]
        assert [item["id"] for item in items] == [chart["id"]]

    renamed = api.patch(url, json={"name": "Renamed"}, headers=tree.user.headers).json()
    assert renamed["name"] == "Renamed" and renamed["config"] == chart["config"]
    changed = api.patch(
        url, json={"config": {"type": "pie", "x": 0, "y": SUM}}, headers=tree.user.headers
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["config"]["type"] == "pie" and changed.json()["name"] == "Renamed"
    bad = api.patch(url, json={"config": {"type": "line", "x": 0}}, headers=tree.user.headers)
    assert bad.status_code == 422
    assert api.get(url, headers=tree.user.headers).json()["config"]["type"] == "pie"

    assert api.delete(url, headers=tree.user.headers).status_code == 204
    assert api.get(url, headers=tree.user.headers).status_code == 404


def test_only_the_owner_reaches_a_chart(api, file, make_tree):  # noqa: F811
    tree, dataset = file
    other = make_tree().user
    chart = save(api, tree.user, dataset).json()
    url = f"/api/v1/charts/{chart['id']}"

    refused = [
        api.post(
            f"/api/v1/datasets/{dataset}/charts/data", json={"config": BAR}, headers=other.headers
        ),
        api.post(
            f"/api/v1/datasets/{dataset}/charts",
            json={"name": "x", "config": BAR},
            headers=other.headers,
        ),
        api.get(f"/api/v1/datasets/{dataset}/charts", headers=other.headers),
        api.get(url, headers=other.headers),
        api.patch(url, json={"name": "mine now"}, headers=other.headers),
        api.delete(url, headers=other.headers),
    ]
    assert [r.status_code for r in refused] == [404] * len(refused)
    assert api.get("/api/v1/charts", headers=other.headers).json()["items"] == []
    assert api.get(url).status_code == 401
    assert api.get(url, headers=tree.user.headers).json()["name"] == "Sales by city"


@pytest.mark.parametrize(
    "config",
    [
        {"type": "radar", "x": 0},
        {"type": "bar", "x": 0, "option": {"tooltip": "<script>"}},
        {"type": "bar", "x": 0, "title": "a" * 121},
        {"type": "pie", "x": 0, "limit": 50},
        {"type": "heatmap", "columns": [1]},
    ],
)
def test_configurations_outside_the_fixed_shapes_are_refused(api, file, config):  # noqa: F811
    tree, dataset = file
    response = api.post(
        f"/api/v1/datasets/{dataset}/charts/data",
        json={"config": config},
        headers=tree.user.headers,
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_a_saved_chart_goes_with_its_dataset(api, file, admin):  # noqa: F811
    tree, dataset = file
    chart = save(api, tree.user, dataset).json()
    assert api.delete(f"/api/v1/datasets/{dataset}", headers=tree.user.headers).status_code == 204
    [[count]] = admin.run("select count(*) from public.charts where id = :id", id=chart["id"])
    assert count == 0
