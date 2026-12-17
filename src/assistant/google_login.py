"""Google Identity Services sign-in, independent of mailbox authorization."""

import asyncio
import base64
import hashlib
import re
import secrets
import time
from urllib.parse import urlencode

import httpx2 as http
import jwt
from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse

from . import workspace as ws
from .analytics import grant
from .connections import CALLBACK, GOOGLE, credentials, forget

COOKIE = "__Host-rf-google"
pending = {}
keys = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", timeout=8)


def verify(token, nonce, client):
    key = keys.get_signing_key_from_jwt(token).key
    claims = jwt.decode(
        token,
        key,
        algorithms=["RS256"],
        audience=client,
        issuer=["https://accounts.google.com", "accounts.google.com"],
        options={"require": ["exp", "iat", "aud", "iss", "sub", "nonce"]},
    )
    if claims["nonce"] != nonce or not claims["sub"] or claims.get("azp", client) != client:
        raise jwt.InvalidTokenError("Invalid identity binding")
    return claims


async def profile(client, payload, claims):
    if not claims.get("name") or not claims.get("picture"):
        try:
            response = await client.get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": "Bearer " + payload["access_token"]},
                timeout=6,
            )
            response.raise_for_status()
            info = response.json()
            if isinstance(info, dict) and info.get("sub") == claims["sub"]:
                claims = {**claims, **info}
        except (http.HTTPError, KeyError, ValueError):
            pass
    name = claims.get("name") or claims.get("given_name")
    name = " ".join(name.split())[:120] if isinstance(name, str) else ""
    picture = claims.get("picture")
    if not isinstance(picture, str) or not re.fullmatch(
        r"https://[a-z0-9-]+\.googleusercontent\.com/[^\s]{1,2000}", picture
    ):
        picture = None
    return name or None, picture


def begin(send, sid, purpose):
    client, secret = credentials("gmail")
    if not client or not secret:
        raise HTTPException(503, "Google sign-in is currently unavailable.")
    now = time.monotonic()
    for key, item in list(pending.items()):
        if item[0] <= now:
            pending.pop(key, None)
    if len(pending) >= 1000:
        raise HTTPException(429, "Try again later.")
    state = "login." + secrets.token_urlsafe(32)
    nonce, verifier, binding = [secrets.token_urlsafe(40) for _ in range(3)]
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    )
    pending[state] = (now + 600, sid, purpose, nonce, verifier, binding)
    url = (
        GOOGLE[1]
        + "?"
        + urlencode(
            {
                "client_id": client.strip(),
                "redirect_uri": CALLBACK,
                "scope": "openid" if purpose == "delete" else "openid profile email",
                "state": state,
                "nonce": nonce,
                "response_type": "code",
                "code_challenge": challenge,
                "code_challenge_method": "S256",
                "prompt": "select_account",
            }
        )
    )
    response = send({"url": url})
    response.set_cookie(COOKIE, binding, secure=True, httponly=True, samesite="lax", max_age=600)
    return response


def back(reason=""):
    response = RedirectResponse(
        "/" + ("?google=" + reason if reason else ""),
        303,
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )
    response.delete_cookie(COOKIE, secure=True, httponly=True)
    return response


async def finish(request, sid):
    q = request.query_params
    entry = pending.pop(q.get("state"), None)
    if not entry:
        return back("expired")
    expiry, session, purpose, nonce, verifier, binding = entry
    if expiry <= time.monotonic() or session != sid or request.cookies.get(COOKIE) != binding:
        return back("expired")
    if not q.get("code"):
        return back("cancelled")
    client, secret = credentials("gmail")
    try:
        r = await request.state.client.post(
            GOOGLE[2],
            data={
                "client_id": client.strip(),
                "client_secret": secret.strip(),
                "code": q["code"],
                "code_verifier": verifier,
                "redirect_uri": CALLBACK,
                "grant_type": "authorization_code",
            },
            timeout=12,
        )
        r.raise_for_status()
        payload = r.json()
        claims = await asyncio.to_thread(verify, payload["id_token"], nonce, client.strip())
        sub = claims["sub"]
        details = (
            (None, None)
            if purpose == "delete"
            else await profile(request.state.client, payload, claims)
        )
        if purpose == "login":
            token, _ = await asyncio.to_thread(ws.google_account, sub, details)
            response = back()
            grant(response, claims, ws.digest(token))
            response.set_cookie(
                ws.COOKIE, token, max_age=604800, secure=True, httponly=True, samesite="lax"
            )
            return response
        owner = await asyncio.to_thread(ws.identity, request.cookies.get(ws.COOKIE))
        if not owner:
            return back("expired")
        if purpose == "refresh":
            await asyncio.to_thread(ws.refresh_profile, owner, sub, details)
            return back("linked" if details[0] else "missing")
        await asyncio.to_thread(ws.google_account, sub, details, owner, purpose == "delete")
        if purpose == "link":
            return back("linked")
        forget(sid)
        response = back()
        response.delete_cookie(ws.COOKIE, secure=True, httponly=True)
        return response
    except HTTPException as exc:
        return back("taken" if exc.status_code == 409 else "mismatch")
    except (jwt.PyJWTError, http.HTTPError, ValueError, TypeError, KeyError):
        return back("failed")
