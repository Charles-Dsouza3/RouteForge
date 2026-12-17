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


def test_scoped_repository_file():
    import asyncio

    import httpx2 as http

    from assistant.agent_tools import perform
    from llm.providers import Reply

    def fetch(request):
        assert str(request.url) == "https://raw.githubusercontent.com/demo/project/HEAD/README.md"
        assert "Authorization" not in request.headers
        return http.Response(200, text="Python 3.11 required")

    async def reply(messages):
        assert "Python 3.11 required" in messages[-1]["content"]
        return Reply(content="Use Python 3.11.")

    async def run():
        async with http.AsyncClient(transport=http.MockTransport(fetch)) as client:
            result = await perform(client, reply, "Read the README", "demo/project", "")
            assert result == ("Use Python 3.11.", ["Repository file"])

    asyncio.run(run())
