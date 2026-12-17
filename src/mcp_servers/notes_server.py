import os
import re
from pathlib import Path

from mcp.server import MCPServer

server = MCPServer("notes")
ROOT = Path(os.getenv("NOTES_ROOT", "data/notes"))
MAX = 32768


def resolve(name: str):
    if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_. -]{0,100}\.(md|txt)", name) or name.split(".")[
        0
    ].upper() in {
        "CON",
        "PRN",
        "NUL",
        "AUX",
        *[f"{p}{n}" for p in ("COM", "LPT") for n in range(10)],
    }:
        raise ValueError("Use a simple .md or .txt filename")
    path = ROOT / name
    if (
        ROOT.is_symlink()
        or path.is_symlink()
        or path.resolve().parent != ROOT.resolve()
        or (
            path.exists()
            and (not path.is_file() or path.stat().st_nlink != 1 or path.stat().st_size > MAX)
        )
    ):
        raise ValueError("Unsafe or oversized note")
    return path


@server.tool()
def read_note(name: str) -> str:
    """Read one text or Markdown note."""
    return resolve(name).read_text(encoding="utf8")


@server.tool()
def recent_notes() -> list[str]:
    """List the 20 most recently modified notes."""
    return search_notes("")[:20]


@server.tool()
def search_notes(keyword: str) -> list[str]:
    """Find filenames by keyword or #tag in the name or body."""
    found = []
    for entry in ROOT.glob("*"):
        try:
            if keyword.casefold() in (entry.name + " " + read_note(entry.name)).casefold():
                found.append((entry.stat().st_mtime_ns, entry.name))
        except (ValueError, OSError):
            continue
    return [name for _, name in sorted(found, reverse=True)[:100]]


@server.tool()
def write_note(name: str, text: str, append: bool = False) -> str:
    """Create a new note exclusively or append text when append is true."""
    path = resolve(name)
    ROOT.mkdir(parents=True, exist_ok=True)
    data = text.encode()
    if len(data) + (path.stat().st_size if path.exists() else 0) > MAX:
        raise ValueError("32 KiB limit")
    with path.open("ab" if append else "xb") as stream:
        stream.write(data)
    return name


if __name__ == "__main__":
    server.run()
