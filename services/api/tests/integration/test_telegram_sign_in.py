"""Signing in with a code from the bot: the codes in the real local database, the bot in both of
its ways of getting messages, and the routes around them.

The real Telegram is never called: a stand-in on this machine answers in its place.
"""

import asyncio
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from fake_telegram_server import TOKEN, FakeTelegram
from fastapi.testclient import TestClient
from helpers import API_DB_URL, make_settings
from pg8000.native import Connection
from test_isolation import acting_as, error_code

from app.auth.codes import (
    CODE_SECONDS,
    MAX_WRONG,
    TICKET_SECONDS,
    Person,
    SignInCodes,
    fingerprint,
)
from app.db.database import Database, connection_arguments
from app.errors import CodeRejected
from app.main import create_app
from app.routes.telegram import CLIENT_ID

pytestmark = pytest.mark.integration

LOGIN_SECRET = "a-secret-only-supabase-and-the-api-know"
ALI = Person(7001, "Ali Valiyev", "ali")
V1 = "/api/v1/auth/telegram"
HOOK = "https://site.example/auth/telegram/updates"
SIGNED = "X-Telegram-Bot-Api-Secret-Token"


@pytest.fixture
def secret():
    """Of one browser. A new one for each test: the database outlives them."""
    return token_urlsafe(32)


# --- codes ------------------------------------------------------------------------------------


@pytest.fixture
def codes(admin):
    database = Database(API_DB_URL, max_size=8)
    yield SignInCodes(database)
    database.close()


@pytest.fixture
def wait(admin):
    """Lets time pass for what a browser's secret, or a ticket, stands for."""

    def by(value: str, seconds: float) -> None:
        admin.run(
            "update private.sign_in_codes set expires_at = expires_at - :s * interval '1 second'"
            " where key = :k",
            s=seconds,
            k=fingerprint(value),
        )

    return by


def refusal(codes, secret, digits) -> str:
    with pytest.raises(CodeRejected) as refused:
        codes.check(secret, digits)
    return refused.value.code


def other_than(digits: str) -> str:
    return f"{(int(digits) + 1) % 10**6:06}"


def test_a_code_signs_in_the_person_who_got_it_once(codes, secret):
    digits = codes.make(fingerprint(secret), ALI)
    assert re.fullmatch(r"\d{6}", digits)

    grant = codes.check(secret, digits)

    assert codes.redeem("grant", grant) == ALI
    assert codes.redeem("grant", grant) is None
    assert refusal(codes, secret, digits) == "code_expired"


def test_a_code_is_useless_in_another_browser(codes, secret):
    digits = codes.make(fingerprint(secret), ALI)

    assert refusal(codes, token_urlsafe(32), digits) == "code_expired"
    # Nor does what the link shows help: it is not the secret.
    assert refusal(codes, fingerprint(secret), digits) == "code_expired"
    assert codes.check(secret, digits)


def test_a_code_cannot_be_guessed(codes, secret):
    digits = codes.make(fingerprint(secret), ALI)
    wrong = [refusal(codes, secret, other_than(digits)) for _ in range(MAX_WRONG)]

    assert wrong == ["code_wrong"] * (MAX_WRONG - 1) + ["code_expired"]
    assert refusal(codes, secret, digits) == "code_expired"  # the right one comes too late


def test_guessing_from_many_places_at_once_gives_no_more_attempts(codes, secret):
    digits = codes.make(fingerprint(secret), ALI)
    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(lambda _: refusal(codes, secret, other_than(digits)), range(40)))
    assert answers.count("code_wrong") == MAX_WRONG - 1


def test_a_code_typed_twice_at_once_signs_in_once(codes, secret):
    digits = codes.make(fingerprint(secret), ALI)

    def attempt(_):
        try:
            return codes.check(secret, digits)
        except CodeRejected:
            return None

    with ThreadPoolExecutor(8) as pool:
        grants = [grant for grant in pool.map(attempt, range(8)) if grant]
    assert len(grants) == 1
    with ThreadPoolExecutor(8) as pool:
        people = list(pool.map(lambda _: codes.redeem("grant", grants[0]), range(8)))
    assert people.count(ALI) == 1 and people.count(None) == 7


