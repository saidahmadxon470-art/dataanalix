# ruff: noqa: F811
"""Security of the API as a whole (Phase 23): what every route enforces, whatever it does.

Narrower boundaries are tested where they live: row level security in test_isolation.py,
file validation in test_upload_validation.py, settings and deletion in test_settings_api.py.
"""

import logging
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from helpers import API_DB_URL, SUPABASE_URL, make_settings, upload_as
from test_preview_api import api, cache_dir  # noqa: F401  (fixtures)

from app.main import create_app

pytestmark = pytest.mark.integration
V1 = "/api/v1"
OPEN = {
    f"{V1}/health",  # no user data; for load balancers
    f"{V1}/health/ready",
    f"{V1}/auth/telegram/start",  # signing in: there is no user yet (test_telegram_sign_in.py)
    f"{V1}/auth/telegram/code",
}
SECURITY_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
    "cache-control": "no-store",
}


def routes(api):
    """Every (method, path) the API publishes, with ids filled in."""
    for path, operations in api.get("/openapi.json").json()["paths"].items():
        if path in OPEN:
            continue
        for method in operations:
            yield method.upper(), path.format_map(Fill())


class Fill(dict):
    def __missing__(self, key):
        return str(uuid4())


# --- authentication ---------------------------------------------------------------------------


def test_every_route_but_health_and_sign_in_refuses_a_request_without_a_token(api):
    served = list(routes(api))
    assert len(served) > 80  # a guard against the walk silently finding nothing
    for method, path in served:
        response = api.request(method, path)
        assert (method, path, response.status_code) == (method, path, 401), response.text


def test_every_route_refuses_a_token_that_is_not_valid(api):
    for method, path in routes(api):
        response = api.request(method, path, headers={"Authorization": "Bearer not.a.token"})
        assert (method, path, response.status_code) == (method, path, 401)


@pytest.mark.parametrize(
    "header",
    [
        "Basic dXNlcjpwYXNz",
        "Bearer",
        "Bearer ",
        "bearer a.b.c",
        "Token abc",
        "Bearer " + "a" * 20000,
        "Bearer eyJhbGciOiJub25lIn0.eyJzdWIiOiIxIiwicm9sZSI6ImF1dGhlbnRpY2F0ZWQifQ.",
    ],
)
def test_malformed_credentials_are_refused_without_an_error(api, header):
    response = api.get(f"{V1}/me", headers={"Authorization": header})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_a_token_with_a_changed_signature_or_body_is_refused(api, make_user):
    header, body, signature = make_user().headers["Authorization"].split(" ")[1].split(".")
    flipped = signature[:-2] + ("AA" if not signature.endswith("AA") else "BB")
    for forged in (f"{header}.{body}.{flipped}", f"{header}.{body[:-2]}AA.{signature}"):
        response = api.get(f"{V1}/me", headers={"Authorization": f"Bearer {forged}"})
        assert response.status_code == 401


def test_the_publishable_key_is_not_a_user_token(api, publishable_key):
    response = api.get(f"{V1}/me", headers={"Authorization": f"Bearer {publishable_key}"})
    assert response.status_code == 401


# --- what every answer carries ----------------------------------------------------------------


def test_every_answer_carries_the_security_headers(api, make_user):
    user = make_user()
    answers = [
        api.get(f"{V1}/health"),
        api.get(f"{V1}/me"),  # 401
        api.get(f"{V1}/me", headers=user.headers),  # 200
        api.get(f"{V1}/datasets/{uuid4()}", headers=user.headers),  # 404
        api.post(f"{V1}/workspaces", json={"name": 1}, headers=user.headers),  # 422
    ]
    assert [r.status_code for r in answers] == [200, 401, 200, 404, 422]
    for response in answers:
        for name, value in SECURITY_HEADERS.items():
            assert response.headers.get(name) == value, (response.status_code, name)
        assert "default-src 'none'" in response.headers["content-security-policy"]


