"""Interactive tools. Only a user-confirmed snapshot can reach a write endpoint."""

import asyncio
import base64
import difflib
import os
import re
import secrets
import time
from email.message import EmailMessage
from email.policy import SMTP
from html.parser import HTMLParser
from urllib.parse import quote

import httpx2 as http
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException

from . import connections as apps

MAIL = "https://gmail.googleapis.com/gmail/v1/users/me"
GH = "https://api.github.com"
LI = "https://api.linkedin.com"


class Task(BaseModel, extra="forbid"):
    op: str
    key: str = Field(default="", max_length=2048)
    query: str = Field(default="", max_length=300)
    to: str = Field(default="", max_length=254)
    subject: str = Field(default="", max_length=250)
    body: str = Field(default="", max_length=40000)
    repo: str = Field(default="", max_length=160)
    branch: str = Field(default="", max_length=200)
    path: str = Field(default="", max_length=500)
    sha: str = ""


def safe_path(path):
    return not re.search(r"[\\\x00-\x1f]", path) and all(
        part.lower()
        not in {
            "",
            ".",
            "..",
            ".git",
            ".ssh",
            "credentials.json",
            "id_rsa",
            "id_ed25519",
        }
        and not part.lower().startswith(".env")
        and not part.lower().endswith((".pem", ".key", ".p12"))
        for part in path.split("/")
    )


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.hidden = True
        if tag in ("p", "br", "div", "tr", "li"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.hidden = False

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def content(part):
    if part.get("filename"):
        return ""
    children = part.get("parts", [])
    if children:
        if part.get("mimeType") == "multipart/alternative":
            for child in sorted(children, key=lambda c: c.get("mimeType") != "text/plain"):
                if text := content(child):
                    return text
            return ""
        return "\n".join(filter(None, map(content, children)))
    kind = part.get("mimeType", "text/plain")
    if kind not in ("text/plain", "text/html"):
        return ""
    data = base64.urlsafe_b64decode(part.get("body", {}).get("data", "") + "===").decode(
        errors="replace"
    )
    if kind == "text/html":
        parser = Text()
        parser.feed(data)
        data = "".join(parser.parts)
    return data.strip()


async def request(client, grant, url, method="GET", optional=False, headers=None, **kwargs):
    try:
        r = await client.request(
            method,
            url,
            headers={"Authorization": "Bearer " + grant[1], **(headers or {})},
            timeout=18,
            follow_redirects=False,
            **kwargs,
        )
    except http.HTTPError:
        raise HTTPException(
            502, "Connection interrupted. Check Sent or the branch before retrying a write."
        ) from None
    if optional and r.status_code == 404:
        return None
    if not r.is_success:
        errors = {
            401: "Access expired. Disconnect and reconnect.",
            403: "Permission denied or provider limit reached. Check app access and branch rules.",
            404: "Not found. Check the name, branch and account access.",
            409: "File changed. Reload it before committing.",
            422: "Check the branch, file version and repository rules.",
            429: "Provider rate limit reached. Please wait.",
        }
        raise HTTPException(
            400, errors.get(r.status_code, "Provider error. Check the destination before retrying.")
        )
    return r.json()


def stage(sid, name, grant, url, method, data, summary):
    if sum(k[0] == sid for k in apps.reviews) >= 15 or len(apps.reviews) >= 500:
        raise HTTPException(429, "Too many pending reviews.")
    key = secrets.token_urlsafe(32)
    apps.reviews[sid, key] = (time.monotonic() + 300, name, grant, url, method, data)
    return {"key": key, "summary": summary}


async def confirm(sid, key, client):
    entry = apps.reviews.pop((sid, key), None)
    if not entry or apps.tokens.get((sid, entry[1])) is not entry[2]:
        raise HTTPException(
            409, "Review expired or already used. Check the destination before starting again."
        )
    _, name, grant, url, method, data = entry
    result = await request(client, grant, url, method, json=data)
    if name == "gmail":
        return {"receipt": "Gmail accepted message " + result["id"]}
    return {
        "receipt": "Pushed commit " + result["commit"]["sha"][:10],
        "url": result["commit"]["html_url"],
    }


async def gmail(sid, t, grant, client):
    async def read(mid, full=False):
        m = await request(
            client,
            grant,
            MAIL + "/messages/" + mid,
            params={"format": "full" if full else "metadata"},
        )
        p = m["payload"]
        h = {a["name"].lower(): a["value"] for a in p["headers"]}
        return {
            "id": mid,
            "sender": h.get("from", ""),
            "title": h.get("subject", "(no subject)"),
            "date": h.get("date", ""),
            "body": (content(p)[:60000] or "[No inline text]") if full else m.get("snippet", ""),
        }

    if t.op == "inbox":
        data = await request(
            client,
            grant,
            MAIL + "/messages",
            params={
                "q": t.query or "in:inbox",
                "maxResults": 8,
                **({"pageToken": t.key} if t.key else {}),
            },
        )
        return {
            "items": await asyncio.gather(*(read(m["id"]) for m in data.get("messages", []))),
            "next": data.get("nextPageToken", ""),
        }
    if t.op == "read" and re.fullmatch("[a-zA-Z0-9_-]+", t.key):
        return await read(t.key, True)
    if (
        t.op != "mail"
        or not re.fullmatch(r"[a-zA-Z0-9_+.'%-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", t.to)
        or re.search(r"[\x00-\x1f]", t.subject)
        or not t.subject.strip()
        or not t.body.strip()
    ):
        raise HTTPException(400, "Enter one email address, a subject and a message.")
    sender = (await request(client, grant, MAIL + "/profile"))["emailAddress"]
    msg = EmailMessage(policy=SMTP)
    msg["From"] = sender
    msg["To"] = t.to
    msg["Subject"] = t.subject
    msg.set_content(t.body)
    return stage(
        sid,
        "gmail",
        grant,
        MAIL + "/messages/send",
        "POST",
        {"raw": base64.urlsafe_b64encode(msg.as_bytes()).decode()},
        f"From  {sender}\nTo  {t.to}\nSubject  {t.subject}\n\n{t.body}",
    )


async def github(sid, t, grant, client):
    if t.op == "repos":
        data = await request(
            client, grant, GH + "/user/repos", params={"sort": "pushed", "per_page": 60}
        )
        return {"items": [{"repo": r["full_name"], "branch": r["default_branch"]} for r in data]}
    if not re.fullmatch(r"[\w-]+/[\w.-]+", t.repo) or t.repo.endswith(("/.", "/..")):
        raise HTTPException(400, "Use owner/repository.")
    base = GH + "/repos/" + t.repo
    if t.op == "branches":
        data = await request(client, grant, base + "/branches", params={"per_page": 100})
        return {"items": [r["name"] for r in data]}
    if not t.branch.strip() or (t.path and not safe_path(t.path)):
        raise HTTPException(400, "Check branch and file path. Keep credentials out of RouteForge.")
    url = base + "/contents/" + quote(t.path)
    file = await request(client, grant, url, params={"ref": t.branch}, optional=True)
    if isinstance(file, list):
        if t.op != "file":
            raise HTTPException(400, "Choose a file.")
        return {
            "items": [
                {"path": f["path"], "type": f["type"]}
                for f in file
                if f["type"] in ("file", "dir") and safe_path(f["path"])
            ]
        }
    old = ""
    if file:
        if file.get("type") != "file" or file["size"] > 40000 or file.get("encoding") != "base64":
            raise HTTPException(400, "Choose a UTF-8 text file under 40 KB.")
        try:
            old = base64.b64decode(file["content"]).decode()
        except UnicodeError:
            raise HTTPException(400, "Choose UTF-8 text.") from None
        if "\0" in old:
            raise HTTPException(400, "Binary file.")
    sha = file["sha"] if file else ""
    if t.op == "file":
        if not file:
            raise HTTPException(404, "File unavailable. Check the branch and path.")
        return {"body": old, "sha": sha}
    if (
        not t.path
        or t.path.lower().startswith(".github/workflows/")
        or not t.subject.strip()
        or not t.body.strip()
        or len(t.body.encode()) > 40000
    ):
        raise HTTPException(
            400, "Enter a non-workflow file path, commit message and text up to 40 KB."
        )
    if t.sha != sha:
        raise HTTPException(
            409, "Version mismatch. Load the file first to avoid overwriting changes."
        )
    body = t.body
    if "\r\n" in old and "\n" not in old.replace("\r\n", ""):
        body = body.replace("\r\n", "\n").replace("\n", "\r\n")
    if len(body.encode()) > 40000 or "\0" in body:
        raise HTTPException(400, "Use plain text up to 40 KB.")
    if old == body:
        raise HTTPException(400, "No changes to commit.")
    data = {
        "message": t.subject,
        "branch": t.branch,
        "content": base64.b64encode(body.encode()).decode(),
    }
    if sha:
        data["sha"] = sha
    diff = "".join(
        line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
        for line in difflib.unified_diff(
            old.splitlines(True),
            body.splitlines(True),
            fromfile="a/" + t.path if sha else "/dev/null",
            tofile="b/" + t.path,
        )
    )
    return stage(
        sid, "github", grant, url, "PUT", data, f"{t.repo} · {t.branch}\n{t.subject}\n\n{diff}"
    )


async def linkedin(t, grant, client):
    scopes = os.getenv("LINKEDIN_APPROVED_SCOPES", "").split()
    if t.op == "self":
        data = await request(client, grant, LI + "/v2/userinfo")
    elif t.op == "person":
        if "r_basicprofile" not in scopes or not re.fullmatch(r"[\w-]+", t.query):
            raise HTTPException(
                403,
                "Partner access and an app-specific member ID are required. Use authorized profile text instead.",
            )
        data = await request(client, grant, LI + "/v2/people/(id:" + t.query + ")")
    else:
        if "rw_organization_admin" not in scopes:
            raise HTTPException(
                403,
                "LinkedIn organization access is required. Use authorized company text instead.",
            )
        match = re.fullmatch(r"(?:https://(?:www\.)?linkedin\.com/company/)?([\w-]+)/?", t.query)
        if not match:
            raise HTTPException(400, "Enter a LinkedIn company URL or slug.")
        result = await request(
            client,
            grant,
            LI + "/rest/organizations",
            params={"q": "vanityName", "vanityName": match[1]},
            headers={
                "LinkedIn-Version": os.getenv("LINKEDIN_VERSION", "202606"),
                "X-Restli-Protocol-Version": "2.0.0",
            },
        )
        if not result.get("elements"):
            raise HTTPException(404, "No matching company.")
        data = result["elements"][0]
    return {
        "fields": {
            k: data[k]
            for k in (
                "name",
                "given_name",
                "family_name",
                "locale",
                "localizedName",
                "localizedFirstName",
                "localizedLastName",
                "localizedHeadline",
                "headline",
                "vanityName",
                "localizedDescription",
                "localizedWebsite",
                "industries",
                "staffCountRange",
                "primaryOrganizationType",
            )
            if data.get(k)
        }
    }


async def operate(sid, buf, client):
    apps.sweep()
    t = Task.model_validate_json(buf)
    if t.op == "confirm":
        return await confirm(sid, t.key, client)
    for name, ops in (
        ("gmail", ("inbox", "read", "mail")),
        ("github", ("repos", "branches", "file", "commit")),
        ("linkedin", ("self", "company", "person")),
    ):
        if t.op in ops:
            grant = apps.tokens.get((sid, name))
            if not grant:
                raise HTTPException(403, "Connect " + name + " first.")
            if name == "gmail":
                return await gmail(sid, t, grant, client)
            if name == "github":
                return await github(sid, t, grant, client)
            return await linkedin(t, grant, client)
    raise HTTPException(400, "Unknown operation.")
