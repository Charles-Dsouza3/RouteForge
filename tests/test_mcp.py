import asyncio

import pytest

from assistant.host import ask, connect
from eval.replay import TASKS, Replay
from eval.router_eval import synthesis
from llm.providers import Reply
from mcp_servers import github_server as github
from mcp_servers import gmail_server as gmail
from mcp_servers import notes_server as notes


def test_notes(tmp_path, monkeypatch):
    monkeypatch.setattr(notes, "ROOT", tmp_path)
    notes.write_note("test.md", "#blue")
    notes.write_note("test.md", " sky", True)
    assert notes.search_notes("#blue") == notes.recent_notes() == ["test.md"]
    assert notes.read_note("test.md") == "#blue sky"
    with pytest.raises(FileExistsError):
        notes.write_note("test.md", "overwrite")
    for name in ["../test.md", "a.txt:stream", "CON.txt", "a.bin", "C:/a.md"]:
        with pytest.raises(ValueError):
            notes.write_note(name, "bad")


def test_fixtures(monkeypatch):
    for mod in [github, gmail]:
        monkeypatch.setattr(mod, "mock", True)
    assert gmail.list_threads("Beacon") == ["t1"]
    assert gmail.search_messages("CI status")[0]["id"] == "m2"
    assert gmail.plain({"parts": [{"mimeType": "text/plain", "body": {"data": "SGk"}}]}) == "Hi"
    repo = github.repositories("beacon")[0]
    assert "README.md" in github.tree(repo)
    assert github.activity(repo, "pulls")[0]["number"] == 8
    assert github.activity(repo, "commits")[0]["sha"]
    with pytest.raises(ValueError):
        github.read_file(repo, "../secrets")


def test_mcp_roundtrip():
    async def exercise():
        async with connect(True) as tools:
            assert len(tools) == 10 and "notes__write_note" not in tools
            for task in TASKS:
                assert (await synthesis(task, Replay(), tools))["passed"]
        async with connect(True, True) as tools:

            async def write(*args):
                return Reply(
                    tool_calls=[
                        {
                            "function": {
                                "name": "notes__write_note",
                                "arguments": '{"name":"x.md","text":"no"}',
                            }
                        }
                    ]
                )

            with pytest.raises(PermissionError):
                await ask("test", write, tools)

    asyncio.run(exercise())
