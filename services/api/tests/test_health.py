from app import __version__


def test_health_returns_ok(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "dataanalix-api", "version": __version__}


def test_unknown_route_is_404(client):
    assert client.get("/api/v1/nope").status_code == 404
