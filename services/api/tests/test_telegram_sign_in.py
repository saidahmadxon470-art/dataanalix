"""Signing in with a code from the bot: the codes, the bot, and the routes around them.

The real Telegram is never called: a stand-in on this machine answers in its place.
"""

import asyncio
import logging
import re
import time

import pytest
from fake_telegram_server import TOKEN, FakeTelegram
from fastapi.testclient import TestClient
from helpers import make_settings
from pydantic import ValidationError

from app.auth.codes import CODE_SECONDS, MAX_WRONG, TICKET_SECONDS, Person, SignInCodes, start_value
from app.errors import CodeRejected
from app.main import create_app
from app.routes.telegram import CLIENT_ID, draw_qr

SECRET, OTHER = "s" * 43, "o" * 43
LOGIN_SECRET = "a-secret-only-supabase-and-the-api-know"
ALI = Person(7001, "Ali Valiyev", "ali")
V1 = "/api/v1/auth/telegram"


# --- codes ------------------------------------------------------------------------------------


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def codes(clock):
    return SignInCodes(clock)


def refusal(codes, secret, digits) -> str:
    with pytest.raises(CodeRejected) as refused:
        codes.check(secret, digits)
    return refused.value.code


def other_than(digits: str) -> str:
    return f"{(int(digits) + 1) % 10**6:06}"


def test_a_code_signs_in_the_person_who_got_it_once(codes):
    digits = codes.make(start_value(SECRET), ALI)
    assert re.fullmatch(r"\d{6}", digits)

    grant = codes.check(SECRET, digits)

    assert codes.redeem("grant", grant) == ALI
    assert codes.redeem("grant", grant) is None
    assert refusal(codes, SECRET, digits) == "code_expired"


def test_a_code_is_useless_in_another_browser(codes):
    digits = codes.make(start_value(SECRET), ALI)

    assert refusal(codes, OTHER, digits) == "code_expired"
    # Nor does what the link shows help: it is not the secret.
    assert refusal(codes, start_value(SECRET), digits) == "code_expired"
    assert codes.check(SECRET, digits)


def test_a_code_cannot_be_guessed(codes):
    digits = codes.make(start_value(SECRET), ALI)
    wrong = [refusal(codes, SECRET, other_than(digits)) for _ in range(MAX_WRONG)]

    assert wrong == ["code_wrong"] * (MAX_WRONG - 1) + ["code_expired"]
    assert refusal(codes, SECRET, digits) == "code_expired"  # the right one comes too late


def test_a_code_and_a_ticket_last_only_so_long(codes, clock):
    digits = codes.make(start_value(SECRET), ALI)
    clock.now += CODE_SECONDS - 1
    grant = codes.check(SECRET, digits)
    clock.now += TICKET_SECONDS
    assert codes.redeem("grant", grant) is None

    digits = codes.make(start_value(SECRET), ALI)
    clock.now += CODE_SECONDS
    assert refusal(codes, SECRET, digits) == "code_expired"


def test_pressing_start_again_replaces_the_code(codes):
    first = codes.make(start_value(SECRET), ALI)
    second = codes.make(start_value(SECRET), ALI)
    while second == first:  # one time in a million
        second = codes.make(start_value(SECRET), ALI)

    assert refusal(codes, SECRET, first) == "code_wrong"
    assert codes.check(SECRET, second)


def test_a_grant_is_not_an_access_token(codes):
    grant = codes.issue("grant", ALI)
    assert codes.redeem("access", grant) is None
    assert codes.redeem("grant", grant) == ALI


def test_what_expired_does_not_pile_up(codes, clock):
    for number in range(50):
        codes.make(f"start-{number}", ALI)
        codes.issue("grant", ALI)
    clock.now += CODE_SECONDS
    codes.make("last", ALI)
    assert (len(codes._codes), len(codes._tickets)) == (1, 0)


# --- the bot and the routes, over HTTP ----------------------------------------------------------


@pytest.fixture
def telegram():
    with FakeTelegram() as fake:
        yield fake


