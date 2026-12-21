from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health_responde_ok(tmp_path):
    with TestClient(create_app(Settings(db_path=tmp_path / "t.db"))) as client:
        resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
