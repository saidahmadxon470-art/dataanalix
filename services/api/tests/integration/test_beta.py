"""The limited beta: invitation-only registration with a maximum, and feedback.

These change one row of local settings; it is always put back.
"""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx2
import pytest
from helpers import SUPABASE_URL

FEEDBACK = "/api/v1/feedback"


@pytest.fixture
def beta(admin, keys):
    """Turn invitation-only on; yields helpers to invite and to register, then cleans up."""
    secret = keys["SECRET_KEY"]
    headers = {"apikey": secret, "Authorization": f"Bearer {secret}"}
    invited: list[str] = []
    created: list[str] = []

    class Beta:
        def address(self, invite: bool = True) -> str:
            email = f"test-beta-{uuid4().hex}@example.test"
            if invite:
                admin.run("insert into private.beta_invites (email) values (:e)", e=email)
                invited.append(email)
            return email

        def limit(self, extra: int) -> None:
            """Allow this many accounts on top of those that exist now."""
            admin.run(
                "update private.beta_settings set invite_only = true,"
                " max_users = (select count(*) from auth.users) + :n",
                n=extra,
            )

        def register(self, email: str) -> int:
            response = httpx2.post(
                f"{SUPABASE_URL}/auth/v1/admin/users",
                headers=headers,
                json={"email": email, "password": uuid4().hex, "email_confirm": True},
                timeout=20,
            )
            if response.status_code < 300:
                created.append(response.json()["id"])
            return response.status_code

    before = admin.run("select invite_only, max_users from private.beta_settings")[0]
    try:
        yield Beta()
    finally:
        admin.run(
            "update private.beta_settings set invite_only = :i, max_users = :m",
            i=before[0],
            m=before[1],
        )
        for user_id in created:
            admin.run("delete from auth.users where id = :u", u=user_id)
        for email in invited:
            admin.run("delete from private.beta_invites where email = :e", e=email)


def test_only_an_invited_address_can_register_and_only_up_to_the_maximum(beta):
    beta.limit(1)
    assert beta.register(beta.address(invite=False)) >= 400
    first, second = beta.address(), beta.address()
    assert beta.register(first.upper()) < 300  # the invitation does not depend on capitals
    assert beta.register(second) >= 400  # invited, but the beta is full


def test_simultaneous_registrations_cannot_pass_the_maximum(beta):
    addresses = [beta.address() for _ in range(6)]
    beta.limit(2)
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(beta.register, addresses))
    assert sum(code < 300 for code in codes) == 2


def test_registration_is_open_unless_the_operator_turns_invitations_on(make_user):
    assert make_user().id


def test_the_data_api_cannot_read_invitations_or_settings(make_user):
    user = make_user()
    for table in ("beta_invites", "beta_settings"):
        response = httpx2.get(
            f"{SUPABASE_URL}/rest/v1/{table}", headers=user.data_api_headers, timeout=20
        )
        assert response.status_code == 404, table


def test_feedback_is_saved_for_its_author_only(api, make_user, admin):
    author, other = make_user(), make_user()
    body = {"category": "accuracy", "message": "  The total looks wrong  "}
    response = api.post(FEEDBACK, json=body, headers=author.headers)
    assert response.status_code == 201, response.text
    row = admin.run(
        "select user_id::text, message, may_contact from public.feedback where id = :i",
        i=response.json()["id"],
    )[0]
    assert row == [author.id, "The total looks wrong", False]

    url = f"{SUPABASE_URL}/rest/v1/feedback?select=message"
    assert httpx2.get(url, headers=other.data_api_headers, timeout=20).json() == []
    assert len(httpx2.get(url, headers=author.data_api_headers, timeout=20).json()) == 1

    admin.run("delete from auth.users where id = :u", u=author.id)
    assert admin.run("select count(*) from public.feedback where user_id = :u", u=author.id) == [
        [0]
    ]


def test_feedback_is_validated_and_needs_a_session(api, make_user):
    user = make_user()
    assert api.post(FEEDBACK, json={"category": "other", "message": "x"}).status_code == 401
    for body in (
        {"category": "nonsense", "message": "x"},
        {"category": "other", "message": "   "},
        {"category": "other", "message": "x" * 2001},
        {"category": "other", "message": "x", "user_id": str(uuid4())},
    ):
        assert api.post(FEEDBACK, json=body, headers=user.headers).status_code == 422, body


def test_feedback_has_a_daily_maximum(api, make_user):
    user = make_user()
    body = {"category": "other", "message": "hello"}
    codes = [api.post(FEEDBACK, json=body, headers=user.headers).status_code for _ in range(21)]
    assert codes == [201] * 20 + [429]
