import asyncio
from urllib.parse import parse_qs, urlsplit

import httpx2 as http

from assistant import connections as apps
from assistant.agent_tools import perform
from assistant.host import ask
from llm.providers import Reply


def test_state_and_grant_isolation(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test")

    def state():
        url = apps.begin("alice", "gmail")
        return parse_qs(urlsplit(url).query)["state"][0]

    def fetch(req):
        if req.method == "POST":
            assert b"code_verifier" in req.content
            return http.Response(200, json={"access_token": "secret", "expires_in": 3600})
        assert req.headers["Authorization"] == "Bearer secret"
        return http.Response(200, json={"messages": []})

    async def run():
        async with http.AsyncClient(transport=http.MockTransport(fetch)) as client:
            query = {"code": "code", "state": state()}
            await apps.finish("bob", query, client)
            await apps.finish("alice", query, client)
            assert not apps.tokens
            query["state"] = state()
            await apps.finish("alice", query, client)
            assert apps.status("alice")["gmail"] == "connected"
            assert apps.status("bob")["gmail"] == "available"
            assert await apps.preview("alice", "gmail", "hello", client) == []
            apps.forget("alice")
            assert not apps.tokens

    asyncio.run(run())


def test_repo_overview_without_tree_quota():
    def fetch(req):
        assert req.url.host == "raw.githubusercontent.com"
        return http.Response(200, text="RouteForge is a chat service")

    async def model(messages):
        assert "chat service" in messages[-1]["content"]
        return Reply(content="A chat service.")

    async def run():
        async with http.AsyncClient(transport=http.MockTransport(fetch)) as c:
            text, _ = await perform(
                c,
                model,
                "What do you understand from this repository",
                "Charles-Dsouza3/RouteForge",
                "",
            )
            assert "chat service" in text

    asyncio.run(run())


def test_final_synthesis_keeps_successful_evidence():
    from types import SimpleNamespace as NS

    async def call(*args, **kwargs):
        return NS(content=[NS(text="evidence retained")], is_error=False)

    async def model(messages, tools=None):
        if not tools:
            assert "evidence retained" in messages[-1]["content"]
            return Reply(content="Done")
        return Reply(tool_calls=[{"id": "1", "function": {"name": "read", "arguments": "{}"}}])

    result = asyncio.run(
        ask(
            "inspect",
            model,
            {"read": (NS(call_tool=call), NS(description="", name="read", input_schema={}))},
        )
    )
    assert result["answer"] == "Done"


def test_auto_switches_on_empty_completion():
    import httpx2 as http

    from llm.config import Config
    from llm.providers import Session

    def fetch(req):
        value = "" if b"14b" in req.content else "answer"
        return http.Response(200, json={"choices": [{"message": {"content": value}}]})

    async def run():
        async with http.AsyncClient(transport=http.MockTransport(fetch)) as c:
            s = Session(Config(), "big", c)
            assert (await s([])).content == "answer"
            assert s.tier == "small"

    asyncio.run(run())
