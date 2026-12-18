"""One user must never reach another user's records: through the API, through the Supabase
Data API, or with SQL running as their database role."""

import json
from contextlib import contextmanager
from uuid import uuid4

import httpx2
import pytest
from helpers import API_DB_URL, SUPABASE_URL
from pg8000.exceptions import DatabaseError
from pg8000.native import Connection

from app.db.database import connection_arguments

pytestmark = pytest.mark.integration

TABLES = [
    "profiles",
    "workspaces",
    "projects",
    "datasets",
    "analysis_runs",
    "result_verifications",
    "charts",
    "reports",
    "conversations",
    "messages",
    "usage_events",
    "audit_logs",
]


@pytest.fixture
def two_users(make_tree, admin):
    """Alice has a row in every table; Bob is another signed-in user with his own data."""
    alice, bob = make_tree(), make_tree()
    ids = {"w": alice.workspace["id"], "p": alice.project["id"], "u": alice.user.id}
    conversation = admin.run(
        "insert into public.conversations (workspace_id, project_id, title)"
        " values (:w, :p, 'private') returning id",
        w=ids["w"],
        p=ids["p"],
    )[0][0]
    admin.run(
        "insert into public.messages (workspace_id, conversation_id, content)"
        " values (:w, :c, 'secret')",
        w=ids["w"],
        c=conversation,
    )
    admin.run(
        "insert into public.usage_events (user_id, workspace_id, event_type)"
        " values (:u, :w, 'test')",
        u=ids["u"],
        w=ids["w"],
    )
    admin.run(
        "insert into public.result_verifications (workspace_id, dataset_id, subject, run_id,"
        " operation, status, verifier_version, engine_version, dataset_sha256, checks,"
        " duration_ms) values (:w, :d, 'run', :r, 'x', 'verified', '1', '1', repeat('a', 64),"
        " '[]'::jsonb, 1)",
        w=ids["w"],
        d=alice.dataset["id"],
        r=alice.run,
    )
    admin.run(
        "insert into public.charts (workspace_id, dataset_id, name, config)"
        " values (:w, :d, 'private', '{}'::jsonb)",
        w=ids["w"],
        d=alice.dataset["id"],
    )
    admin.run(
        "insert into public.reports (workspace_id, dataset_id, kind, title, language)"
        " values (:w, :d, 'sales', 'private', 'en')",
        w=ids["w"],
        d=alice.dataset["id"],
    )
    alice.conversation = str(conversation)
    return alice, bob


@contextmanager
def acting_as(admin, user_id, role="authenticated"):
    """SQL as a signed-in user, rolled back afterwards."""
    admin.run("begin")
    try:
        admin.run(f"set local role {role}")
        claims = json.dumps({"sub": user_id, "role": role})
        admin.run("select set_config('request.jwt.claims', :c, true)", c=claims)
        yield admin
    finally:
        admin.run("rollback")


def error_code(connection, query, **params):
    try:
        connection.run(query, **params)
    except DatabaseError as exc:
        return exc.args[0]["C"]
    return None


def test_api_hides_other_users_records(api, two_users):
    alice, bob = two_users
    headers = bob.user.headers
    w, p, d = alice.workspace["id"], alice.project["id"], alice.dataset["id"]
    attempts = [
        ("GET", f"/workspaces/{w}", None),
        ("PATCH", f"/workspaces/{w}", {"name": "stolen"}),
        ("DELETE", f"/workspaces/{w}", None),
        ("GET", f"/workspaces/{w}/projects", None),
        ("POST", f"/workspaces/{w}/projects", {"name": "intruder"}),
        ("GET", f"/projects/{p}", None),
        ("PATCH", f"/projects/{p}", {"name": "stolen"}),
        ("DELETE", f"/projects/{p}", None),
        ("GET", f"/projects/{p}/datasets", None),
        ("POST", f"/projects/{p}/datasets", {"name": "intruder"}),
        ("GET", f"/datasets/{d}", None),
        ("PATCH", f"/datasets/{d}", {"name": "stolen"}),
        ("DELETE", f"/datasets/{d}", None),
        ("GET", f"/datasets/{d}/analysis-runs", None),
        ("GET", f"/analysis-runs/{alice.run}", None),
    ]
    for method, path, body in attempts:
        response = api.request(method, f"/api/v1{path}", json=body, headers=headers)
        assert response.status_code == 404, (method, path, response.text)

    mine = api.get("/api/v1/workspaces", headers=headers).json()["items"]
    assert [item["id"] for item in mine] == [bob.workspace["id"]]
    # Alice's data is untouched.
    owner = alice.user.headers
    assert api.get(f"/api/v1/workspaces/{w}", headers=owner).json()["name"] == "Sales"
    assert api.get(f"/api/v1/datasets/{d}", headers=owner).json()["name"] == "Orders"


