from fastapi.testclient import TestClient

from app.main import create_app


def test_health_responde_ok(tmp_path):
    client = TestClient(create_app(db_path=tmp_path / "t.db"))
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
