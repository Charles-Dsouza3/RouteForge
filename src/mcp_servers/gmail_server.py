import base64
import json
import os
import re
from pathlib import Path

import httpx2 as http
from mcp.server import MCPServer

server = MCPServer("gmail")
mock = os.getenv("GMAIL_MODE", "fixture") != "live"
SCOPE = "https://www.googleapis.com/auth/gmail.readonly"


def mail():
    return json.loads(Path("data/fixtures/mail.json").read_text())


def get(resource, **params):
    token = os.getenv("GMAIL_ACCESS_TOKEN")
    if not token:
        raise ValueError("Set GMAIL_ACCESS_TOKEN with " + SCOPE)
    r = http.get(
        "https://gmail.googleapis.com/gmail/v1/users/me/" + resource,
        params=params,
        headers={"Authorization": "Bearer " + token},
        timeout=10,
    )
    r.raise_for_status()
    return r.json()


@server.tool()
def search_messages(query: str) -> list[dict]:
    """Find up to ten Gmail message IDs. Use read_message for contents."""
    if mock:
        return [
            {"id": m["id"], "threadId": m["threadId"]}
            for m in mail()
            if query.casefold() in str(m).casefold()
        ][:10]
    return get("messages", q=query, maxResults=10).get("messages", [])


@server.tool()
def list_threads(query: str = "") -> list[str]:
    """List matching thread IDs."""
    if mock:
        return sorted({m["threadId"] for m in search_messages(query)})
    return [x["id"] for x in get("threads", q=query, maxResults=10).get("threads", [])]


def plain(part):
    if part.get("filename"):
        return ""
    if part.get("mimeType") == "text/plain":
        return base64.urlsafe_b64decode(part.get("body", {}).get("data", "") + "===").decode(
            errors="replace"
        )
    return "\n".join(map(plain, part.get("parts", [])))


@server.tool()
def read_message(message_id: str) -> dict:
    """Read headers and plain text body without attachments."""
    if not re.fullmatch("[a-zA-Z0-9_-]+", message_id):
        raise ValueError("Invalid message ID")
    if mock:
        for m in mail():
            if m["id"] == message_id:
                return m
        raise ValueError("Message not found")
    p = get("messages/" + message_id, format="full")["payload"]
    return {
        "headers": {
            h["name"]: h["value"]
            for h in p["headers"]
            if h["name"].lower() in {"subject", "from", "to", "date"}
        },
        "body": plain(p)[:20000],
    }


if __name__ == "__main__":
    server.run()
