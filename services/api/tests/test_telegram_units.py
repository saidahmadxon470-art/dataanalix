"""The parts of the Telegram sign-in that need no database (the rest: integration/).

The real Telegram is never called: a stand-in on this machine answers in its place.
"""

import logging
import re
import time

import pytest
from fake_telegram_server import FakeTelegram
from fastapi.testclient import TestClient
from helpers import make_settings
from pydantic import ValidationError

from app.main import create_app
from app.routes.telegram import draw_qr

BROWSER = {"secret": "s" * 43, "locale": "uz"}
LOGIN_SECRET = "a-secret-only-supabase-and-the-api-know"
V1 = "/api/v1/auth/telegram"


def bot_settings(**more):
    return make_settings(
        **{
            "database_url": "postgresql://nobody@127.0.0.1:9/postgres",  # nothing listens there
            "telegram_bot_token": "123:hidden",
            "telegram_login_secret": LOGIN_SECRET,
        }
        | more
    )


@pytest.fixture
def telegram():
    with FakeTelegram() as fake:
        yield fake


def until(done, seconds=5.0):
    end = time.monotonic() + seconds
    while not done():
        assert time.monotonic() < end, "it did not happen in time"
        time.sleep(0.02)


def test_without_a_bot_the_way_in_is_not_set_up(client):
    assert client.post(f"{V1}/start", json=BROWSER).status_code == 404
    code = {"secret": "s" * 43, "code": "123456"}
    assert client.post(f"{V1}/code", json=code).status_code == 404
    assert client.post(f"{V1}/token").status_code == 404
    assert client.get(f"{V1}/userinfo").status_code == 404
    assert client.post(f"{V1}/updates", json={}).status_code == 404


@pytest.mark.parametrize("hook", [None, "https://site.example/auth/telegram/updates"])
def test_a_refused_token_is_reported_without_showing_it(telegram, caplog, hook):
    settings = bot_settings(telegram_api_url=telegram.url, telegram_webhook_url=hook)
    with TestClient(create_app(settings)) as client:
        answer = client.post(f"{V1}/start", json=BROWSER)
        until(lambda: "Unauthorized" in caplog.text)
    assert answer.status_code == 503
    assert "123:hidden" not in caplog.text and "123:hidden" not in answer.text


@pytest.mark.parametrize("hook", [None, "https://site.example/auth/telegram/updates"])
def test_an_unreachable_telegram_does_not_stop_the_api_or_show_the_token(caplog, hook):
    settings = bot_settings(telegram_api_url="http://127.0.0.1:9", telegram_webhook_url=hook)
    caplog.set_level(logging.DEBUG, logger="dataanalix")
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.post(f"{V1}/start", json=BROWSER).status_code == 503
        until(lambda: "ConnectError" in caplog.text)
    assert "123:hidden" not in caplog.text


def test_stopping_the_api_does_not_wait_for_telegram(telegram):
    telegram.hold = 20
    settings = bot_settings(telegram_api_url=telegram.url, telegram_bot_token="stand-in")
    with TestClient(create_app(settings)):
        until(lambda: telegram.calls.count("getUpdates") == 2)  # held open while there is no news
        began = time.monotonic()
    assert time.monotonic() - began < 10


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


def test_a_bot_needs_a_database_and_the_secret_it_shares_with_supabase():
    with pytest.raises(ValidationError, match="also needs DATABASE_URL, TELEGRAM_LOGIN_SECRET"):
        make_settings(telegram_bot_token="123:abc")
    with pytest.raises(ValidationError):
        make_settings(telegram_login_secret="short")
    with pytest.raises(ValidationError, match="TELEGRAM_API_URL must be an https"):
        make_settings(telegram_api_url="http://api.telegram.org")
    with pytest.raises(ValidationError, match="TELEGRAM_WEBHOOK_URL must be an https"):
        make_settings(telegram_webhook_url="http://site.example/auth/telegram/updates")