def test_a_code_and_a_ticket_last_only_so_long(codes, secret, wait):
    digits = codes.make(fingerprint(secret), ALI)
    wait(secret, CODE_SECONDS - 5)
    grant = codes.check(secret, digits)
    wait(grant, TICKET_SECONDS)
    assert codes.redeem("grant", grant) is None

    digits = codes.make(fingerprint(secret), ALI)
    wait(secret, CODE_SECONDS)
    assert refusal(codes, secret, digits) == "code_expired"


def test_pressing_start_again_replaces_the_code(codes, secret):
    first = codes.make(fingerprint(secret), ALI)
    second = codes.make(fingerprint(secret), ALI)
    while second == first:  # one time in a million
        second = codes.make(fingerprint(secret), ALI)

    assert refusal(codes, secret, first) == "code_wrong"
    assert codes.check(secret, second)


def test_a_grant_is_not_an_access_token(codes):
    grant = codes.issue("grant", ALI)
    assert codes.redeem("access", grant) is None
    assert codes.redeem("grant", grant) == ALI


def test_every_process_of_the_api_knows_every_code(codes, secret, admin):
    others = Database(API_DB_URL), Database(API_DB_URL)
    try:
        digits = codes.make(fingerprint(secret), ALI)
        grant = SignInCodes(others[0]).check(secret, digits)
        assert SignInCodes(others[1]).redeem("grant", grant) == ALI
    finally:
        for database in others:
            database.close()


@pytest.fixture
def kept(admin):
    """How many of these secrets and tickets the database still knows."""

    def count(*values: str) -> int:
        query = "select count(*) from private.sign_in_codes where key = any(:k)"
        return admin.run(query, k=[fingerprint(value) for value in values])[0][0]

    return count


def test_what_expired_does_not_pile_up(codes, secret, wait, kept):
    codes.make(fingerprint(secret), ALI)
    grant = codes.issue("grant", ALI)
    assert kept(secret, grant) == 2
    wait(secret, CODE_SECONDS)
    wait(grant, TICKET_SECONDS)
    codes.make(fingerprint(token_urlsafe(32)), ALI)
    assert kept(secret, grant) == 0


def test_a_scheduler_lets_expired_codes_go_on_days_without_a_sign_in(codes, secret, wait, kept):
    codes.make(fingerprint(secret), ALI)
    wait(secret, CODE_SECONDS)
    settings = make_settings(database_url=API_DB_URL, cron_secret="known-to-the-scheduler")
    with TestClient(create_app(settings)) as client:
        for proof in ({}, {"Authorization": "Bearer something-else"}):
            answer = client.post("/api/v1/upkeep", headers=proof)
            assert (answer.status_code, kept(secret)) == (401, 1)
        proof = {"Authorization": "Bearer known-to-the-scheduler"}
        assert client.post("/api/v1/upkeep", headers=proof).status_code == 200
    assert kept(secret) == 0


def test_without_a_scheduler_there_is_no_address_for_one():
    with TestClient(create_app(make_settings(database_url=API_DB_URL))) as client:
        proof = {"Authorization": "Bearer None"}
        assert client.post("/api/v1/upkeep", headers=proof).status_code == 404


def test_the_database_holds_nothing_that_signs_in_by_itself(codes, secret, admin):
    codes.make(fingerprint(secret), ALI)
    grant = codes.issue("grant", ALI)
    rows = str(admin.run("select * from private.sign_in_codes"))
    assert fingerprint(secret) in rows and fingerprint(grant) in rows
    assert secret not in rows and grant not in rows


