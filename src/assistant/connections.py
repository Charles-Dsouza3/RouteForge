"""OAuth grants, held only in the session's single Render worker."""

import asyncio
import base64
import hashlib
import os
import secrets
import time
from datetime import UTC, datetime
from urllib.parse import urlencode

import httpx2 as http
from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse

CALLBACK = "https://routeforge-pied.vercel.app/api/oauth-callback"
GOOGLE = (
    "GOOGLE",
    "https://accounts.google.com/o/oauth2/v2/auth",
    "https://oauth2.googleapis.com/token",
)
PROVIDERS = {
    "gmail": (
        *GOOGLE,
        "https://www.googleapis.com/auth/gmail.readonly https://www.googleapis.com/auth/gmail.send",
    ),
    "github": (
        "GITHUB",
        "https://github.com/login/oauth/authorize",
        "https://github.com/login/oauth/access_token",
        "repo",
    ),
    "calendar": (*GOOGLE, "https://www.googleapis.com/auth/calendar.events.readonly"),
    "linkedin": (
        "LINKEDIN",
        "https://www.linkedin.com/oauth/v2/authorization",
        "https://www.linkedin.com/oauth/v2/accessToken",
        "openid profile " + os.getenv("LINKEDIN_APPROVED_SCOPES", "").strip(),
    ),
}
pending = {}
tokens = {}
reviews = {}


def sweep():
    for cache in (pending, tokens, reviews):
        for key, entry in list(cache.items()):
            if entry[0] <= time.monotonic():
                cache.pop(key, None)


def forget(sid, provider=None):
    for key, (_, name, *_) in list(reviews.items()):
        if key[0] == sid and (not provider or provider == name):
            reviews.pop(key, None)
    for name in PROVIDERS:
        if not provider or provider == name:
            tokens.pop((sid, name), None)
    for state, (_, session, name, _) in list(pending.items()):
        if session == sid and (not provider or provider == name):
            pending.pop(state, None)


def credentials(name):
    prefix = PROVIDERS[name][0]
    return os.getenv(prefix + "_CLIENT_ID"), os.getenv(prefix + "_CLIENT_SECRET")


def status(sid):
    sweep()
    return {
        name: (
            "connected"
            if (sid, name) in tokens
            else "available"
            if all(credentials(name))
            else "setup"
        )
        for name in PROVIDERS
    }


def begin(sid, name):
    if status(sid)[name] == "setup":
        raise HTTPException(503, "This provider needs administrator setup.")
    if len(pending) >= 500:
        raise HTTPException(429, "Please try again later.")
    state = secrets.token_urlsafe(32)
    prefix, url, _, scope = PROVIDERS[name]
    params = {
        "client_id": credentials(name)[0],
        "redirect_uri": CALLBACK,
        "scope": scope.strip(),
        "state": state,
        "response_type": "code",
    }
    verifier = None
    if prefix == "GOOGLE":
        verifier = secrets.token_urlsafe(48)
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            .decode()
            .rstrip("=")
        )
        params.update(
            code_challenge=challenge,
            code_challenge_method="S256",
            access_type="online",
            prompt="select_account",
        )
    pending[state] = (time.monotonic() + 600, sid, name, verifier)
    return url + "?" + urlencode(params)


async def finish(sid, query, client):
    sweep()
    entry = pending.pop(query.get("state", ""), None)
    result = "cancelled"
    if entry and entry[1] == sid and query.get("code"):
        _, _, name, verifier = entry
        identity, secret = credentials(name)
        data = {
            "grant_type": "authorization_code",
            "code": query["code"],
            "client_id": identity,
            "client_secret": secret,
            "redirect_uri": CALLBACK,
        }
        if verifier:
            data["code_verifier"] = verifier
        try:
            r = await client.post(
                PROVIDERS[name][2], data=data, headers={"Accept": "application/json"}, timeout=12
            )
            r.raise_for_status()
            payload = r.json()
            tokens[sid, name] = (
                time.monotonic() + min(3600, int(payload.get("expires_in", 3600))),
                payload["access_token"],
            )
            result = name
        except (http.HTTPError, ValueError, KeyError, TypeError):
            result = "failed"
    return RedirectResponse(
        "/?connection=" + result,
        303,
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )


async def preview(sid, name, query, client):
    sweep()
    key = (sid, name)
    if key not in tokens:
        raise HTTPException(401, "Reconnect this app to continue.")

    async def get(url, **params):
        r = await client.get(
            url, headers={"Authorization": "Bearer " + tokens[key][1]}, params=params, timeout=12
        )
        if r.status_code in (401, 403):
            forget(sid, name)
            raise HTTPException(403, "Access expired or permission was denied. Reconnect the app.")
        if not r.is_success:
            raise HTTPException(502, "Could not read this app. Try again later.")
        return r.json()

    if name == "github":
        raise HTTPException(400, "Use the repository browser.")
    if name == "linkedin":
        data = await get("https://api.linkedin.com/v2/userinfo")
        return [
            "LinkedIn profile: " + data.get("name", "") + "\nLocale: " + str(data.get("locale", ""))
        ]
    if name == "calendar":
        items = (
            await get(
                "https://www.googleapis.com/calendar/v3/calendars/primary/events",
                maxResults=8,
                singleEvents="true",
                timeMin=datetime.now(UTC).isoformat(),
                orderBy="startTime",
                q=query,
            )
        ).get("items", [])
        return [
            f"{e.get('summary', 'Event')} · {e['start'].get('dateTime', e['start'].get('date'))}\n{e.get('description', '')[:3000]}"
            for e in items
        ]
    url = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
    items = (await get(url, maxResults=6, q=query)).get("messages", [])

    async def message(m):
        data = await get(
            url + "/" + m["id"], format="metadata", metadataHeaders=["From", "Subject", "Date"]
        )
        headers = {h["name"].lower(): h["value"] for h in data["payload"]["headers"]}
        return f"{headers.get('subject', 'No subject')}\n{headers.get('from', '')} · {headers.get('date', '')}\n{data.get('snippet', '')}"

    return await asyncio.gather(*(message(m) for m in items))
