"""Same-origin JSON API. Public responses never serialize CLI traces or generated SQL."""

import asyncio
import os
import re
import time
from collections import deque
from contextlib import asynccontextmanager
from typing import Literal
from uuid import UUID

import httpx2 as http
from pydantic import BaseModel, Field, ValidationError
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.routing import Route

from assistant import workspace as ws
from assistant.agent_tools import perform
from eval.replay import SQL, Replay
from llm.config import Config
from llm.providers import Session
from llm.router import route
from sql_agent.agent import answer
from sql_agent.guardrails import Blocked, check_prompt


class Login(BaseModel):
    name: str = Field(pattern=r"^[a-zA-Z0-9_-]{3,32}$")
    password: str = Field(min_length=12, max_length=128)


class RequestData(BaseModel):
    chat: UUID | None = None
    question: str = Field(default="", max_length=5000)
    mode: Literal["chat", "agent", "store"] = "chat"
    repo: str = Field(default="", max_length=160)
    title: str = Field(default="", max_length=100)
    body: str = Field(default="", max_length=12000)


@asynccontextmanager
async def lifespan(app):
    async with http.AsyncClient(timeout=35, trust_env=False) as client:
        yield {"client": client}


def send(data, status=200):
    return JSONResponse(
        data,
        status_code=status,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


slots = asyncio.Semaphore(3)
login_lock = asyncio.Semaphore(2)
recent = deque()
attempts = deque()


def limit(bucket, n):
    now = time.monotonic()
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= n:
        raise HTTPException(429, "Too many requests. Try again in a minute.")
    bucket.append(now)


def store_text(question, report):
    if not report.rows:
        return "No matching records in the sample store."
    if question == "Show paid revenue in cents.":
        return f"Paid orders total {report.rows[0][0]:,} cents."

    def label(key, i):
        if re.fullmatch("[A-Za-z_ ]{1,60}", key):
            return key.replace("_", " ").capitalize()
        return "Result" if len(report.columns) == 1 else f"Value {i + 1}"

    def cell(v):
        return str(v if v is not None else "Unknown").replace("|", " ").replace("\n", " ")

    labels = [label(c, i) for i, c in enumerate(report.columns)]
    if len(report.rows) == len(labels) == 1:
        return f"{labels[0]}: **{cell(report.rows[0][0])}**"
    table = [labels, ["---"] * len(labels), *report.rows[:40]]
    return "\n".join("| " + " | ".join(map(cell, row)) + " |" for row in table) + (
        "\n\nShowing the first 40 results." if len(report.rows) > 40 else ""
    )


async def respond(p, previous, client):
    q = p.question.strip()
    if not q:
        raise HTTPException(400, "Enter a question.")
    decision = route(q, model="big" if p.mode == "agent" else None, benchmark=True)
    session = (
        Replay()
        if p.mode == "store" and q in SQL
        else Session(Config.load("openrouter"), decision.tier, client)
    )
    sources = []
    history = [{"role": m["role"], "content": m["content"][:3000]} for m in previous[-12:]]
    if p.mode == "store":
        check_prompt(q)
        result = await answer(q, session)
        text = store_text(q, result)
        sources = ["Sample store"]
    elif p.mode == "agent":
        context = "\n".join(m["role"] + ": " + m["content"] for m in history[-4:])
        prompt = f"Context: {context}\nTask: {q}\nConnected public repository: {p.repo or 'none'}. Inspect the connected data. You may propose code in fenced blocks. Never claim to have executed or saved changes."
        text, sources = await perform(client, session, prompt, p.repo, p.body)
    else:
        reply = await session(
            [
                {
                    "role": "system",
                    "content": "You are RouteForge, a helpful conversational assistant. Answer directly in the user's language. Format code as Markdown. Never claim to have live web access or to have performed external actions.",
                },
                *history,
                {"role": "user", "content": q},
            ]
        )
        text = reply.content.strip()
    if not text:
        raise HTTPException(502, "The model returned an empty response. Please retry.")
    return [
        {"role": "user", "content": q},
        {"role": "assistant", "content": text[:16000], "sources": sources},
    ]


async def dispatch(request):
    action = request.path_params["action"]
    if action == "health":
        return send({"status": "ok", "live": bool(os.getenv("OPENROUTER_API_KEY"))})
    if (
        request.method != "POST"
        or request.headers.get("content-type", "").split(";")[0] != "application/json"
    ):
        raise HTTPException(415, "JSON required.")
    if request.headers.get("origin") not in (
        None,
        "https://routeforge-pied.vercel.app",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ):
        raise HTTPException(403, "Invalid origin.")
    buf = bytearray()
    async for part in request.stream():
        if len(buf) + len(part) > 72000:
            raise HTTPException(413, "Request too large.")
        buf.extend(part)
    if action in ("signup", "login"):
        limit(attempts, 25)
        login = Login.model_validate_json(buf)
        async with login_lock:
            token, user = await asyncio.to_thread(
                ws.authenticate, login.name, login.password, action == "signup"
            )
        response = send(await asyncio.to_thread(ws.listing, user))
        response.set_cookie(
            ws.COOKIE, token, max_age=604800, secure=True, httponly=True, samesite="lax"
        )
        return response
    user = await asyncio.to_thread(ws.identity, request.cookies.get(ws.COOKIE), action == "logout")
    if action == "logout":
        response = send({})
        response.delete_cookie(ws.COOKIE, secure=True, httponly=True)
        return response
    if action == "session":
        return send(await asyncio.to_thread(ws.listing, user) if user else {"user": None})
    if not user:
        raise HTTPException(401, "Sign in to continue.")
    if action == "close-account":
        login = Login.model_validate_json(buf)
        if login.name != user:
            raise HTTPException(403, "Invalid account.")
        await asyncio.to_thread(ws.close_account, user, login.password)
        response = send({})
        response.delete_cookie(ws.COOKIE, secure=True, httponly=True)
        return response
    p = RequestData.model_validate_json(buf)
    if action in ("read", "delete") and p.chat:
        return send(
            {"messages": await asyncio.to_thread(ws.history, user, p.chat, action == "delete")}
        )
    if action in ("save-note", "read-note", "delete-note") and p.title.strip():
        return send(
            {
                "body": await asyncio.to_thread(
                    ws.note,
                    user,
                    p.title,
                    p.body if action == "save-note" else None,
                    action == "delete-note",
                )
            }
        )
    if action != "run":
        raise HTTPException(404, "Not found.")
    if slots.locked():
        raise HTTPException(429, "All models are busy. Please retry shortly.")
    limit(recent, 10)
    async with slots, asyncio.timeout(80):
        previous = await asyncio.to_thread(ws.history, user, p.chat)
        if len(previous) >= 120:
            raise HTTPException(409, "Start a new chat to continue.")
        if p.title:
            p.body = await asyncio.to_thread(ws.note, user, p.title)
        turn = await respond(p, previous, request.state.client)
        key = await asyncio.to_thread(ws.save, user, p.chat, previous, turn)
        return send({"chat": key, "turn": turn})


async def endpoint(request):
    try:
        return await dispatch(request)
    except HTTPException as e:
        return send({"error": e.detail}, e.status_code)
    except ValidationError:
        return send({"error": "Check the input length and format."}, 400)
    except Blocked:
        return send({"error": "Only read-only store questions are supported."}, 400)
    except TimeoutError:
        return send({"error": "The model took too long. Please retry."}, 504)
    except Exception as exc:  # noqa: BLE001
        while isinstance(exc, BaseExceptionGroup):
            exc = exc.exceptions[0]
        if isinstance(exc, RuntimeError) and "429" in str(exc):
            return send({"error": "The free model quota is busy. Try again later."}, 429)
        print("Request failed", request.path_params["action"], type(exc).__name__, flush=True)
        return send(
            {"error": "The service could not complete this request. Please retry shortly."}, 502
        )


app = Starlette(
    routes=[Route("/api/{action}", endpoint, methods=["GET", "POST"])], lifespan=lifespan
)