def test_only_the_api_itself_can_read_the_codes(admin):
    codes, invites = "select * from private.sign_in_codes", "select * from private.beta_invites"
    for role in ("anon", "authenticated", "service_role"):
        with acting_as(admin, str(uuid4()), role=role):
            assert error_code(admin, codes) == "42501", role
    connection = Connection(**connection_arguments(API_DB_URL))
    try:
        connection.run(codes)
        assert error_code(connection, invites) == "42501"  # and it can read nothing else there
        for role in ("authenticated", "dataanalix_writer"):  # what it works as for users
            connection.run(f"set role {role}")
            assert error_code(connection, codes) == "42501", role
    finally:
        connection.close()


# --- the bot and the routes, over HTTP ----------------------------------------------------------


@pytest.fixture
def telegram():
    with FakeTelegram() as fake:
        yield fake


def bot_settings(telegram, **more):
    return make_settings(
        **{
            "database_url": API_DB_URL,
            "telegram_bot_token": TOKEN,
            "telegram_login_secret": LOGIN_SECRET,
            "telegram_api_url": telegram.url,
        }
        | more
    )


@pytest.fixture(params=["it asks for messages", "they are brought"])
def api(request, admin, telegram):
    """The API with either way of getting messages."""
    hook = HOOK if request.param == "they are brought" else None
    with TestClient(create_app(bot_settings(telegram, telegram_webhook_url=hook))) as client:

        def bring(update):
            headers = {SIGNED: telegram.webhook["secret_token"]}
            answer = client.post(f"{V1}/updates", json=update, headers=headers)
            assert answer.status_code == 200, answer.text
            return answer.json()

        telegram.bring = bring
        until(lambda: client.post(f"{V1}/start", json=browser("x" * 43)).status_code == 200)
        yield client


def until(done, seconds=5.0):
    end = time.monotonic() + seconds
    while not done():
        assert time.monotonic() < end, "it did not happen in time"
        time.sleep(0.02)


def browser(secret, locale="uz") -> dict:
    return {"secret": secret, "locale": locale}


def press_start(api, telegram, secret, locale="uz", **sender) -> str | None:
    link = api.post(f"{V1}/start", json=browser(secret, locale)).json()["link"]
    return telegram.press(f"/start {link.split('?start=')[1]}", **sender)


def digits_in(text: str) -> str:
    return re.search(r"<code>(\d{6})</code>", text)[1]


def test_the_whole_way_from_the_link_to_the_person(api, telegram, secret):
    started = api.post(f"{V1}/start", json=browser(secret)).json()
    assert started["bot"] == "standin_bot"
    assert re.fullmatch(r"https://t\.me/standin_bot\?start=uz-[\w-]{43}", started["link"])
    assert secret not in started["link"]

    text = press_start(
        api, telegram, secret, last_name="Valiyev", username="Ali_V", language_code="ru"
    )
    assert "Kirish kodingiz" in text and "hech kimga bermang" in text  # the page was in Uzbek
    body = {"secret": secret, "code": digits_in(text)}
    grant = api.post(f"{V1}/code", json=body).json()["grant"]

    # What Supabase Auth does with it.
    answer = api.post(
        f"{V1}/token",
        data={"grant_type": "authorization_code", "code": grant, "redirect_uri": "http://x"},
        auth=(CLIENT_ID, LOGIN_SECRET),
    )
    assert answer.status_code == 200 and answer.json()["token_type"] == "Bearer"
    bearer = {"Authorization": f"Bearer {answer.json()['access_token']}"}
    said = api.get(f"{V1}/userinfo", headers=bearer)
    assert said.json() == {
        "sub": "7001",
        "name": "Ali Valiyev",
        "preferred_username": "Ali_V",
    }
    assert api.get(f"{V1}/userinfo", headers=bearer).status_code == 401  # once


@pytest.mark.parametrize(
    ("locale", "words"),
    [("uz", "Kirish kodingiz"), ("ru", "Код для входа"), ("en", "Your sign-in code")],
)
def test_the_code_is_told_in_the_language_of_the_page(api, telegram, secret, locale, words):
    text = press_start(api, telegram, secret, locale=locale, language_code="de")
    assert words in text and digits_in(text)


