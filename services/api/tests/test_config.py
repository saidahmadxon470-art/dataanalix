import pytest
from fastapi.testclient import TestClient
from helpers import make_settings
from pydantic import ValidationError

from app.main import create_app


def test_docs_are_hidden_in_production():
    settings = make_settings(
        app_env="production",
        database_url="postgresql://dataanalix_api:long-random@db.example.com:5432/postgres",
        supabase_url="https://abc.supabase.co",
        supabase_publishable_key="sb_publishable_example",
    )
    client = TestClient(create_app(settings))

    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_docs_are_available_outside_production(client):
    assert client.get("/openapi.json").status_code == 200


def test_invalid_environment_is_rejected():
    with pytest.raises(ValidationError):
        make_settings(app_env="staging-typo")


def test_unknown_ai_provider_fails_at_startup():
    with pytest.raises(ValueError, match="Unknown AI_PROVIDER"):
        create_app(make_settings(ai_provider="does-not-exist"))
