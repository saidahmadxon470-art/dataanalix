# ruff: noqa: F811
"""User settings against the real local stack: preferences, avatar, events, account deletion."""

import hashlib
import struct
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import httpx2
import pytest
from helpers import SUPABASE_URL, sign_in
from pg8000.exceptions import DatabaseError
from test_preview_api import api, cache_dir, preview, upload  # noqa: F401  (fixtures)
from test_reports_api import DATA as SHOP_DATA
from test_reports_api import made

from app.errors import sqlstate
from app.models import Principal
from app.uploads.storage import Storage, StorageError

pytestmark = pytest.mark.integration
ME = "/api/v1/me"


def png(size: int = 0) -> bytes:
    """A real 1x1 PNG, padded with a comment chunk to reach `size` bytes if asked."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    image = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00"))
    )
    padding = max(0, size - len(image) - 26)
    if padding:
        image += chunk(b"tEXt", b"k\x00" + b"x" * padding)
    return image + chunk(b"IEND", b"")


def avatar(api, user, data, content_type="image/png"):
    return api.put(
        f"{ME}/avatar", content=data, headers=user.headers | {"Content-Type": content_type}
    )


def me(api, user):
    response = api.get(ME, headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()


def data_api(user, method, table, **kwargs):
    headers = kwargs.pop("headers", user.data_api_headers)
    return httpx2.request(method, f"{SUPABASE_URL}/rest/v1/{table}", headers=headers, **kwargs)


# --- profile and preferences -----------------------------------------------------------------


def test_defaults_are_system_theme_and_only_the_usage_notice_on(api, make_user):
    profile = me(api, make_user())
    assert profile["theme"] == "system"
    assert (profile["notify_product"], profile["notify_usage"]) == (False, True)
    assert (profile["has_avatar"], profile["avatar_version"]) == (False, None)


def test_the_profile_never_carries_secrets(api, make_user):
    profile = me(api, make_user())
    assert set(profile) == {
        "id", "email", "full_name", "locale", "theme", "notify_product", "notify_usage",
        "has_avatar", "avatar_version", "created_at", "updated_at",
    }  # fmt: skip


def test_preferences_are_saved_and_read_back_from_another_session(api, make_user, keys):
    user = make_user()
    saved = api.patch(
        ME,
        json={"theme": "dark", "locale": "uz", "notify_product": True, "notify_usage": False},
        headers=user.headers,
    )
    assert saved.status_code == 200
    # A second device is just another token for the same account: it reads the same row.
    headers = {"Authorization": f"Bearer {sign_in(keys, user.email)['access_token']}"}
    profile = api.get(ME, headers=headers).json()
    assert (profile["theme"], profile["locale"]) == ("dark", "uz")
    assert (profile["notify_product"], profile["notify_usage"]) == (True, False)


def test_a_name_with_spaces_is_trimmed_and_other_fields_stay(api, make_user):
    user = make_user(data={"full_name": "Aziza"})
    api.patch(ME, json={"theme": "light"}, headers=user.headers)
    updated = api.patch(ME, json={"full_name": "  Aziza K.  "}, headers=user.headers).json()
    assert (updated["full_name"], updated["theme"]) == ("Aziza K.", "light")


@pytest.mark.parametrize(
    "body",
    [
        {"theme": "blue"},
        {"theme": None},
        {"notify_product": "yes"},
        {"notify_usage": 1},
        {"notify_usage": None},
        {"locale": "de"},
        {"full_name": "x" * 121},
        {"avatar_updated_at": "2026-01-01T00:00:00Z"},
        {"has_avatar": True},
        {"email": "new@example.test"},
    ],
)
def test_invalid_or_forbidden_changes_are_refused_and_change_nothing(api, make_user, body):
    user = make_user()
    before = me(api, user)
    assert api.patch(ME, json=body, headers=user.headers).status_code == 422
    assert me(api, user) == before


def test_nobody_changes_another_users_settings(api, make_user):
    alice, bob = make_user(), make_user()
    api.patch(ME, json={"theme": "dark"}, headers=alice.headers)
    api.patch(ME, json={"theme": "light", "notify_product": True}, headers=bob.headers)
    assert me(api, alice)["theme"] == "dark" and me(api, alice)["notify_product"] is False
    # And not through the Data API either.
    patched = data_api(
        bob,
        "PATCH",
        "profiles",
        params={"id": f"eq.{alice.id}"},
        json={"theme": "light"},
        headers=bob.data_api_headers | {"Prefer": "return=representation"},
    )
    assert patched.json() == []
    assert me(api, alice)["theme"] == "dark"


def test_the_database_itself_refuses_a_bad_theme(api, make_user):
    user = make_user()
    response = data_api(
        user, "PATCH", "profiles", params={"id": f"eq.{user.id}"}, json={"theme": "neon"}
    )
    assert response.status_code >= 400
    assert me(api, user)["theme"] == "system"
    ok = data_api(
        user,
        "PATCH",
        "profiles",
        params={"id": f"eq.{user.id}"},
        json={"theme": "dark"},
        headers=user.data_api_headers | {"Prefer": "return=representation"},
    )
    assert ok.status_code == 200 and me(api, user)["theme"] == "dark"


def test_the_signed_out_cannot_reach_settings(api):
    assert api.get(ME).status_code == 401
    assert api.patch(ME, json={"theme": "dark"}).status_code == 401
    assert api.put(f"{ME}/avatar", content=png()).status_code == 401
    assert api.post(f"{ME}/deletion", json={"confirmation": "a@b.c"}).status_code == 401


# --- avatar ----------------------------------------------------------------------------------


def test_an_avatar_is_stored_shown_replaced_and_removed(api, admin, make_user):
    user = make_user()
    first = png()
    assert avatar(api, user, first).status_code == 204
    profile = me(api, user)
    assert profile["has_avatar"] is True and profile["avatar_version"]
    shown = api.get(f"{ME}/avatar", headers=user.headers)
    assert shown.status_code == 200 and shown.content == first
    assert shown.headers["content-type"] == "image/png"
    assert shown.headers["x-content-type-options"] == "nosniff"

    second = png(size=2048)
    assert avatar(api, user, second).status_code == 204
    assert api.get(f"{ME}/avatar", headers=user.headers).content == second
    assert me(api, user)["avatar_version"] != profile["avatar_version"]

    assert api.delete(f"{ME}/avatar", headers=user.headers).status_code == 204
    assert me(api, user)["has_avatar"] is False
    assert api.get(f"{ME}/avatar", headers=user.headers).status_code == 404
    left = admin.run(
        "select count(*) from storage.objects where bucket_id = 'avatars' and name like :p",
        p=f"{user.id}/%",
    )[0][0]
    assert left == 0


@pytest.mark.parametrize(
    ("data", "declared", "status", "code"),
    [
        (b"", "image/png", 422, "avatar_empty"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "image/svg+xml", 415, "avatar_type"),
        (b"<html><script>alert(1)</script></html>", "image/png", 415, "avatar_type"),
        (b"GIF89a" + b"\x00" * 20, "image/gif", 415, "avatar_type"),
        (png(), "image/jpeg", 415, "avatar_type"),  # says JPEG, is PNG
        (png(size=1024 * 1024 + 1), "image/png", 413, "avatar_too_large"),
    ],
)
def test_bad_pictures_are_refused_and_nothing_is_stored(
    api, admin, make_user, data, declared, status, code
):
    user = make_user()
    response = avatar(api, user, data, declared)
    assert response.status_code == status and response.json()["error"]["code"] == code
    assert me(api, user)["has_avatar"] is False
    assert (
        admin.run(
            "select count(*) from storage.objects where bucket_id = 'avatars' and name like :p",
            p=f"{user.id}/%",
        )[0][0]
        == 0
    )


def test_a_picture_at_exactly_one_megabyte_is_accepted(api, make_user):
    user = make_user()
    assert avatar(api, user, png(size=1024 * 1024)).status_code == 204


def test_avatars_are_private_to_their_owner(api, make_user, publishable_key):
    alice, bob = make_user(), make_user()
    avatar(api, alice, png())
    assert api.get(f"{ME}/avatar", headers=bob.headers).status_code == 404
    # Bob's token cannot read, overwrite or delete Alice's file in storage itself.
    base = f"{SUPABASE_URL}/storage/v1/object"
    headers = bob.data_api_headers
    assert httpx2.get(
        f"{base}/authenticated/avatars/{alice.id}/avatar", headers=headers
    ).status_code in (
        400,
        404,
    )
    write = httpx2.post(
        f"{base}/avatars/{alice.id}/avatar",
        headers=headers | {"Content-Type": "image/png", "x-upsert": "true"},
        content=png(),
    )
    assert write.status_code >= 400
    removed = httpx2.request(
        "DELETE", f"{base}/avatars", headers=headers, json={"prefixes": [f"{alice.id}/avatar"]}
    )
    assert removed.json() == [] or removed.status_code >= 400
    assert api.get(f"{ME}/avatar", headers=alice.headers).status_code == 200
    # An avatar cannot be stored under any other name, even in one's own folder.
    side = httpx2.post(
        f"{base}/avatars/{bob.id}/other.png",
        headers=headers | {"Content-Type": "image/png"},
        content=png(),
    )
    assert side.status_code >= 400


# --- security events -------------------------------------------------------------------------


def test_only_the_web_event_can_be_recorded_and_each_user_sees_their_own(api, make_user):
    alice, bob = make_user(), make_user()
    sent = api.post(
        f"{ME}/events", json={"event": "other_sessions_signed_out"}, headers=alice.headers
    )
    assert sent.status_code == 204
    for forged in ("account_deleted", "avatar_changed", "password_change_requested", "anything"):
        response = api.post(f"{ME}/events", json={"event": forged}, headers=alice.headers)
        assert response.status_code == 422
    mine = api.get(f"{ME}/events", headers=alice.headers).json()
    assert [e["event"] for e in mine] == ["other_sessions_signed_out"]
    assert api.get(f"{ME}/events", headers=bob.headers).json() == []


def test_avatar_changes_leave_events(api, make_user):
    user = make_user()
    avatar(api, user, png())
    api.delete(f"{ME}/avatar", headers=user.headers)
    events = [e["event"] for e in api.get(f"{ME}/events", headers=user.headers).json()]
    assert events == ["avatar_removed", "avatar_changed"]


def test_events_cannot_be_written_or_changed_from_the_data_api(api, make_user):
    alice, bob = make_user(), make_user()
    api.post(f"{ME}/events", json={"event": "other_sessions_signed_out"}, headers=alice.headers)
    forged = {"user_id": alice.id, "user_ref": "x", "event": "account_deleted"}
    assert data_api(bob, "POST", "account_events", json=forged).status_code in (401, 403)
    assert data_api(alice, "DELETE", "account_events").status_code in (400, 401, 403, 404)
    assert data_api(
        alice, "PATCH", "account_events", json={"event": "avatar_removed"}
    ).status_code in (400, 401, 403, 404)
    rows = data_api(alice, "GET", "account_events").json()
    assert [r["event"] for r in rows] == ["other_sessions_signed_out"]  # nothing was changed
    assert data_api(bob, "GET", "account_events").json() == []
    for function, payload in (
        ("record_account_event", {"p_event": "account_deleted"}),
        ("delete_my_account", {}),
    ):
        assert data_api(bob, "POST", f"rpc/{function}", json=payload).status_code in (401, 403, 404)


# --- account deletion ------------------------------------------------------------------------


def stored(admin, user_id):
    return {
        bucket: admin.run(
            "select count(*) from storage.objects where bucket_id = :b and name like :p",
            b=bucket,
            p=f"{user_id}/%",
        )[0][0]
        for bucket in ("datasets", "reports", "avatars")
    }


def full_account(api, make_tree):
    """A user with a project, an uploaded file, a report, a picture, usage and a conversation."""
    tree = make_tree()
    dataset = upload(api, tree, SHOP_DATA, name="shop.csv")
    preview(api, tree.user, dataset["id"])
    made(api, tree, dataset["id"])
    assert avatar(api, tree.user, png()).status_code == 204
    return tree, dataset


def test_deleting_an_account_removes_every_row_and_file_it_owned(api, admin, make_tree):
    tree, other = full_account(api, make_tree)[0], make_tree()
    survivor = upload(api, other, SHOP_DATA, name="keep.csv")
    user = tree.user
    before = stored(admin, user.id)
    assert before["datasets"] >= 1 and before["reports"] >= 1 and before["avatars"] == 1

    response = api.post(f"{ME}/deletion", json={"confirmation": user.email}, headers=user.headers)
    assert response.status_code == 204, response.text

    assert stored(admin, user.id) == {"datasets": 0, "reports": 0, "avatars": 0}
    for table, column in (
        ("auth.users", "id"),
        ("public.profiles", "id"),
        ("public.workspaces", "owner_id"),
        ("public.datasets", "owner_id"),
        ("public.reports", "owner_id"),
        ("public.usage_events", "user_id"),
        ("public.file_deletions", "owner_id"),
    ):
        count = admin.run(f"select count(*) from {table} where {column} = :u", u=user.id)[0][0]
        assert count == 0, table
    projects = admin.run(
        "select count(*) from public.projects where workspace_id = :w", w=tree.workspace["id"]
    )[0][0]
    assert projects == 0
    # The deletion is on record, without naming anyone.
    ref = hashlib.sha256(user.id.encode()).hexdigest()
    rows = admin.run("select user_id, event from public.account_events where user_ref = :r", r=ref)
    assert all(owner is None for owner, _ in rows)  # no longer tied to anyone
    assert [event for _, event in rows][-1:] == ["account_deleted"] or "account_deleted" in {
        event for _, event in rows
    }
    # The old token does not work any more.
    assert api.get(ME, headers=user.headers).status_code in (401, 404)
    # Someone else's data is untouched.
    assert (
        api.get(f"/api/v1/datasets/{survivor['id']}", headers=other.user.headers).status_code == 200
    )
    assert stored(admin, other.user.id)["datasets"] == 1


def test_the_confirmation_must_be_the_accounts_own_email(api, admin, make_tree):
    tree, _ = full_account(api, make_tree)
    user = tree.user
    for typed in ("", "someone@example.test", user.email + "x", "DELETE"):
        response = api.post(f"{ME}/deletion", json={"confirmation": typed}, headers=user.headers)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "confirm_mismatch"
    assert me(api, user)["id"] == user.id
    assert stored(admin, user.id)["datasets"] >= 1
    # Case does not matter, as with sign-in.
    ok = api.post(
        f"{ME}/deletion", json={"confirmation": f"  {user.email.upper()} "}, headers=user.headers
    )
    assert ok.status_code == 204


def test_an_account_without_an_email_is_deleted_by_typing_the_word(api, admin, make_user):
    user = make_user(telegram=True)
    assert me(api, user)["email"] is None
    for typed in ("", "None", "someone@example.test"):
        refused = api.post(f"{ME}/deletion", json={"confirmation": typed}, headers=user.headers)
        assert refused.json()["error"]["code"] == "confirm_mismatch"
    ok = api.post(f"{ME}/deletion", json={"confirmation": " delete "}, headers=user.headers)
    assert ok.status_code == 204, ok.text
    assert admin.run("select count(*) from auth.users where id = :u", u=user.id) == [[0]]


def test_a_storage_failure_leaves_the_account_so_that_nothing_is_orphaned(
    api, admin, make_tree, monkeypatch
):
    tree, _ = full_account(api, make_tree)
    user = tree.user
    real = Storage.remove

    def broken(self, token, path, bucket="datasets"):
        if bucket != "avatars":
            raise StorageError("storage is down")
        return real(self, token, path, bucket)

    monkeypatch.setattr(Storage, "remove", broken)
    response = api.post(f"{ME}/deletion", json={"confirmation": user.email}, headers=user.headers)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "deletion_incomplete"
    # The account is still there, and the files are still queued for removal.
    assert admin.run("select count(*) from auth.users where id = :u", u=user.id)[0][0] == 1
    queued = admin.run("select count(*) from public.file_deletions where owner_id = :u", u=user.id)
    assert queued[0][0] >= 2
    assert stored(admin, user.id)["datasets"] >= 1

    monkeypatch.undo()
    retry = api.post(f"{ME}/deletion", json={"confirmation": user.email}, headers=user.headers)
    assert retry.status_code == 204, retry.text
    assert stored(admin, user.id) == {"datasets": 0, "reports": 0, "avatars": 0}
    assert admin.run("select count(*) from auth.users where id = :u", u=user.id)[0][0] == 0
    assert (
        admin.run("select count(*) from public.file_deletions where owner_id = :u", u=user.id)[0][0]
        == 0
    )


def test_the_database_function_refuses_while_files_or_workspaces_remain(api, admin, make_user):
    user = make_user()
    database = api.app.state.database
    principal = Principal(user_id=UUID(user.id))
    admin.run(
        "insert into public.file_deletions (storage_path, owner_id, bucket)"
        " values (:p, :u, 'datasets')",
        p=f"{user.id}/x/y/original.csv",
        u=user.id,
    )
    with pytest.raises(DatabaseError) as caught, database.session(principal) as db, db.writer():
        db.one("select public.delete_my_account()")
    assert sqlstate(caught.value) == "DL002"
    admin.run("delete from public.file_deletions where owner_id = :u", u=user.id)
    admin.run("insert into public.workspaces (owner_id, name) values (:u, 'W')", u=user.id)
    with pytest.raises(DatabaseError) as caught, database.session(principal) as db, db.writer():
        db.one("select public.delete_my_account()")
    assert sqlstate(caught.value) == "DL003"
    assert admin.run("select count(*) from auth.users where id = :u", u=user.id)[0][0] == 1


def test_an_account_deleted_in_several_places_at_once_is_deleted_once(api, admin, make_user):
    """Each deletion used to hold on to the user's row before it asked for the whole of it, and
    the database ended some of them with an error, as nobody could go on."""
    user = make_user()
    database, principal = api.app.state.database, Principal(user_id=UUID(user.id))
    waiting = (
        "select count(*) from pg_stat_activity where wait_event_type = 'Lock'"
        " and query like '%delete_my_account%'"
    )

    def delete():
        with database.session(principal) as db, db.writer():
            db.one("select public.delete_my_account()")

    with ThreadPoolExecutor() as places:
        admin.run("begin")
        try:  # nobody can delete it until all of them are waiting for that
            admin.run("select 1 from auth.users where id = :u for no key update", u=user.id)
            deletions = [places.submit(delete) for _ in range(3)]
            for _ in range(200):
                admin.run("select pg_stat_clear_snapshot()")
                if admin.run(waiting)[0][0] == len(deletions):
                    break
                time.sleep(0.05)
            else:
                raise AssertionError("the deletions do not wait")
        finally:
            admin.run("commit")
        for deletion in deletions:
            deletion.result(timeout=15)  # none of them failed
        places.submit(delete).result(timeout=15)  # nor does one that comes too late
    assert admin.run("select count(*) from auth.users where id = :u", u=user.id)[0][0] == 0
    told = admin.run(
        "select count(*) from public.account_events where event = 'account_deleted'"
        " and user_ref = :ref",
        ref=hashlib.sha256(user.id.encode()).hexdigest(),
    )
    assert told[0][0] == 1


def test_one_user_cannot_delete_another_through_the_function(api, admin, make_user):
    alice, bob = make_user(), make_user()
    api.post(f"{ME}/deletion", json={"confirmation": bob.email}, headers=bob.headers)
    assert admin.run("select count(*) from auth.users where id = :u", u=alice.id)[0][0] == 1
    assert me(api, alice)["id"] == alice.id