def test_wrong_and_old_codes_are_explained(api, telegram, secret):
    digits = digits_in(press_start(api, telegram, secret, locale="en"))
    wrong = api.post(f"{V1}/code", json={"secret": secret, "code": other_than(digits)})
    never = api.post(f"{V1}/code", json={"secret": token_urlsafe(32), "code": digits})
    assert (wrong.status_code, wrong.json()["error"]["code"]) == (422, "code_wrong")
    assert (never.status_code, never.json()["error"]["code"]) == (409, "code_expired")
    for body in ({"code": digits}, {"secret": "short", "code": digits}, {"secret": secret}):
        assert api.post(f"{V1}/code", json=body).status_code == 422


def test_only_supabase_can_ask_who_signed_in(api, telegram, secret):
    digits = digits_in(press_start(api, telegram, secret))
    grant = api.post(f"{V1}/code", json={"secret": secret, "code": digits}).json()["grant"]
    form = {"code": grant}
    for auth in (None, (CLIENT_ID, "guess"), ("someone", LOGIN_SECRET), (CLIENT_ID, "ü")):
        assert api.post(f"{V1}/token", data=form, auth=auth).status_code == 401
    # A stranger's attempts did not use the grant up.
    known = (CLIENT_ID, LOGIN_SECRET)
    assert api.post(f"{V1}/token", data=form, auth=known).status_code == 200
    assert api.post(f"{V1}/token", data=form, auth=known).status_code == 401
    assert api.post(f"{V1}/token", data={}, auth=known).status_code == 401
    assert api.get(f"{V1}/userinfo").status_code == 401
    for path in ("/token", "/userinfo", "/updates"):
        assert f"{V1}{path}" not in api.get("/openapi.json").json()["paths"]


def test_other_messages_get_help_in_the_language_of_the_person(api, telegram):
    assert "login page" in telegram.press("/start")
    assert "login page" in telegram.press("/start uz-short", id=7002)
    assert "kirish sahifasida" in telegram.press("salom", id=7003, language_code="uz")
    assert "странице входа" in telegram.press("привет", id=7004, language_code="ru-RU")
    assert "login page" in telegram.press("hallo", id=7005, language_code="de")


def test_groups_bots_and_floods_get_no_answer(api, telegram):
    assert telegram.press("/start", chat="group", wait=0.5) is None
    assert telegram.press("/start", id=7004, is_bot=True, wait=0.5) is None
    answers = [telegram.press("/start", id=7005, wait=0.5) for _ in range(7)]
    assert [bool(text) for text in answers] == [True] * 5 + [False] * 2
    assert telegram.press("/start", id=7006)  # others still get theirs


# --- messages brought by Telegram ---------------------------------------------------------------


@pytest.fixture
def hosted(admin, telegram):
    with TestClient(create_app(bot_settings(telegram, telegram_webhook_url=HOOK))) as client:
        yield client


def update(secret) -> dict:
    sender = {"id": 7001, "is_bot": False, "first_name": "Ali"}
    text = f"/start en-{fingerprint(secret)}"
    message = {"chat": {"id": 7001, "type": "private"}, "from": sender, "text": text}
    return {"update_id": 1, "message": message}


def test_telegram_learns_the_address_from_the_first_visitor(hosted, telegram, secret):
    assert telegram.calls == []  # nothing happens until somebody comes
    for _ in range(3):
        assert hosted.post(f"{V1}/start", json=browser(secret)).status_code == 200

    assert telegram.calls == ["getMe", "setWebhook"]
    said = telegram.webhook
    assert (said["url"], said["allowed_updates"]) == (HOOK, ["message"])
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,256}", said["secret_token"])  # as Telegram demands
    assert TOKEN not in said["secret_token"]


