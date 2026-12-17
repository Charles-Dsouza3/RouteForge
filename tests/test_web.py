from starlette.testclient import TestClient

from assistant import workspace as ws
from assistant.web import app


def test_public_routes(monkeypatch):
    with TestClient(app) as c:
        assert c.get("/api/health").status_code == 200
        for path in ["run", "benchmark", "read", "save-note"]:
            assert c.post("/api/" + path, json={}).status_code == 401
        assert (
            c.post("/api/login", json={}, headers={"Origin": "https://example.org"}).status_code
            == 403
        )
        monkeypatch.setattr(ws, "identity", lambda *_: "test")
        monkeypatch.setattr(ws, "save", lambda *_: "id")

        def run(q):
            return c.post("/api/run", json={"mode": "store", "question": q})

        r = run("Show paid revenue in cents.")
        assert "15,000" in r.text and "SELECT" not in r.text and "sql" not in r.text
        assert run("DROP TABLE orders").status_code == 400
        assert run("x" * 80000).status_code == 413
