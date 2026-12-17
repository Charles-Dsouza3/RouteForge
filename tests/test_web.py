from starlette.testclient import TestClient

from assistant.web import app
from eval.replay import TASKS


def test_public_routes(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with TestClient(app) as c:
        assert c.get("/api/health").json()["live"] is False
        assert c.get("/api/benchmark").json()["runs"]["router"]["passed"] == 34

        def run(q, task="sql", live=False):
            return c.post("/api/run", json={"question": q, "task": task, "live": live})

        assert run("Show paid revenue in cents.").json()["result"]["rows"] == [[15000]]
        assert run(TASKS[0][0], "ask").json()["result"]["sources"]
        assert run("DROP TABLE orders").status_code == 400
        assert run("Count orders", live=True).status_code == 503
        assert run("x" * 5000).status_code == 413
