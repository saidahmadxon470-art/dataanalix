import pytest
from fastapi.testclient import TestClient
from helpers import make_settings

from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app(make_settings())) as test_client:
        yield test_client