def settings_for(telegram, token=TOKEN):
    return make_settings(
        telegram_bot_token=token,
        telegram_login_secret=LOGIN_SECRET,
        telegram_api_url=telegram.url,
    )


@pytest.fixture
def api(telegram):
    with TestClient(create_app(settings_for(telegram))) as client:
        until(lambda: client.post(f"{V1}/start", json=browser()).status_code == 200)
        yield client


def until(done, seconds=5.0):
    end = time.monotonic() + seconds
    while not done():
        assert time.monotonic() < end, "it did not happen in time"
        time.sleep(0.02)


def browser(secret=SECRET, locale="uz") -> dict:
    return {"secret": secret, "locale": locale}


def press_start(api, telegram, secret=SECRET, locale="uz", **sender) -> str | None:
    link = api.post(f"{V1}/start", json=browser(secret, locale)).json()["link"]
    return telegram.press(f"/start {link.split('?start=')[1]}", **sender)


def digits_in(text: str) -> str:
    return re.search(r"<code>(\d{6})</code>", text)[1]


def test_the_whole_way_from_the_link_to_the_person(api, telegram):
    started = api.post(f"{V1}/start", json=browser()).json()
    assert started["bot"] == "standin_bot"
    assert re.fullmatch(r"https://t\.me/standin_bot\?start=uz-[\w-]{43}", started["link"])
    assert SECRET not in started["link"]

    text = press_start(api, telegram, last_name="Valiyev", username="Ali_V", language_code="ru")
    assert "Kirish kodingiz" in text and "hech kimga bermang" in text  # the page was in Uzbek
    body = {"secret": SECRET, "code": digits_in(text)}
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


def test_wrong_and_old_codes_are_explained(api, telegram):
    digits = digits_in(press_start(api, telegram, locale="en"))
    wrong = api.post(f"{V1}/code", json={"secret": SECRET, "code": other_than(digits)})
    never = api.post(f"{V1}/code", json={"secret": OTHER, "code": digits})
    assert (wrong.status_code, wrong.json()["error"]["code"]) == (422, "code_wrong")
    assert (never.status_code, never.json()["error"]["code"]) == (409, "code_expired")
    for body in ({"code": digits}, {"secret": "short", "code": digits}, {"secret": SECRET}):
        assert api.post(f"{V1}/code", json=body).status_code == 422


def test_only_supabase_can_ask_who_signed_in(api, telegram):
    digits = digits_in(press_start(api, telegram))
    grant = api.post(f"{V1}/code", json={"secret": SECRET, "code": digits}).json()["grant"]
    form = {"code": grant}
    for auth in (None, (CLIENT_ID, "guess"), ("someone", LOGIN_SECRET), (CLIENT_ID, "ü")):
        assert api.post(f"{V1}/token", data=form, auth=auth).status_code == 401
    # A stranger's attempts did not use the grant up.
    known = (CLIENT_ID, LOGIN_SECRET)
    assert api.post(f"{V1}/token", data=form, auth=known).status_code == 200
    assert api.post(f"{V1}/token", data=form, auth=known).status_code == 401
    assert api.post(f"{V1}/token", data={}, auth=known).status_code == 401
    assert api.get(f"{V1}/userinfo").status_code == 401
    for path in ("/token", "/userinfo"):
        assert f"{V1}{path}" not in api.get("/openapi.json").json()["paths"]


def test_other_messages_get_help_in_the_language_of_the_person(api, telegram):
    assert "login page" in telegram.press("/start")
    assert "login page" in telegram.press("/start uz-short", id=7002)
    assert "kirish sahifasida" in telegram.press("salom", id=7003, language_code="uz")


def test_groups_bots_and_floods_get_no_answer(api, telegram):
    assert telegram.press("/start", chat="group", wait=0.5) is None
    assert telegram.press("/start", id=7004, is_bot=True, wait=0.5) is None
    answers = [telegram.press("/start", id=7005, wait=0.5) for _ in range(7)]
    assert [bool(text) for text in answers] == [True] * 5 + [False] * 2
    assert telegram.press("/start", id=7006)  # others still get theirs


