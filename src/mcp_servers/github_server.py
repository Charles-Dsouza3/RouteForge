import json
import os
import re
from pathlib import Path
from typing import Literal
from urllib.parse import quote

import httpx2 as http
from mcp.server import MCPServer

server = MCPServer("github")
mock = os.getenv("GITHUB_MODE", "fixture") != "live"


def fixture():
    return json.loads(Path("data/fixtures/github.json").read_text())


def get(path, raw=False, **params):
    headers = {
        "Accept": "application/vnd.github.raw+json" if raw else "application/vnd.github+json"
    }
    if token := os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + token
    r = http.get("https://api.github.com/" + path, params=params, headers=headers, timeout=10)
    r.raise_for_status()
    return r.text[:20000] if raw else r.json()


def base(repo):
    if not re.fullmatch(r"[\w-]+/[\w.-]+", repo) or repo.split("/")[-1] in (".", ".."):
        raise ValueError("Expected owner/repo")
    if mock and repo != fixture()["repo"]:
        raise ValueError("Unknown fixture repository")
    return "repos/" + repo


@server.tool()
def repositories(search: str = "", owner: str = "") -> list[str]:
    """Search repositories or list repos for a public owner or authenticated user."""
    if mock:
        return (
            [fixture()["repo"]]
            if search.lower() in fixture()["repo"] and fixture()["repo"].startswith(owner)
            else []
        )
    if owner and not re.fullmatch(r"[\w-]+", owner):
        raise ValueError("Invalid owner")
    if search:
        rows = get(
            "search/repositories", q=search + (" user:" + owner if owner else ""), per_page=10
        )["items"]
    else:
        rows = get(
            f"users/{owner}/repos"
            if owner
            else ("user/repos" if os.getenv("GITHUB_TOKEN") else "repositories"),
            per_page=10,
        )
    return [r["full_name"] for r in rows[:10]]


@server.tool()
def tree(repo: str) -> list[str]:
    """First 200 paths on the default branch."""
    prefix = base(repo)
    if mock:
        return list(fixture()["files"])
    return [x["path"] for x in get(prefix + "/git/trees/HEAD", recursive=1)["tree"][:200]]


@server.tool()
def read_file(repo: str, path: str = "") -> str:
    """Read a text file. Empty path returns the README."""
    prefix = base(repo)
    if path and any(part in ("", ".", "..") for part in path.split("/")):
        raise ValueError("Invalid path")
    if mock:
        return fixture()["files"][path or "README.md"]
    return get(prefix + ("/contents/" + quote(path) if path else "/readme"), True)


@server.tool()
def activity(repo: str, kind: Literal["issues", "pulls", "commits"]) -> list[dict]:
    """Recent issues, pull requests or commits."""
    prefix = base(repo)
    if mock:
        return fixture()[kind]
    return [
        (
            {"sha": x["sha"], "message": x["commit"]["message"][:500]}
            if kind == "commits"
            else {"number": x["number"], "title": x["title"]}
        )
        for x in get(prefix + "/" + kind, per_page=20)
        if kind != "issues" or "pull_request" not in x
    ][:10]


if __name__ == "__main__":
    server.run()
