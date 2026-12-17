"""Public single-worker API. Only synthetic data is visible to the model."""

import asyncio
import json
import os
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import httpx2 as http
from pydantic import BaseModel, Field, ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route as Endpoint

from assistant.host import ask, connect
from eval.replay import SQL, TASKS, Replay
from llm.config import Config
from llm.providers import Session
from llm.router import route
from sql_agent.agent import answer
from sql_agent.guardrails import Blocked, check_prompt


class Prompt(BaseModel):
    question: str = Field(min_length=2, max_length=600)
    task: Literal["sql", "ask"]
    tier: Literal["small", "big", "auto"] = "auto"
    live: bool = False


@asynccontextmanager
async def lifespan(app):
    async with (
        connect(offline=True) as tools,
        http.AsyncClient(timeout=35, trust_env=False) as client,
    ):
        yield {"tools": tools, "client": client}


def configured():
    return bool(os.getenv("OPENROUTER_API_KEY"))


async def health(request):
    return JSONResponse(
        {"status": "ok", "live": configured()}, headers={"Cache-Control": "no-store"}
    )


async def benchmark(request):
    report = json.loads(Path("reports/benchmark_results.json").read_text())
    return JSONResponse(
        {
            "label": report["label"],
            "runs": {name: r["summary"] for name, r in report["runs"].items()},
        }
    )


recent = deque()
slots = asyncio.Semaphore(3)


def error(message, status=400):
    return JSONResponse({"error": message}, status_code=status)


async def run(request: Request):
    start = time.monotonic()
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        return error("Expected JSON", 415)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 4096:
            return error("Request too large", 413)
        body.extend(chunk)
    try:
        p = Prompt.model_validate_json(body)
    except ValidationError:
        return error("Use a question of 2 to 600 characters.")
    q = p.question.strip()
    if len(q) < 2:
        return error("Enter a question.")
    if slots.locked():
        return error("All routes are busy. Try again shortly.", 429)
    if p.task == "sql":
        try:
            check_prompt(q)
        except Blocked:
            return error("Only read-only questions about the store are allowed.")
    choice = route(q, p.task, None if p.tier == "auto" else p.tier, benchmark=True)
    if p.live:
        if not configured():
            return error("Live inference is unavailable. Select a replay example.", 503)
        while recent and recent[0] < start - 60:
            recent.popleft()
        if len(recent) >= 5:
            return error("Live request limit reached. Try again in a minute.", 429)
        recent.append(start)
        session = Session(Config.load("openrouter"), choice.tier, request.state.client)
    else:
        if q not in (SQL if p.task == "sql" else [t[0] for t in TASKS]):
            return error("Replay supports the examples only. Choose an example or switch to Live.")
        session = Replay()
    try:
        async with slots, asyncio.timeout(55):
            if p.task == "sql":
                result = (await answer(q, session)).model_dump(exclude={"corrections"})
            else:
                result = await ask(q, session, request.state.tools)
    except TimeoutError:
        return error("The model took too long. Try a shorter question.", 504)
    except Exception:  # noqa: BLE001 - keep upstream details out of public errors
        return error("No verified answer returned. Try a different tier or a replay example.", 502)
    return JSONResponse(
        {
            "result": result,
            "tier": getattr(session, "tier", choice.tier),
            "reason": choice.reason,
            "mode": "live" if p.live else "replay",
            "tokens": session.tokens,
            "ms": round((time.monotonic() - start) * 1000, 1),
        },
        headers={"Cache-Control": "no-store"},
    )


app = Starlette(
    routes=[
        Endpoint("/api/health", health),
        Endpoint("/api/benchmark", benchmark),
        Endpoint("/api/run", run, methods=["POST"]),
    ],
    lifespan=lifespan,
)