def test_without_a_bot_the_way_in_is_not_set_up(client):
    assert client.post(f"{V1}/start", json=browser()).status_code == 404
    assert client.post(f"{V1}/code", json={"secret": SECRET, "code": "123456"}).status_code == 404
    assert client.post(f"{V1}/token").status_code == 404
    assert client.get(f"{V1}/userinfo").status_code == 404


def test_a_refused_token_is_reported_without_showing_it(telegram, caplog):
    with TestClient(create_app(settings_for(telegram, token="123:wrong"))) as client:
        until(lambda: "Unauthorized" in caplog.text)
        answer = client.post(f"{V1}/start", json=browser())
    assert answer.status_code == 503
    assert "123:wrong" not in caplog.text and "123:wrong" not in answer.text


def test_an_unreachable_telegram_does_not_stop_the_api_or_show_the_token(caplog):
    settings = make_settings(
        telegram_bot_token="123:hidden",
        telegram_login_secret=LOGIN_SECRET,
        telegram_api_url="http://127.0.0.1:9",  # nothing listens there
    )
    caplog.set_level(logging.DEBUG, logger="dataanalix")
    with TestClient(create_app(settings)) as client:
        until(lambda: "ConnectError" in caplog.text)
        assert client.get("/api/v1/health").status_code == 200
        assert client.post(f"{V1}/start", json=browser()).status_code == 503
    assert "123:hidden" not in caplog.text


def test_stopping_the_api_does_not_wait_for_telegram(telegram):
    telegram.hold = 20
    with TestClient(create_app(settings_for(telegram))):
        until(lambda: "getUpdates" in telegram.calls)  # held open while there is no news
        began = time.monotonic()
    assert time.monotonic() - began < 10


def test_the_bot_comes_back_after_a_break(api, telegram, monkeypatch):
    sleep, pauses = asyncio.sleep, []

    async def short_pause(seconds):
        pauses.append(seconds)
        await sleep(0.01)

    monkeypatch.setattr("app.auth.telegram.asyncio.sleep", short_pause)
    telegram.failure = {"ok": False, "error_code": 409, "description": "Conflict: other server"}
    until(lambda: api.post(f"{V1}/start", json=browser()).status_code == 503)
    telegram.failure = None
    until(lambda: api.post(f"{V1}/start", json=browser()).status_code == 200)
    assert pauses[:3] == [2, 4, 8] and max(pauses) <= 60
    assert digits_in(press_start(api, telegram))


# --- the rest -----------------------------------------------------------------------------------


def test_the_qr_code_draws_the_same_squares_as_the_encoder():
    qr = draw_qr("https://t.me/standin_bot?start=uz-" + "A" * 43)
    dark = set()
    for x, y, width in re.findall(r"M(\d+) (\d+)h(\d+)v1h-\3z", qr.path):
        dark |= {(int(x) + i, int(y)) for i in range(int(width))}
    # The three corner squares every reader looks for, and a clear line around them.
    for left, top in ((0, 0), (qr.size - 7, 0), (0, qr.size - 7)):
        ring = {(left + i, top) for i in range(7)} | {(left, top + i) for i in range(7)}
        assert ring <= dark and (left + 3, top + 3) in dark and (left + 1, top + 1) not in dark
    assert not {(7, i) for i in range(8)} & dark
    assert 0.35 < len(dark) / qr.size**2 < 0.65


def test_a_bot_needs_the_secret_it_shares_with_supabase():
    with pytest.raises(ValidationError, match="TELEGRAM_LOGIN_SECRET"):
        make_settings(telegram_bot_token="123:abc")
    with pytest.raises(ValidationError):
        make_settings(telegram_login_secret="short")
    with pytest.raises(ValidationError, match="TELEGRAM_API_URL must be an https"):
        make_settings(telegram_api_url="http://api.telegram.org")
