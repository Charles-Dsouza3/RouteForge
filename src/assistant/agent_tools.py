"""Per-request MCP capabilities. No account credentials are offered to the model."""

import re
from urllib.parse import quote

from mcp import Client
from mcp.server import MCPServer
from starlette.exceptions import HTTPException

from .host import ask


async def perform(client, session, prompt, repo, material):
    server = MCPServer("workspace")
    if repo:
        if not re.fullmatch(r"[\w-]+/[\w.-]+", repo) or repo.endswith(("/.", "/..")):
            raise HTTPException(400, "Use owner/repository.")

        async def fetch(path, raw=False):
            async with client.stream(
                "GET",
                "https://api.github.com/repos/" + repo + "/" + path,
                headers={
                    "Accept": "application/vnd.github.raw+json"
                    if raw
                    else "application/vnd.github+json"
                },
            ) as response:
                response.raise_for_status()
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > 1000000:
                        raise ValueError("File too large")
                return data.decode("utf8")

        @server.tool()
        async def repository_tree() -> list[str]:
            """List files on the connected repository's default branch."""
            import json

            return [
                f["path"]
                for f in json.loads(await fetch("git/trees/HEAD?recursive=1"))["tree"][:300]
            ]

        @server.tool()
        async def repository_file(path: str = "") -> str:
            """Read a file from the connected public repository. Empty path gives README."""
            if path and any(p in {"", ".", ".."} for p in path.split("/")):
                raise ValueError("Invalid path")
            return (await fetch("contents/" + quote(path) if path else "readme", True))[:11500]

        @server.tool()
        async def open_issues() -> list[str]:
            """Read recent open issue and pull request titles."""
            import json

            return [
                str(i["number"]) + " " + i["title"]
                for i in json.loads(await fetch("issues?per_page=15"))
            ]

    if material:

        @server.tool()
        def attachment() -> str:
            """Read only the note or text file attached by this user."""
            return material

    if not material and not repo:
        raise HTTPException(400, "Connect a public repo, note or text file first.")
    async with Client(server) as mcp:
        tools = {t.name: (mcp, t) for t in (await mcp.list_tools()).tools}
        result = await ask(prompt, session, tools)
    text = re.sub(
        r"\[(repository_tree|repository_file|open_issues|attachment)\]", "", result["answer"]
    ).strip()
    return text, list(
        dict.fromkeys(
            {
                "repository_tree": "File tree",
                "repository_file": "Repository file",
                "open_issues": "Issues",
                "attachment": "Attachment",
            }[s]
            for s in result["sources"]
        )
    )