def test_only_telegram_can_bring_a_message(hosted, telegram, secret, admin):
    hosted.post(f"{V1}/start", json=browser(secret))
    right = telegram.webhook["secret_token"]
    for headers in ({}, {SIGNED: ""}, {SIGNED: "guess"}, {SIGNED: right[:-1]}, {SIGNED: b"\xfc"}):
        answer = hosted.post(f"{V1}/updates", json=update(secret), headers=headers)
        assert answer.status_code == 401
    made = "select count(*) from private.sign_in_codes where key = :k"
    assert admin.run(made, k=fingerprint(secret)) == [[0]]

    answer = hosted.post(f"{V1}/updates", json=update(secret), headers={SIGNED: right}).json()
    assert (answer["method"], answer["chat_id"], answer["parse_mode"]) == (
        "sendMessage",
        7001,
        "HTML",
    )
    assert digits_in(answer["text"])


def test_a_message_can_come_before_any_visitor(hosted, telegram, secret):
    """Telegram may wake a new process of the API that has not spoken to it yet."""
    right = hosted.app.state.telegram.webhook_secret
    answer = hosted.post(f"{V1}/updates", json=update(secret), headers={SIGNED: right})
    assert digits_in(answer.json()["text"]) and telegram.calls == []


def test_messages_that_need_no_answer(hosted):
    headers = {SIGNED: hosted.app.state.telegram.webhook_secret}
    for body in ({"update_id": 1}, {"update_id": 2, "edited_message": {}}, {}):
        answer = hosted.post(f"{V1}/updates", json=body, headers=headers)
        assert (answer.status_code, answer.json()) == (200, {})


def test_a_visitor_is_told_when_telegram_refuses_the_address(hosted, telegram, secret, caplog):
    telegram.failure = {"ok": False, "error_code": 400, "description": "Bad Request: bad webhook"}
    assert hosted.post(f"{V1}/start", json=browser(secret)).status_code == 503
    assert "bad webhook" in caplog.text and TOKEN not in caplog.text
    telegram.failure = None
    assert hosted.post(f"{V1}/start", json=browser(secret)).status_code == 200


def test_a_bot_that_asks_accepts_no_visitors_messages(admin, telegram, secret):
    with TestClient(create_app(bot_settings(telegram))) as client:
        headers = {SIGNED: client.app.state.telegram.webhook_secret}
        answer = client.post(f"{V1}/updates", json=update(secret), headers=headers)
    assert answer.status_code == 404


# --- messages asked for ---------------------------------------------------------------------------


@pytest.fixture
def at_home(admin, telegram):
    with TestClient(create_app(bot_settings(telegram))) as client:
        until(lambda: client.post(f"{V1}/start", json=browser("x" * 43)).status_code == 200)
        yield client


@pytest.fixture
def pauses(monkeypatch):
    sleep, asked = asyncio.sleep, []

    async def short_pause(seconds):
        asked.append(seconds)
        await sleep(0.01)

    monkeypatch.setattr("app.auth.telegram.asyncio.sleep", short_pause)
    return asked


def test_the_bot_comes_back_after_a_break(at_home, telegram, secret, pauses):
    telegram.failure = {"ok": False, "error_code": 502, "description": "Bad Gateway"}
    until(lambda: at_home.post(f"{V1}/start", json=browser(secret)).status_code == 503)
    telegram.failure = None
    until(lambda: at_home.post(f"{V1}/start", json=browser(secret)).status_code == 200)
    assert pauses[:3] == [2, 4, 8] and max(pauses) <= 60
    assert digits_in(press_start(at_home, telegram, secret))


def test_a_bot_whose_messages_go_to_another_site_is_not_offered(
    at_home, telegram, secret, pauses, caplog
):
    """The same token at home and on a hosted site: codes asked for here would come from there."""
    caplog.set_level(logging.WARNING)
    telegram.webhook = {"url": "https://other.example/", "secret_token": "x"}
    until(lambda: at_home.post(f"{V1}/start", json=browser(secret)).status_code == 503)
    until(lambda: len(pauses) > 10)
    for _ in range(20):  # and it stays so, although the bot itself answers
        assert at_home.post(f"{V1}/start", json=browser(secret)).status_code == 503
    assert "webhook is active" in caplog.text
    assert "deleteWebhook" not in telegram.calls