def test_the_api_allows_no_other_site_to_read_its_answers(api, make_user):
    user = make_user()
    for headers in ({"Origin": "https://evil.example"}, {"Origin": "null"}):
        response = api.get(f"{V1}/me", headers=user.headers | headers)
        assert not any(name.startswith("access-control-") for name in response.headers)
    preflight = api.options(
        f"{V1}/me",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert preflight.status_code == 405
    assert "access-control-allow-origin" not in preflight.headers


def test_the_documentation_is_not_served_in_production(publishable_key):
    # Production refuses the local http address, so this uses placeholders (nothing connects).
    settings = make_settings(
        app_env="production",
        database_url="postgresql://dataanalix_api:long-random@db.example.com:5432/postgres",
        supabase_url="https://abc.supabase.co",
        supabase_publishable_key="sb_publishable_example",
    )
    with TestClient(create_app(settings)) as production:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert production.get(path).status_code == 404


# --- limits -----------------------------------------------------------------------------------


@pytest.fixture
def strict_api(publishable_key):
    settings = make_settings(
        database_url=API_DB_URL,
        supabase_url=SUPABASE_URL,
        supabase_publishable_key=publishable_key,
        api_requests_per_minute=10,
    )
    with TestClient(create_app(settings)) as client:
        yield client


def test_a_user_who_calls_too_often_is_slowed_and_others_are_not(strict_api, make_user):
    busy, calm = make_user(), make_user()
    statuses = [strict_api.get(f"{V1}/me", headers=busy.headers).status_code for _ in range(12)]
    assert statuses == [200] * 10 + [429] * 2
    refused = strict_api.get(f"{V1}/me", headers=busy.headers)
    assert refused.json()["error"]["code"] == "rate_limited"
    assert refused.headers["retry-after"]
    assert strict_api.get(f"{V1}/me", headers=calm.headers).status_code == 200


def test_the_limit_counts_requests_that_fail_too(strict_api, make_user):
    user = make_user()
    for _ in range(10):
        assert strict_api.get(f"{V1}/datasets/{uuid4()}", headers=user.headers).status_code == 404
    assert strict_api.get(f"{V1}/me", headers=user.headers).status_code == 429


def test_security_events_cannot_be_used_to_fill_the_log(api, make_user, admin):
    user = make_user()
    body = {"event": "other_sessions_signed_out"}
    codes = [
        api.post(f"{V1}/me/events", json=body, headers=user.headers).status_code for _ in range(14)
    ]
    assert codes == [204] * 10 + [429] * 4
    assert (
        admin.run("select count(*) from public.account_events where user_id = :u", u=user.id)[0][0]
        == 10
    )


# --- injection through parameters -------------------------------------------------------------


@pytest.mark.parametrize(
    "payload",
    ["' or '1'='1", "'; drop table public.datasets; --", "%", "_", "\\", "\x00", "a" * 5000],
)
def test_search_text_is_data_never_part_of_the_query(api, make_tree, payload):
    mine, theirs = make_tree(), make_tree()
    response = api.get(f"{V1}/datasets", params={"q": payload}, headers=mine.user.headers)
    assert response.status_code in (200, 422), response.text
    if response.status_code == 200:
        ids = {item["id"] for item in response.json()["items"]}
        assert theirs.dataset["id"] not in ids
        assert "Orders" not in response.text or payload in ("%", "_")  # % and _ are literal


@pytest.mark.parametrize("name", ["sort", "status", "kind"])
@pytest.mark.parametrize(
    "payload", ["created; drop table public.datasets", "name desc, (select 1)", "1"]
)
def test_sort_and_filter_choices_must_come_from_the_fixed_lists(api, make_user, name, payload):
    response = api.get(f"{V1}/datasets", params={name: payload}, headers=make_user().headers)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_ids_in_the_address_must_be_ids(api, make_user):
    user = make_user()
    for bad in ("1 or 1=1", "..%2f..%2fetc", "null", "00000000-0000-0000-0000-00000000000g"):
        response = api.get(f"{V1}/datasets/{bad}", headers=user.headers)
        assert response.status_code in (404, 422)


# --- nothing private leaves in an error or a log ---------------------------------------------


SECRET = "zq-private-value-81c3"


def test_a_rejected_request_does_not_echo_what_was_sent(api, make_user):
    user = make_user()
    for response in (
        api.post(f"{V1}/workspaces", json={"name": 5, "note": SECRET}, headers=user.headers),
        api.patch(f"{V1}/me", json={"full_name": [SECRET], "theme": SECRET}, headers=user.headers),
        api.post(f"{V1}/me/deletion", json={"confirmation": SECRET}, headers=user.headers),
    ):
        assert response.status_code in (422,)
        assert SECRET not in response.text


def test_a_refused_file_leaks_neither_in_the_answer_nor_in_the_logs(api, make_tree, caplog):
    tree = make_tree()
    content = f"id,name\n1,{SECRET}\n2,{SECRET},extra,columns\n".encode()
    with caplog.at_level(logging.DEBUG):
        response = upload_as(api, tree.user, tree.project["id"], "private.csv", content)
    assert response.status_code == 422
    assert SECRET not in response.text
    assert SECRET not in caplog.text


def test_an_error_inside_the_service_is_not_explained_to_the_caller(api, make_user, monkeypatch):
    from app.services import profiles

    def broken(*_args, **_kwargs):
        raise RuntimeError(f"connection string postgres://secret:{SECRET}@db")

    monkeypatch.setattr(profiles, "get", broken)
    user = make_user()
    with TestClient(api.app, raise_server_exceptions=False) as quiet:
        response = quiet.get(f"{V1}/me", headers=user.headers)
    assert response.status_code == 500
    assert SECRET not in response.text
    assert "postgres://" not in response.text


# --- after the account is gone ----------------------------------------------------------------


def test_a_token_that_outlives_its_account_can_neither_read_nor_write(api, make_user, admin):
    user = make_user()
    assert (
        api.post(f"{V1}/workspaces", json={"name": "Mine"}, headers=user.headers).status_code == 201
    )
    deleted = api.post(f"{V1}/me/deletion", json={"confirmation": user.email}, headers=user.headers)
    assert deleted.status_code == 204

    # The old access token still has a valid signature until it expires; the data is gone.
    assert api.get(f"{V1}/workspaces", headers=user.headers).json().get("items", []) == []
    created = api.post(f"{V1}/workspaces", json={"name": "Ghost"}, headers=user.headers)
    assert not created.is_success, created.text
    avatar = api.put(
        f"{V1}/me/avatar", content=b"x", headers=user.headers | {"Content-Type": "image/png"}
    )
    assert not avatar.is_success
    assert (
        admin.run("select count(*) from public.workspaces where owner_id = :u", u=user.id)[0][0]
        == 0
    )
    assert (
        admin.run("select count(*) from storage.objects where name like :p", p=f"{user.id}/%")[0][0]
        == 0
    )


def test_the_data_api_agrees_after_the_account_is_gone(api, make_user):
    user = make_user()
    api.post(f"{V1}/me/deletion", json={"confirmation": user.email}, headers=user.headers)
    response = httpx2.post(
        f"{SUPABASE_URL}/rest/v1/workspaces",
        json={"name": "Ghost", "owner_id": user.id},
        headers=user.data_api_headers,
    )
    assert not response.is_success


# --- the database as migrations leave it ------------------------------------------------------

# Functions a signed-in user may call through the Data API; each answers only about the caller.
# admin_stats refuses anyone who is not an administrator; site_ping only counts a visit.
CALLABLE_BY_USERS = {"is_knowledge_admin", "is_usage_admin", "usage_overview", "beta_invite_only"}
CALLABLE_BY_USERS |= {"admin_stats", "site_ping"}
# Callable without signing in: the sign-up page asks whether an invitation is needed. It returns
# that one boolean and nothing about who is invited. site_ping answers nothing: it counts a
# visit, within a limit of its own.
CALLABLE_WITHOUT_SESSION = {"beta_invite_only", "site_ping"}


def test_privileged_functions_are_pinned_and_not_callable_by_the_public(admin):
    rows = admin.run(
        """
        select p.proname, coalesce(array_to_string(p.proconfig, ','), ''),
               has_function_privilege('anon', p.oid, 'execute'),
               has_function_privilege('public', p.oid, 'execute'),
               has_function_privilege('authenticated', p.oid, 'execute')
        from pg_proc p join pg_namespace n on n.oid = p.pronamespace
        where n.nspname = 'public' and p.prosecdef
        """
    )
    assert len(rows) > 10  # a guard against the query finding nothing
    for name, config, anon, public, authenticated in rows:
        assert "search_path=" in config, f"{name} can be redirected through search_path"
        assert not public, f"{name} is granted to everyone"
        assert anon == (name in CALLABLE_WITHOUT_SESSION), f"{name}: unexpected anonymous access"
        assert authenticated == (name in CALLABLE_BY_USERS), f"{name}: unexpected user access"


def test_every_bucket_is_private_and_limited_to_the_types_it_holds(admin):
    buckets = admin.run(
        "select id, public, file_size_limit, allowed_mime_types from storage.buckets"
    )
    assert {b[0] for b in buckets} >= {"datasets", "reports", "avatars"}
    for name, public, size, types in buckets:
        assert public is False, f"{name} is readable without signing in"
        assert size and types, f"{name} has no size or type limit"


def test_a_signed_in_user_has_no_way_to_read_a_file_through_a_public_address(make_user):
    user = make_user()
    for bucket in ("datasets", "reports", "avatars"):
        address = f"{SUPABASE_URL}/storage/v1/object/public/{bucket}/{user.id}/x"
        assert httpx2.get(address, headers=user.headers).status_code in (400, 404)
        listing = httpx2.post(
            f"{SUPABASE_URL}/storage/v1/object/list/{bucket}",
            json={"prefix": "", "limit": 100},
            headers=user.data_api_headers,
        )
        assert listing.status_code == 200 and listing.json() == []  # nobody else's files


def test_one_user_cannot_list_or_read_another_users_files(api, make_user):
    owner, other = make_user(), make_user()
    from test_settings_api import avatar, png

    assert avatar(api, owner, png()).status_code == 204
    path = f"{owner.id}/avatar"
    listing = httpx2.post(
        f"{SUPABASE_URL}/storage/v1/object/list/avatars",
        json={"prefix": owner.id, "limit": 100},
        headers=other.data_api_headers,
    )
    assert listing.json() == []
    for style in ("authenticated", "sign"):
        address = f"{SUPABASE_URL}/storage/v1/object/{style}/avatars/{path}"
        method = httpx2.post if style == "sign" else httpx2.get
        kwargs = {"json": {"expiresIn": 60}} if style == "sign" else {}
        response = method(address, headers=other.data_api_headers, **kwargs)
        assert response.status_code in (400, 401, 403, 404), (style, response.status_code)
    # and may not overwrite it
    put = httpx2.post(
        f"{SUPABASE_URL}/storage/v1/object/avatars/{path}",
        content=png(),
        headers=other.data_api_headers | {"Content-Type": "image/png", "x-upsert": "true"},
    )
    assert put.status_code in (400, 401, 403)
    assert avatar(api, owner, png()).status_code == 204  # still the owner's


# --- uploads leave nothing behind -------------------------------------------------------------


def test_temporary_copies_of_uploads_are_removed_whether_the_file_is_accepted_or_not(
    api, make_tree
):
    import tempfile
    from pathlib import Path

    def folders():
        return set(Path(tempfile.gettempdir()).glob("dataanalix-upload-*"))

    tree = make_tree()
    before = folders()
    for content, status in (
        (b"id,name\n1,a\n", 200),
        (b"id,name\n1,a,b,c\n", 422),
        (b"PK\x03\x04junk", 415),
    ):
        response = upload_as(api, tree.user, tree.project["id"], "a.csv", content)
        assert response.status_code == status
    assert folders() - before == set()


def test_made_up_visitors_are_slowed(admin):
    made = [str(uuid4()) for _ in range(70)]
    try:
        for visitor in made:
            admin.run("select public.site_ping(cast(:v as uuid))", v=visitor)
        kept = admin.run(
            "select count(*) from public.site_visits where visitor = any(cast(:v as uuid[]))",
            v=made,
        )[0][0]
        assert 0 < kept <= 60
    finally:
        admin.run("delete from public.site_visits where visitor = any(cast(:v as uuid[]))", v=made)
