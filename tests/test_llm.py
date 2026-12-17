import asyncio

import httpx2 as http
import pytest

from eval.replay import TASKS
from llm.config import Config
from llm.providers import Session
from llm.router import route


def test_routing():
    assert route("List recent notes", benchmark=True).tier == "small"
    for q in ["debug this code", "rank by revenue", TASKS[0][0], "combine Gmail and GitHub"]:
        assert route(q, benchmark=True).tier == "big"
    assert route("debug", no_route=True).tier == "small"
    assert route("list", model="big").tier == "big"


def test_paid_rejected():
    with pytest.raises(ValueError):
        Config(provider="openrouter", small="paid", big="other:free")


def test_fallback(monkeypatch):
    async def skip(_):
        pass

    monkeypatch.setattr(asyncio, "sleep", skip)

    def respond(req):
        if b"14b" not in req.content:
            return http.Response(429)
        return http.Response(
            200, json={"choices": [{"message": {"content": "OK"}}], "usage": {"total_tokens": 9}}
        )

    async def exercise():
        async with http.AsyncClient(transport=http.MockTransport(respond)) as client:
            session = Session(Config(), "small", client)
            assert (await session([])).content == "OK"
            assert session.tokens == 9 and session.tier == "big" and len(session.attempts) == 4
            with pytest.raises(RuntimeError, match="429"):
                await Session(Config(), "small", client, False)([])

    asyncio.run(exercise())
