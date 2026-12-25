"""What a production start refuses, the format of production logs, and what Vercel gets."""

import json
import logging
import sys
import tomllib
from pathlib import Path

import pytest
from helpers import make_settings
from pydantic import ValidationError

from app import logs

REPO = Path(__file__).resolve().parents[3]

GOOD = {
    "app_env": "production",
    "database_url": "postgresql://dataanalix_api:Zx9-long-random@db.example.com:5432/postgres?sslmode=require",
    "supabase_url": "https://abc.supabase.co",
    "supabase_publishable_key": "sb_publishable_example",
}  # fmt: skip


def test_a_complete_production_configuration_is_accepted():
    assert make_settings(**GOOD).app_env == "production"


@pytest.mark.parametrize("name", ["database_url", "supabase_url", "supabase_publishable_key"])
def test_production_without_a_required_setting_does_not_start(name):
    with pytest.raises(ValidationError, match=name.upper()):
        make_settings(**GOOD | {name: None})


def test_production_with_a_sample_secret_does_not_start():
    for name, sample in {
        "database_url": "postgresql://dataanalix_api:local-dev-only@127.0.0.1:55322/postgres",
        "telegram_login_secret": "local-dev-only-telegram-sign-in-secret",
    }.items():
        with pytest.raises(ValidationError, match=f"{name.upper()} still has the sample"):
            make_settings(**GOOD | {name: sample})


def test_production_with_a_plain_http_supabase_address_does_not_start():
    with pytest.raises(ValidationError, match="https"):
        make_settings(**GOOD | {"supabase_url": "http://abc.supabase.co"})


def test_development_and_test_need_none_of_it():
    assert make_settings(app_env="development").database_url is None
    assert make_settings(app_env="test").supabase_url is None


def test_json_logs_are_one_object_per_line_without_extra_fields():
    formatter = logs.JsonFormatter()
    plain = logging.LogRecord(
        "dataanalix.api", logging.INFO, "f.py", 1, "analysis %s done", ("abc",), None
    )
    try:
        raise RuntimeError("boom")
    except RuntimeError:
        failed = logging.LogRecord(
            "dataanalix.api", logging.ERROR, "f.py", 2, "failed", (), sys.exc_info()
        )
    first, second = json.loads(formatter.format(plain)), json.loads(formatter.format(failed))
    assert first["message"] == "analysis abc done" and first["level"] == "INFO"
    assert set(first) == {"time", "level", "logger", "message"}
    assert "\n" not in formatter.format(plain)
    assert "RuntimeError: boom" in second["exception"]


def test_configuring_logs_twice_adds_one_handler():
    before = len(logging.getLogger().handlers)
    logs.configure("INFO", "text")
    logs.configure("WARNING", "json")
    after = len(logging.getLogger().handlers)
    logs.configure("INFO", "text")
    assert after - before <= 1


def test_a_database_that_does_not_answer_is_unavailable_not_an_internal_error():
    """Found in Phase 27 by freezing the database: the driver's socket timeout was a 500."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.errors import register_error_handlers

    app = FastAPI()
    register_error_handlers(app)

    @app.get("/slow")
    def slow():
        raise TimeoutError("timed out")

    @app.get("/reset")
    def reset():
        raise ConnectionResetError("reset")

    @app.get("/disk")
    def disk():
        raise FileNotFoundError("not a database problem")

    client = TestClient(app, raise_server_exceptions=False)
    for path in ("/slow", "/reset"):
        response = client.get(path)
        assert response.status_code == 503, path
        assert response.json()["error"]["code"] == "service_unavailable"
    assert client.get("/disk").status_code == 500  # other errors are still internal errors


def test_vercel_installs_the_versions_everything_was_tested_with():
    api = REPO / "services" / "api"
    project = tomllib.loads((api / "pyproject.toml").read_text(encoding="utf-8"))
    tested = (api / "constraints.txt").read_text(encoding="utf-8").split()
    assert project["tool"]["uv"]["constraint-dependencies"] == tested


def test_vercel_builds_folders_that_exist_and_calls_a_route_that_exists():
    config = json.loads((REPO / "vercel.json").read_text(encoding="utf-8"))
    for service in config["services"].values():
        assert (REPO / service["root"]).is_dir()
    for schedule in config["schedules"].values():
        assert (REPO / "apps/web/src/app" / schedule["path"][1:] / "route.ts").is_file()


def test_no_key_is_sent_along_to_vercel():
    lines = (REPO / ".vercelignore").read_text(encoding="utf-8").splitlines()
    rules = [line for line in lines if line and not line.startswith("#")]
    assert rules[0] == "/*"  # nothing, except the folders named next
    last_folder = max(i for i, rule in enumerate(rules) if rule.startswith("!"))
    assert {".env*", "*.pem", "*.key"} <= set(rules[last_folder + 1 :])  # a later rule wins