@pytest.mark.parametrize("table", TABLES)
def test_sql_as_another_user_sees_and_changes_nothing(admin, two_users, table):
    alice, bob = two_users
    column = {"profiles": "id", "usage_events": "user_id", "audit_logs": "actor_id"}.get(table)
    column, value = (
        (column, alice.user.id)
        if column
        else (
            ("id", alice.workspace["id"])
            if table == "workspaces"
            else ("workspace_id", alice.workspace["id"])
        )
    )
    count = f"select count(*) from public.{table} where {column} = :v"

    assert admin.run(count, v=value)[0][0] > 0, "the test needs a row to protect"
    with acting_as(admin, alice.user.id):
        assert admin.run(count, v=value)[0][0] > 0
    with acting_as(admin, bob.user.id):
        assert admin.run(count, v=value)[0][0] == 0
    # Delete is either refused outright or matches no rows.
    with acting_as(admin, bob.user.id):
        try:
            deleted = admin.run(
                f"delete from public.{table} where {column} = :v returning 1", v=value
            )
            assert deleted == []
        except DatabaseError as exc:
            assert exc.args[0]["C"] == "42501"


@pytest.mark.parametrize(
    "statement",
    [
        "update public.profiles set full_name = 'x' where id = :u returning 1",
        "update public.workspaces set name = 'x' where id = :w returning 1",
        "update public.projects set name = 'x' where workspace_id = :w returning 1",
        "update public.datasets set name = 'x' where workspace_id = :w returning 1",
        "update public.conversations set title = 'x' where workspace_id = :w returning 1",
        "update public.charts set name = 'x' where workspace_id = :w returning 1",
    ],
)
def test_sql_update_of_another_users_row_matches_nothing(admin, two_users, statement):
    alice, bob = two_users
    values = {"u": alice.user.id} if ":u" in statement else {"w": alice.workspace["id"]}
    with acting_as(admin, bob.user.id):
        assert admin.run(statement, **values) == []


def test_sql_cannot_plant_rows_in_another_users_workspace(admin, two_users):
    alice, bob = two_users
    a_w, a_p, b_w = alice.workspace["id"], alice.project["id"], bob.workspace["id"]
    project = "insert into public.projects (workspace_id, name) values (:w, 'x')"
    dataset = "insert into public.datasets (workspace_id, project_id, name) values (:w, :p, 'x')"
    message = (
        "insert into public.messages (workspace_id, conversation_id, content) values (:w, :c, 'x')"
    )

    with acting_as(admin, bob.user.id):
        assert error_code(admin, project, w=a_w) == "42501"
    with acting_as(admin, bob.user.id):
        assert error_code(admin, dataset, w=a_w, p=a_p) == "42501"
    with acting_as(admin, bob.user.id):
        # Own workspace, someone else's parent: the composite foreign key refuses it.
        assert error_code(admin, dataset, w=b_w, p=a_p) == "23503"
    with acting_as(admin, bob.user.id):
        assert error_code(admin, message, w=a_w, c=alice.conversation) == "42501"
    chart = (
        "insert into public.charts (workspace_id, dataset_id, name, config)"
        " values (:w, :d, 'x', '{}'::jsonb)"
    )
    with acting_as(admin, bob.user.id):
        assert error_code(admin, chart, w=a_w, d=alice.dataset["id"]) == "42501"
    with acting_as(admin, bob.user.id):
        assert error_code(admin, chart, w=b_w, d=alice.dataset["id"]) == "23503"


