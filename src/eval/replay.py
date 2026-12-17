"""Scripted protocol inputs for offline integration tests. Never used as a model."""

import json
from pathlib import Path

from llm.providers import Reply

SQL = json.loads(Path("data/fixtures/replay.json").read_text())
TASKS = [
    (
        "Read release.md and the demo/beacon README. Who approves and which Python version is required?",
        [
            ("notes__read_note", {"name": "release.md"}),
            ("github__read_file", {"repo": "demo/beacon"}),
        ],
        ["Noor", "3.11"],
    ),
    (
        "Compare Gmail message m2 with demo/beacon issues. Identify the failing test and platform.",
        [
            ("gmail__read_message", {"message_id": "m2"}),
            ("github__activity", {"repo": "demo/beacon", "kind": "issues"}),
        ],
        ["cache", "Windows"],
    ),
    (
        "Read Gmail message m1 and release.md then explain the Beacon launch plan including owner, day and approver.",
        [
            ("gmail__read_message", {"message_id": "m1"}),
            ("notes__read_note", {"name": "release.md"}),
        ],
        ["Mira", "Friday", "Noor"],
    ),
    (
        "Summarize the required pre-release command from the demo/beacon README.",
        [("github__read_file", {"repo": "demo/beacon"})],
        ["pytest"],
    ),
]


class Replay:
    tokens = None

    def __init__(self):
        self.attempts = []

    async def __call__(self, messages, tools=None):
        self.attempts.append({"model": "scripted replay"})
        question = messages[1]["content"]
        if not tools:
            return Reply(content=SQL[question])
        calls = next(c for q, c, _ in TASKS if q == question)
        if len(messages) == 2:
            return Reply(
                tool_calls=[
                    {
                        "id": str(i),
                        "type": "function",
                        "function": {"name": name, "arguments": json.dumps(args)},
                    }
                    for i, (name, args) in enumerate(calls)
                ]
            )
        return Reply(
            content=" ".join(
                f"[{name}] {msg['content']}" for (name, _), msg in zip(calls, messages[3:])
            )
        )
