import asyncio
import base64
import json
import time
from email import message_from_bytes
from urllib.parse import parse_qs, urlsplit

import httpx2 as http
import pytest
from starlette.exceptions import HTTPException

from assistant import connections as apps
from assistant.actions import operate, safe_path
from assistant.agent_tools import perform
from llm.providers import Reply


@pytest.fixture(autouse=True)
def grants(monkeypatch):
    monkeypatch.setattr(apps, "reviews", {})
    monkeypatch.setattr(
        apps,
        "tokens",
        {
            ("alice", name): (time.monotonic() + 100, "mock")
            for name in ("gmail", "github", "linkedin")
        },
    )


def run(fetch, fn):
    async def test():
        async with http.AsyncClient(transport=http.MockTransport(fetch)) as client:

            async def call(op, sid="alice", **kwargs):
                return await operate(sid, json.dumps(dict(op=op, **kwargs)), client)

            await fn(call)

    asyncio.run(test())


def test_mail():
    sent = []

    def fetch(r):
        assert r.headers["Authorization"] == "Bearer mock"
        if r.url.path.endswith("/profile"):
            return http.Response(200, json={"emailAddress": "me@example.com"})
        if r.url.path.endswith("/send"):
            sent.append(message_from_bytes(base64.urlsafe_b64decode(json.loads(r.content)["raw"])))
            return http.Response(200, json={"id": "mockid"})
        assert r.url.path.endswith("/messages/abc")
        data = base64.urlsafe_b64encode(b"<script>bad</script><div>message</div>").decode()
        return http.Response(
            200,
            json={
                "payload": {
                    "headers": [],
                    "parts": [{"mimeType": "text/html", "body": {"data": data}}],
                }
            },
        )

    async def test(call):
        assert (await call("read", key="abc"))["body"] == "message"
        with pytest.raises(HTTPException):
            await call("mail", to="a@example.com", subject="x\nBcc: other@example.com", body="hi")
        key = (await call("mail", to="a@example.com", subject="Hello", body="hi"))["key"]
        with pytest.raises(HTTPException):
            await call("confirm", "bob", key=key)
        assert not sent
        await call("confirm", key=key, body="changed")
        assert sent[0]["To"] == "a@example.com" and sent[0].get_payload().strip() == "hi"
        with pytest.raises(HTTPException):
            await call("confirm", key=key)
        assert len(sent) == 1

    run(fetch, test)


def test_commit():
    writes = []

    def fetch(r):
        assert r.url.host == "api.github.com" and r.url.path == "/repos/a/b/contents/file.txt"
        if r.method == "PUT":
            writes.append(json.loads(r.content))
            return http.Response(
                200,
                json={"commit": {"sha": "123", "html_url": "https://github.com/a/b/commit/123"}},
            )
        assert r.url.params["ref"] == "feature"
        return http.Response(
            200,
            json={"size": 3, "type": "file", "sha": "abc", "content": "b2xk", "encoding": "base64"},
        )

    async def test(call):
        args = {
            "repo": "a/b",
            "path": "file.txt",
            "branch": "feature",
            "body": "new",
            "subject": "edit",
        }
        with pytest.raises(HTTPException):
            await call("commit", sha="stale", **args)
        review = await call("commit", sha="abc", **args)
        assert "+new" in review["summary"] and not writes
        await call("confirm", key=review["key"])
        assert writes == [{"branch": "feature", "message": "edit", "content": "bmV3", "sha": "abc"}]
        key = (await call("commit", sha="abc", **args))["key"]
        apps.forget("alice", "github")
        with pytest.raises(HTTPException):
            await call("confirm", key=key)

    run(fetch, test)
    assert not any(map(safe_path, [".env", "a/../b", "dir/.git/config", "a\\b", "a/.env.local"]))


def test_linkedin(monkeypatch):
    monkeypatch.setenv("LINKEDIN_APPROVED_SCOPES", "rw_organization_admin")

    def fetch(r):
        assert r.url.params["vanityName"] == "example"
        return http.Response(200, json={"elements": [{"localizedName": "Example", "ignored": 1}]})

    async def test(call):
        with pytest.raises(HTTPException):
            await call("person", query="abc")
        assert (await call("company", query="https://www.linkedin.com/company/example/"))[
            "fields"
        ] == {"localizedName": "Example"}

    run(fetch, test)


def test_github_oauth_and_private_read(monkeypatch):
    monkeypatch.setenv("GITHUB_CLIENT_ID", "fake")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "fake")
    monkeypatch.setattr(apps, "pending", {})

    def fetch(r):
        if r.method == "POST":
            assert r.headers["Accept"] == "application/json"
            return http.Response(200, json={"access_token": "secret"})
        assert r.url.host == "api.github.com" and r.url.path == "/repos/me/repo/contents/README.md"
        assert r.headers["Authorization"] == "Bearer secret"
        return http.Response(200, text="project info")

    async def model(messages):
        assert "project info" in str(messages) and "secret" not in str(messages)
        return Reply(content="Explained")

    async def test():
        state = parse_qs(urlsplit(apps.begin("s", "github")).query)["state"][0]
        async with http.AsyncClient(transport=http.MockTransport(fetch)) as client:
            await apps.finish("s", {"state": state, "code": "test"}, client)
            assert (
                await perform(
                    client, model, "Explain", "me/repo", "", apps.tokens["s", "github"][1]
                )
            )[0] == "Explained"

    asyncio.run(test())
