import asyncio
import json

import httpx2 as http

from eval.router_eval import measure, summarize
from eval.sql_eval import cases
from llm.config import Config


def test_live_path_uses_provider_and_scores_wrong_rows(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy")
    sent = []

    def reply(req):
        assert req.headers["Authorization"] == "Bearer dummy"
        data = json.loads(req.content)
        sent.append(data["model"])
        assert "Pune" not in str(data["messages"])
        return http.Response(
            200,
            json={
                "choices": [{"message": {"content": "SELECT 'wrong'"}}],
                "usage": {"total_tokens": 42},
            },
        )

    async def exercise():
        config = Config(provider="openrouter", small="a:free", big="b:free")
        async with http.AsyncClient(transport=http.MockTransport(reply)) as client:
            rows = [
                await measure(cases()[0], mode, config, client, {})
                for mode in ["small", "big", "router"]
            ]
            assert sent == ["a:free", "b:free", "a:free"]
            metrics = summarize(rows, 1)
            assert metrics["passed"] == 0 and metrics["tokens"] == 126 and metrics["quality"] == 1
            assert metrics["p95"] == max(r["ms"] for r in rows)
            blocked = await measure(cases()[-1], "router", config, client, {})
            assert blocked["passed"] and not blocked["attempts"]

    asyncio.run(exercise())
