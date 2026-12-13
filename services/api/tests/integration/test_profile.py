import httpx2
import pytest
from helpers import SUPABASE_URL

pytestmark = pytest.mark.integration


def test_profile_is_filled_from_the_sign_up_form(api, make_user):
    user = make_user(data={"full_name": "  Aziza Karimova  ", "locale": "en"})

    profile = api.get("/api/v1/me", headers=user.headers).json()

    assert profile["id"] == user.id
    assert profile["email"] == user.email
    assert (profile["full_name"], profile["locale"]) == ("Aziza Karimova", "en")
    assert profile["created_at"]


@pytest.mark.parametrize(
    "metadata, expected",
    [
        ({}, (None, "uz")),
        ({"full_name": "   ", "locale": "fr"}, (None, "uz")),
        ({"full_name": "x" * 500, "locale": ["en"]}, ("x" * 120, "uz")),
    ],
)
def test_bad_sign_up_metadata_never_blocks_the_account(api, make_user, metadata, expected):
    profile = api.get("/api/v1/me", headers=make_user(data=metadata).headers).json()

    assert (profile["full_name"], profile["locale"]) == expected


def test_user_updates_only_their_own_profile(api, make_user):
    alice = make_user(data={"full_name": "Alice"})
    bob = make_user(data={"full_name": "Bob"})

    updated = api.patch(
        "/api/v1/me", json={"full_name": "Bobur", "locale": "en"}, headers=bob.headers
    )

    assert (updated.json()["full_name"], updated.json()["locale"]) == ("Bobur", "en")
    assert api.get("/api/v1/me", headers=alice.headers).json()["full_name"] == "Alice"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"full_name": None},
        {"full_name": " "},
        {"locale": "ru"},
        {"email": "new@example.test"},
        {"id": "00000000-0000-0000-0000-000000000000", "full_name": "x"},
    ],
)
def test_invalid_profile_update(api, make_user, body):
    response = api.patch("/api/v1/me", json=body, headers=make_user().headers)

    assert response.status_code == 422


def test_data_api_cannot_reach_another_profile(make_user):
    alice = make_user(data={"full_name": "Alice"})
    bob = make_user()
    url = f"{SUPABASE_URL}/rest/v1/profiles"
    target = {"id": f"eq.{alice.id}"}
    headers = bob.data_api_headers | {"Prefer": "return=representation"}

    assert httpx2.get(url, params=target, headers=headers).json() == []
    patched = httpx2.patch(url, params=target, headers=headers, json={"full_name": "x"})
    assert patched.json() == []
    mine = httpx2.get(url, params=target, headers=alice.data_api_headers).json()
    assert mine[0]["full_name"] == "Alice"


def test_unconfirmed_accounts_cannot_sign_in(publishable_key, admin):
    credentials = {"email": "unconfirmed@example.test", "password": "not-confirmed-yet"}
    headers = {"apikey": publishable_key}
    admin.run("delete from auth.users where email = :e", e=credentials["email"])
    try:
        signup = httpx2.post(f"{SUPABASE_URL}/auth/v1/signup", headers=headers, json=credentials)
        assert "access_token" not in signup.json()
        login = httpx2.post(
            f"{SUPABASE_URL}/auth/v1/token?grant_type=password", headers=headers, json=credentials
        )
        assert login.json()["error_code"] == "email_not_confirmed"
    finally:
        admin.run("delete from auth.users where email = :e", e=credentials["email"])
