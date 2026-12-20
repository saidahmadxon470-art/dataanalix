"""Fixtures for tests against the local Supabase stack (`npx supabase start`).

They create real users through Supabase Auth and delete them afterwards. They only ever
connect to this machine.
"""

import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from helpers import ADMIN_DB_URL, API_DB_URL, SUPABASE_URL, make_settings
from pg8000.native import Connection

from app.db.database import connection_arguments
from app.main import create_app

REPO = Path(__file__).resolve().parents[4]


@pytest.fixture(scope="session")
def keys() -> dict:
    try:
        httpx2.get(f"{SUPABASE_URL}/auth/v1/health", timeout=5)
    except httpx2.HTTPError:
        pytest.skip("Local Supabase is not running (npx supabase start)")
    npx = shutil.which("npx")
    output = subprocess.run(
        [npx, "supabase", "status", "-o", "json"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    ).stdout
    return json.loads(output[output.index("{") :])


@pytest.fixture(scope="session")
def publishable_key(keys) -> str:
    return keys["PUBLISHABLE_KEY"]


@pytest.fixture(scope="session")
def admin(publishable_key):
    connection = Connection(**connection_arguments(ADMIN_DB_URL))
    yield connection
    connection.close()


class User:
    def __init__(self, user_id: str, token: str, apikey: str):
        self.id = user_id
        self.headers = {"Authorization": f"Bearer {token}"}
        self.data_api_headers = self.headers | {"apikey": apikey}


@pytest.fixture
def make_user(keys, publishable_key, admin):
    created: list[str] = []

    def make(data: dict | None = None) -> User:
        credentials = {"email": f"test-{uuid4().hex}@example.test", "password": uuid4().hex}
        secret = keys["SECRET_KEY"]
        response = httpx2.post(
            f"{SUPABASE_URL}/auth/v1/admin/users",
            headers={"apikey": secret, "Authorization": f"Bearer {secret}"},
            json=credentials | {"email_confirm": True, "user_metadata": data or {}},
            timeout=20,
        )
        response.raise_for_status()
        created.append(response.json()["id"])
        response = httpx2.post(
            f"{SUPABASE_URL}/auth/v1/token?grant_type=password",
            headers={"apikey": publishable_key},
            json=credentials,
            timeout=20,
        )
        response.raise_for_status()
        body = response.json()
        user = User(body["user"]["id"], body["access_token"], publishable_key)
        user.email = credentials["email"]
        user.password = credentials["password"]
        return user

    yield make

    secret = keys["SECRET_KEY"]
    for user_id in created:
        # Test cleanup only: the application never uses the secret key.
        for bucket in ("datasets", "reports", "avatars"):
            files = admin.run(
                "select name from storage.objects where bucket_id = :b and name like :p",
                b=bucket,
                p=f"{user_id}/%",
            )
            if files:
                httpx2.request(
                    "DELETE",
                    f"{SUPABASE_URL}/storage/v1/object/{bucket}",
                    headers={"apikey": secret, "Authorization": f"Bearer {secret}"},
                    json={"prefixes": [name for (name,) in files]},
                    timeout=20,
                ).raise_for_status()
        owned = admin.run("select id from public.workspaces where owner_id = :u", u=user_id)
        admin.run("delete from auth.users where id = :u", u=user_id)
        admin.run("delete from public.audit_logs where actor_id = :u", u=user_id)
        admin.run(
            "delete from public.limit_changes where actor_id = :u or target_user_id = :u", u=user_id
        )
        admin.run("delete from public.file_deletions where owner_id = :u", u=user_id)
        admin.run(
            "delete from public.account_events where user_id = :u or user_ref = :r",
            u=user_id,
            r=hashlib.sha256(user_id.encode()).hexdigest(),
        )
        for (workspace_id,) in owned:
            admin.run("delete from public.audit_logs where workspace_id = :w", w=workspace_id)


@pytest.fixture
def api(publishable_key):
    settings = make_settings(
        database_url=API_DB_URL,
        supabase_url=SUPABASE_URL,
        supabase_publishable_key=publishable_key,
    )
    with TestClient(create_app(settings)) as client:
        yield client


class Tree:
    """One user's workspace > project > dataset > analysis run."""

    def __init__(self, user, workspace, project, dataset, run):
        self.user, self.workspace, self.project = user, workspace, project
        self.dataset, self.run = dataset, run


@pytest.fixture
def make_tree(api, admin, make_user):
    def make() -> Tree:
        user = make_user()

        def post(path, body):
            response = api.post(f"/api/v1{path}", json=body, headers=user.headers)
            assert response.status_code == 201, response.text
            return response.json()

        workspace = post("/workspaces", {"name": "Sales"})
        project = post(f"/workspaces/{workspace['id']}/projects", {"name": "Q4"})
        dataset = post(f"/projects/{project['id']}/datasets", {"name": "Orders"})
        # Runs are written by the system, so the test seeds one as the administrator.
        run_id = admin.run(
            "insert into public.analysis_runs"
            " (workspace_id, dataset_id, operation, operation_version, warnings)"
            " values (:w, :d, 'row_count', '1', '[\"small sample\"]') returning id",
            w=workspace["id"],
            d=dataset["id"],
        )[0][0]
        return Tree(user, workspace, project, dataset, str(run_id))

    return make
