import asyncio
import json

import httpx2 as http
import pytest
from starlette.exceptions import HTTPException

from assistant.models import Router, generate, targets
from assistant.web import RequestData, respond


@pytest.mark.parametrize(
    "q,name",
    [
        ("hello", "qwen"),
        ("compare distributed architectures", "ultra"),
        ("write a python function", "flint"),
    ],
)
def test_routing(q, name):
    assert targets(RequestData(question=q))[0] == name


def test_missing_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    assert Router(RequestData(question="hello"), None).options[0] == "nemotron"
    with pytest.raises(HTTPException):
        Router(RequestData(model="qwen"), None)


def test_web_models(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "groq-test")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-test")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cf-test")

    def fetch(r):
        data = json.loads(r.content)
        auth = r.headers["Authorization"]
        if r.url.host == "api.cloudflare.com":
            assert auth == "Bearer cf-test" and data["prompt"] == "sunrise"
            return http.Response(200, json={"result": {"image": "/9j/"}})
        if r.url.host == "api.groq.com":
            assert auth == "Bearer groq-test" and data["model"] == "qwen/qwen3.8-27b"
            return http.Response(429)
        assert r.url.host == "openrouter.ai" and auth == "Bearer or-test"
        if "super-vl" in data["model"]:
            assert (
                data["messages"][-1]["content"][1]["image_url"]["url"]
                == "data:image/jpeg;base64,/9j/"
            )
        return http.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    async def test():
        async with http.AsyncClient(transport=http.MockTransport(fetch)) as c:
            a = await respond(RequestData(question="hello"), [], c)
            assert "lightning" in a[1]["model"]
            a = await respond(
                RequestData(question="ocr", pages=["data:image/jpeg;base64,/9j/"]), [], c
            )
            assert "super-vl" in a[1]["model"] and "base64" not in str(a)
            with pytest.raises(HTTPException):
                await respond(RequestData(question="ocr", pages=["https://invalid"]), [], c)
            assert (await generate("sunrise", c))["image"].startswith("data:image/jpeg")

    asyncio.run(test())
