from fastapi.testclient import TestClient

from app.main import app


def test_simulation_api_is_removed() -> None:
    paths = app.openapi()["paths"]
    assert not [path for path in paths if "simulations" in path]
    assert "/api/nba/scoreboard/today" in paths
    assert "/api/nba/props/board" in paths

    client = TestClient(app)
    assert client.get("/api/nba/simulations/games").status_code == 404
    assert client.get("/api/nba/simulations/401810001/setup").status_code == 404
    assert client.post("/api/nba/simulations/401810001", json={}).status_code == 404
