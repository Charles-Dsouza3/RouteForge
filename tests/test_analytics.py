import asyncio
import json

import httpx2
import pytest
from starlette.exceptions import HTTPException

from assistant.analytics import Source, plan, snapshot
from assistant.web import RequestData


@pytest.mark.parametrize("metric", ["Sales", "Region", "Sales; DROP TABLE users"])
def test_plan(monkeypatch, metric):
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake")

    def mock(request):
        data = json.loads(request.content)
        assert set(json.loads(data["messages"][-1]["content"])) == {"question", "columns"}
        reply = json.dumps({"operation": "sum", "metric": metric, "group": "Region"})
        return httpx2.Response(200, json={"choices": [{"message": {"content": reply}}]})

    async def run():
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(mock)) as client:
            return await plan(
                RequestData(
                    model="ultra",
                    question="Sales by Region",
                    columns=[
                        {"name": "Sales", "kind": "number"},
                        {"name": "Region", "kind": "text"},
                    ],
                ),
                client,
            )

    if metric == "Sales":
        assert asyncio.run(run())["plan"]["group"] == "Region"
    else:
        with pytest.raises(HTTPException):
            asyncio.run(run())


def test_source_isolation(monkeypatch):
    for key, value in {
        "OWNER": "owner",
        "URL": "postgres://example",
        "CODE": "x" * 24,
        "TABLE": "orders;DROP",
    }.items():
        monkeypatch.setenv("ANALYST_POSTGRES_" + key, value)
    for owner, code, status in [
        ("other", "x" * 24, 403),
        ("owner", "bad", 403),
        ("owner", "x" * 24, 400),
    ]:
        with pytest.raises(HTTPException) as e:
            snapshot(owner, Source(engine="postgres", code=code))
        assert e.value.status_code == status


def test_demo_is_session_bound(monkeypatch):
    from http.cookies import SimpleCookie

    from starlette.responses import Response

    from assistant.analytics import DEMO_COOKIE, allowed, grant

    monkeypatch.setenv("ANALYST_GOOGLE_OWNER", "owner@example.com")
    monkeypatch.setenv("ANALYST_SIGNING_KEY", "x" * 40)
    for email, verified in [("other@example.com", True), ("owner@example.com", False)]:
        r = Response()
        grant(r, {"email": email, "email_verified": verified}, "a")
        assert "set-cookie" not in r.headers
    r = Response()
    grant(r, {"email": "owner@example.com", "email_verified": True}, "a")
    value = SimpleCookie(r.headers["set-cookie"])[DEMO_COOKIE].value
    assert allowed("a", value) and not allowed("b", value) and not allowed("a", "")
