"""Behaviour that needs no database."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from helpers import make_settings

from app.db.database import connection_arguments
from app.main import create_app
from app.models import Principal


class AcceptAll:
    def verify(self, _):
        return Principal(user_id=uuid4())


@pytest.mark.parametrize("path", ["/workspaces", f"/projects/{uuid4()}", f"/datasets/{uuid4()}"])
def test_data_endpoints_require_a_token(client, path):
    response = client.get(f"/api/v1{path}")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert response.headers["www-authenticate"] == "Bearer"


def test_missing_database_is_reported_as_unavailable():
    app = create_app(make_settings())
    app.state.token_verifier = AcceptAll()
    client = TestClient(app)

    response = client.get("/api/v1/workspaces", headers={"Authorization": "Bearer x"})

    assert response.status_code == 503
    assert client.get("/api/v1/health/ready").status_code == 503


def test_unreachable_database_is_reported_without_details():
    url = "postgresql://nobody:secret-password@127.0.0.1:1/postgres"
    with TestClient(create_app(make_settings(database_url=url))) as client:
        response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert "secret-password" not in response.text
    assert "127.0.0.1" not in response.text


def test_unknown_route_uses_the_error_envelope(client):
    assert client.get("/api/v1/nope").json()["error"]["code"] == "not_found"


def test_database_url_is_parsed():
    arguments = connection_arguments("postgresql://u.ref:p%40ss@db.test:6543/app?sslmode=require")

    assert arguments["user"] == "u.ref"
    assert arguments["password"] == "p@ss"
    assert (arguments["host"], arguments["port"], arguments["database"]) == ("db.test", 6543, "app")
    assert "ssl_context" in arguments


@pytest.mark.parametrize("url", ["mysql://u:p@h/db", "postgresql://h/db", "nonsense"])
def test_bad_database_url_is_rejected(url):
    with pytest.raises(ValueError):
        connection_arguments(url)
