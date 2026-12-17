import time
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
from starlette.testclient import TestClient

from assistant import google_login as g
from assistant.web import app


def test_google_callback(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "app")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "private")
    with TestClient(
        app, base_url="https://routeforge-pied.vercel.app", follow_redirects=False
    ) as c:

        def start():
            url = c.post("/api/google-start", json={"purpose": "login"}).json()["url"]
            q = parse_qs(urlsplit(url).query)
            assert q["scope"] == ["openid profile email"] and "private" not in url
            return q["state"][0]

        state = start()
        callback = "/api/oauth-callback?code=test&state=" + state
        c.cookies.clear()
        assert c.get(callback).headers["location"] == "/?google=expired"
        state = start()
        callback = "/api/oauth-callback?code=test&state=" + state

        async def exchange(*args, **kwargs):
            assert kwargs["data"]["code_verifier"]
            return g.http.Response(
                200,
                json={"id_token": "verified"},
                request=g.http.Request("POST", "https://example.com"),
            )

        monkeypatch.setattr(g.http.AsyncClient, "post", exchange)
        monkeypatch.setattr(g, "verify", lambda *args: {"sub": "subject", "name": "Example User"})
        monkeypatch.setattr(
            g.ws,
            "google_account",
            lambda sub, details: ("session", "user") if details == ("Example User", None) else None,
        )
        assert c.get(callback).headers["location"] == "/"
        assert c.cookies.get(g.ws.COOKIE) == "session"
        assert c.get(callback).headers["location"] == "/?google=expired"


def test_google_token_checks(monkeypatch):
    from types import SimpleNamespace

    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(
        g.keys, "get_signing_key_from_jwt", lambda _: SimpleNamespace(key=key.public_key())
    )
    token = jwt.encode(
        {
            "iss": "https://accounts.google.com",
            "sub": "42",
            "aud": "app",
            "nonce": "n",
            "iat": int(time.time()),
            "exp": int(time.time()) + 30,
        },
        key,
        algorithm="RS256",
    )
    assert g.verify(token, "n", "app")["sub"] == "42"
    with pytest.raises(jwt.InvalidTokenError):
        g.verify(token, "wrong", "app")
    with pytest.raises(jwt.InvalidTokenError):
        g.verify(token, "n", "other")


def test_profile_binds_userinfo_to_verified_subject():
    import asyncio

    import httpx2 as http

    photo = "https://lh3.googleusercontent.com/a/photo"

    async def run():
        def fetch(req):
            return http.Response(
                200, json={"sub": "42", "name": "Charles  Example", "picture": photo}
            )

        async with http.AsyncClient(transport=http.MockTransport(fetch)) as client:
            payload = {"access_token": "test"}
            assert await g.profile(client, payload, {"sub": "42"}) == ("Charles Example", photo)
            assert await g.profile(client, payload, {"sub": "other"}) == (None, None)
            assert await g.profile(
                client,
                payload,
                {"sub": "42", "name": "Example", "picture": "https://external.example/x"},
            ) == ("Example", None)

    asyncio.run(run())


def test_refresh_requires_session():
    with TestClient(app) as c:
        assert c.post("/api/google-start", json={"purpose": "refresh"}).status_code == 401
