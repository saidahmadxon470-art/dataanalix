import pytest

pytestmark = pytest.mark.integration


def test_readiness(api):
    assert api.get("/api/v1/health/ready").json() == {"status": "ready"}


def test_workspace_crud(api, make_user):
    headers = make_user().headers

    created = api.post("/api/v1/workspaces", json={"name": "  Sales  "}, headers=headers)
    assert created.status_code == 201
    assert created.json()["name"] == "Sales"
    url = f"/api/v1/workspaces/{created.json()['id']}"

    assert api.get(url, headers=headers).status_code == 200
    updated = api.patch(url, json={"name": "Finance"}, headers=headers).json()
    assert updated["name"] == "Finance"
    assert updated["updated_at"] > created.json()["updated_at"]
    assert [w["name"] for w in api.get("/api/v1/workspaces", headers=headers).json()["items"]] == [
        "Finance"
    ]
    assert api.delete(url, headers=headers).status_code == 204
    assert api.get(url, headers=headers).status_code == 404
    assert api.delete(url, headers=headers).status_code == 404


def test_project_and_dataset_crud(api, make_tree):
    tree = make_tree()
    headers = tree.user.headers
    project_url = f"/api/v1/projects/{tree.project['id']}"
    dataset_url = f"/api/v1/datasets/{tree.dataset['id']}"

    assert api.get(project_url, headers=headers).json()["name"] == "Q4"
    patched = api.patch(project_url, json={"description": "Year end"}, headers=headers).json()
    assert (patched["name"], patched["description"]) == ("Q4", "Year end")
    listed = api.get(f"/api/v1/workspaces/{tree.workspace['id']}/projects", headers=headers)
    assert [p["id"] for p in listed.json()["items"]] == [tree.project["id"]]

    dataset = api.get(dataset_url, headers=headers).json()
    assert (dataset["status"], dataset["source_format"]) == ("pending", "csv")
    assert dataset["workspace_id"] == tree.workspace["id"]
    assert "storage_path" not in dataset
    renamed = api.patch(dataset_url, json={"name": "Orders 2026"}, headers=headers)
    assert renamed.json()["name"] == "Orders 2026"
    listed = api.get(f"/api/v1/projects/{tree.project['id']}/datasets", headers=headers)
    assert [d["id"] for d in listed.json()["items"]] == [tree.dataset["id"]]

    assert api.delete(dataset_url, headers=headers).status_code == 204
    assert api.delete(project_url, headers=headers).status_code == 204
    assert api.get(project_url, headers=headers).status_code == 404


def test_analysis_history(api, make_tree):
    tree = make_tree()
    headers = tree.user.headers

    history = api.get(f"/api/v1/datasets/{tree.dataset['id']}/analysis-runs", headers=headers)

    assert [run["id"] for run in history.json()["items"]] == [tree.run]
    run = api.get(f"/api/v1/analysis-runs/{tree.run}", headers=headers).json()
    assert (run["status"], run["warnings"], run["parameters"]) == ("queued", ["small sample"], {})


def test_pagination(api, make_user):
    headers = make_user().headers
    for name in ("a", "b", "c"):
        api.post("/api/v1/workspaces", json={"name": name}, headers=headers)

    first = api.get("/api/v1/workspaces?limit=2", headers=headers).json()
    second = api.get("/api/v1/workspaces?limit=2&offset=2", headers=headers).json()

    assert [w["name"] for w in first["items"] + second["items"]] == ["c", "b", "a"]
    assert api.get("/api/v1/workspaces?limit=101", headers=headers).status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"name": "   "},
        {"name": "x" * 121},
        {"name": "ok", "owner_id": "00000000-0000-0000-0000-000000000000"},
        {"name": "nul\u0000byte"},
    ],
)
def test_invalid_workspace_input(api, make_user, body):
    response = api.post("/api/v1/workspaces", json=body, headers=make_user().headers)

    assert response.status_code == 422
    assert "error" in response.json()


def test_system_fields_cannot_be_set_and_patch_is_validated(api, make_tree):
    tree = make_tree()
    url = f"/api/v1/datasets/{tree.dataset['id']}"
    for body in ({"status": "ready"}, {"row_count": 5}, {"name": None}, {}):
        assert api.patch(url, json=body, headers=tree.user.headers).status_code == 422
    too_big = {"name": "big", "size_bytes": 50 * 1024 * 1024 + 1}
    create_url = f"/api/v1/projects/{tree.project['id']}/datasets"
    assert api.post(create_url, json=too_big, headers=tree.user.headers).status_code == 422
