from uuid import uuid4

import httpx2
import pytest
from helpers import SUPABASE_URL

pytestmark = pytest.mark.integration


def test_profile_is_filled_from_what_the_provider_says(api, make_user):
    user = make_user(data={"full_name": "  Aziza Karimova  ", "locale": "en"})

    profile = api.get("/api/v1/me", headers=user.headers).json()

    assert profile["id"] == user.id
    assert profile["email"] == user.email
    assert (profile["full_name"], profile["locale"]) == ("Aziza Karimova", "en")
    assert profile["created_at"]


@pytest.mark.parametrize(
    "metadata, expected",
    [
        ({}, (None, "en")),
        ({"full_name": "   ", "locale": "fr"}, (None, "en")),
        ({"full_name": "x" * 500, "locale": ["en"]}, ("x" * 120, "en")),
        ({"name": "Ali Valiyev"}, ("Ali Valiyev", "en")),  # Telegram has only this one
        ({"full_name": " ", "name": "Ali"}, ("Ali", "en")),
    ],
)
def test_odd_provider_data_never_blocks_the_account(api, make_user, metadata, expected):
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


@pytest.mark.parametrize("locale", ["en", "uz", "ru"])
def test_every_language_of_the_site_can_be_chosen(api, make_user, locale):
    user = make_user(data={"locale": locale})
    assert api.get("/api/v1/me", headers=user.headers).json()["locale"] == locale
    for chosen in ("en", locale):
        saved = api.patch("/api/v1/me", json={"locale": chosen}, headers=user.headers)
        assert (saved.status_code, saved.json()["locale"]) == (200, chosen)


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"full_name": None},
        {"full_name": " "},
        {"locale": "fr"},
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


def test_nobody_can_sign_up_or_in_with_an_email_and_password(publishable_key, make_user, admin):
    """Going around the web app, straight to Supabase, as the publishable key allows."""
    stranger = f"test-{uuid4().hex}@example.test"
    for path, body in (
        ("signup", {"email": stranger, "password": uuid4().hex}),
        ("token?grant_type=password", {"email": make_user().email, "password": uuid4().hex}),
        ("otp", {"email": stranger, "create_user": True}),
    ):
        response = httpx2.post(
            f"{SUPABASE_URL}/auth/v1/{path}", headers={"apikey": publishable_key}, json=body
        )
        assert response.json()["error_code"] == "email_provider_disabled", path
    assert admin.run("select count(*) from auth.users where email = :e", e=stranger) == [[0]]