@pytest.mark.parametrize(
    "statement",
    [
        "insert into public.workspaces (owner_id, name) values (:u, 'x')",
        "update public.workspaces set owner_id = :u",
        "update public.datasets set status = 'ready' where id::text <> :u",
        "insert into public.analysis_runs (operation) values (:u)",
        "insert into public.result_verifications (operation) values (:u)",
        "update public.result_verifications set status = 'verified'",
        "delete from public.result_verifications",
        "insert into public.usage_events (user_id, event_type) values (:u, 'x')",
        "insert into public.audit_logs (actor_id) values (:u)",
        "delete from public.audit_logs where actor_id = :u",
        "insert into public.profiles (id) values (:u)",
    ],
)
def test_system_managed_data_is_not_writable_by_users(admin, make_user, statement):
    user = make_user()
    with acting_as(admin, user.id):
        assert error_code(admin, statement, u=user.id) == "42501"


def test_update_policy_with_check_stops_giving_a_row_away(admin, two_users):
    """Column grants already forbid this; grant it (rolled back) to test the policy itself."""
    alice, bob = two_users
    admin.run("begin")
    try:
        admin.run("grant update (owner_id) on public.workspaces to authenticated")
        admin.run("set local role authenticated")
        admin.run(
            "select set_config('request.jwt.claims', :c, true)",
            c=json.dumps({"sub": alice.user.id}),
        )
        code = error_code(
            admin,
            "update public.workspaces set owner_id = :bob where id = :w",
            bob=bob.user.id,
            w=alice.workspace["id"],
        )
        assert code == "42501"
    finally:
        admin.run("rollback")


@pytest.mark.parametrize("table", TABLES)
def test_signed_out_role_has_no_access(admin, table):
    with acting_as(admin, str(uuid4()), role="anon"):
        assert error_code(admin, f"select * from public.{table}") == "42501"


def test_backend_login_has_no_access_until_it_switches_role(publishable_key):
    connection = Connection(**connection_arguments(API_DB_URL))
    try:
        assert error_code(connection, "select * from public.workspaces") == "42501"
    finally:
        connection.close()


def test_every_public_table_has_rls_and_every_update_policy_checks_both_sides(admin):
    unprotected = admin.run(
        "select relname from pg_class c join pg_namespace n on n.oid = c.relnamespace"
        " where n.nspname = 'public' and c.relkind in ('r', 'p') and not c.relrowsecurity"
    )
    assert unprotected == []
    incomplete = admin.run(
        "select tablename, policyname from pg_policies where schemaname = 'public'"
        " and cmd in ('UPDATE', 'ALL') and (qual is null or with_check is null)"
    )
    assert incomplete == []


def test_data_api_enforces_the_same_boundaries(two_users):
    alice, bob = two_users
    rest = f"{SUPABASE_URL}/rest/v1"
    target = {"id": f"eq.{alice.workspace['id']}"}
    headers = bob.user.data_api_headers | {"Prefer": "return=representation"}

    assert httpx2.get(f"{rest}/workspaces", params=target, headers=headers).json() == []
    patched = httpx2.patch(f"{rest}/workspaces", params=target, headers=headers, json={"name": "x"})
    assert patched.json() == []
    assert httpx2.delete(f"{rest}/workspaces", params=target, headers=headers).json() == []
    assert (
        len(
            httpx2.get(
                f"{rest}/workspaces", params=target, headers=alice.user.data_api_headers
            ).json()
        )
        == 1
    )
    signed_out = {"apikey": bob.user.data_api_headers["apikey"]}
    assert httpx2.get(f"{rest}/workspaces", headers=signed_out).status_code in (401, 403)
    fake_run = httpx2.post(f"{rest}/analysis_runs", headers=headers, json={"operation": "x"})
    assert fake_run.status_code == 403


def test_user_metadata_grants_nothing(api, make_user, make_tree):
    """Metadata is editable by its owner, so claiming to be someone else must not work."""
    alice = make_tree()
    mallory = make_user(data={"role": "service_role", "sub": alice.user.id, "admin": True})

    assert api.get("/api/v1/workspaces", headers=mallory.headers).json()["items"] == []
    url = f"/api/v1/workspaces/{alice.workspace['id']}"
    assert api.get(url, headers=mallory.headers).status_code == 404


def test_profile_is_created_and_writes_are_audited(admin, two_users):
    alice, _ = two_users
    assert admin.run("select count(*) from public.profiles where id = :u", u=alice.user.id) == [[1]]
    with acting_as(admin, alice.user.id):
        actions = admin.run("select table_name, action from public.audit_logs order by 1")
    assert actions == [["datasets", "insert"], ["projects", "insert"], ["workspaces", "insert"]]
