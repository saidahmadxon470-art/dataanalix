import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_settings(**overrides) -> Settings:
    """Settings isolated from the developer's .env files."""
    values = {"app_env": "test", "log_level": "INFO", "ai_provider": "none"} | overrides
    return Settings(_env_file=None, **values)


@pytest.fixture
def client():
    with TestClient(create_app(make_settings())) as test_client:
        yield test_client
