"""Same-origin JSON API. Public responses never serialize CLI traces or generated SQL."""

import asyncio
import logging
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

from assistant import analytics
from assistant import connections as apps
from assistant import google_login as google
from assistant import workspace as ws
from assistant.actions import operate
from assistant.agent_tools import perform
from assistant.analytics import Column, Source, plan, snapshot
from assistant.models import Router, capabilities, generate, multimodal
from eval.replay import SQL, Replay
from sql_agent.agent import answer
from sql_agent.guardrails import Blocked, check_prompt


class GoogleLogin(BaseModel):
    purpose: Literal["login", "link", "delete", "refresh"]
    password: str = Field(default="", max_length=128)


class Login(BaseModel):
    name: str = Field(pattern=r"^[a-zA-Z0-9_-]{3,32}$")
    password: str = Field(min_length=12, max_length=128)


class RequestData(BaseModel):
    chat: UUID | None = None
    question: str = Field(default="", max_length=5000)
    mode: Literal["chat", "agent", "store"] = "chat"
    model: Literal[
        "auto", "qwen", "oss", "ultra", "vision", "flint", "gemma", "glm", "nemotron", "gemma31"
    ] = "auto"
    columns: list[Column] = Field(default_factory=list, max_length=80)
    pages: list[str] = Field(default_factory=list, max_length=4)
    provider: Literal["gmail", "calendar", "linkedin", "github"] = "gmail"
    repo: str = Field(default="", max_length=160)
    title: str = Field(default="", max_length=100)
    body: str = Field(default="", max_length=12000)


@asynccontextmanager
async def lifespan(app):
    # Never log OAuth callback codes or provider search terms.
    logging.getLogger("uvicorn.access").addFilter(
        lambda record: "/api/oauth-callback" not in record.getMessage()
    )
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    async with http.AsyncClient(timeout=35, trust_env=False) as client:
        check = (
            asyncio.create_task(analytics.probe(client))
            if os.getenv("ANALYST_CHECK_DEMOS") == "1"
            else None
        )
        try:
            yield {"client": client}
        finally:
            if check:
                check.cancel()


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
tool_calls = deque()
images = deque()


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


async def respond(p, previous, client, sid=None):
    q = p.question.strip()
    if not q:
        raise HTTPException(400, "Enter a question.")
    if p.mode == "store":
        check_prompt(q)
    session = Replay() if p.mode == "store" and q in SQL else Router(p, client)
    sources = []
    history = [{"role": m["role"], "content": m["content"][:3000]} for m in previous[-12:]]
    if p.mode == "store":
        result = await answer(q, session)
        text = store_text(q, result)
        sources = ["Sample store"]
    elif p.mode == "agent":
        context = "\n".join(m["role"] + ": " + m["content"] for m in history[-4:])
        prompt = f"Context: {context}\nTask: {q}\nConnected repository: {p.repo or 'none'}. Inspect the connected data. You may propose code in fenced blocks. Never claim to have executed or saved changes."
        text, sources = await perform(
            client,
            session,
            prompt,
            p.repo,
            p.body,
            apps.tokens.get((sid, "github"), (0, None))[1]
            if apps.status(sid)["github"] == "connected"
            else None,
        )
    else:
        reply = await session(
            [
                {
                    "role": "system",
                    "content": "You are RouteForge, a helpful conversational assistant. Answer directly in the user's language. Format code as Markdown. Never claim to have live web access or to have performed external actions.",
                },
                *history,
                {"role": "user", "content": multimodal(q, p.pages)},
            ]
        )
        if p.pages:
            sources = ["Document - " + str(len(p.pages)) + " page(s)"]
        text = reply.content.strip()
    if not text:
        raise HTTPException(502, "The model returned an empty response. Please retry.")
    return [
        {"role": "user", "content": q},
        {
            "role": "assistant",
            "content": text[:16000],
            "sources": sources,
            "model": "Source only"
            if sources == ["README excerpt"]
            else session.used[-1]
            if isinstance(session, Router) and session.used
            else "Auto"
            if isinstance(session, Router)
            else "Verified query",
        },
    ]


async def dispatch(request):
    action = request.path_params["action"]
    sid = ws.digest(request.cookies.get(ws.COOKIE, ""))
    if action == "oauth-callback":
        if request.query_params.get("state", "").startswith("login."):
            return await google.finish(request, sid)
        if not await asyncio.to_thread(ws.identity, request.cookies.get(ws.COOKIE)):
            return send({"error": "Sign in and reconnect."}, 401)
        return await apps.finish(sid, request.query_params, request.state.client)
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
        if len(buf) + len(part) > (3900000 if action == "vision" else 72000):
            raise HTTPException(413, "Request too large.")
        buf.extend(part)
    if action == "google-start":
        limit(attempts, 25)
        payload = GoogleLogin.model_validate_json(buf)
        if payload.purpose != "login":
            owner = await asyncio.to_thread(ws.identity, request.cookies.get(ws.COOKIE))
            if not owner:
                raise HTTPException(401, "Sign in to continue.")
            if payload.purpose == "link":
                async with login_lock:
                    await asyncio.to_thread(ws.check_link, owner, payload.password)
        return google.begin(send, sid, payload.purpose)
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
    access = analytics.allowed(sid, request.cookies.get(analytics.DEMO_COOKIE))
    if action == "logout":
        apps.forget(sid)
        response = send({})
        response.delete_cookie(analytics.DEMO_COOKIE, secure=True, httponly=True)
        response.delete_cookie(ws.COOKIE, secure=True, httponly=True)
        return response
    if action == "session":
        return send(
            {
                **(await asyncio.to_thread(ws.listing, user) if user else {"user": None}),
                "providers": capabilities(),
                "demoAccess": bool(user and access),
            }
        )
    if not user:
        raise HTTPException(401, "Sign in to continue.")
    if action == "close-account":
        login = Login.model_validate_json(buf)
        if login.name != user:
            raise HTTPException(403, "Invalid account.")
        await asyncio.to_thread(ws.close_account, user, login.password)
        apps.forget(sid)
        response = send({})
        response.delete_cookie(analytics.DEMO_COOKIE, secure=True, httponly=True)
        response.delete_cookie(ws.COOKIE, secure=True, httponly=True)
        return response
    if action == "tool":
        limit(tool_calls, 120)
        return send(await operate(sid, buf, request.state.client))
    if action == "snapshot":
        limit(recent, 10)
        async with slots:
            source = Source.model_validate_json(buf)
            if not source.code:
                if not access:
                    raise HTTPException(
                        403,
                        "Sign out and sign back in with the authorized Google account to load demo data.",
                    )
                return send(await analytics.demo(source.engine, request.state.client))
            return send(await asyncio.to_thread(snapshot, user, source))
    p = RequestData.model_validate_json(buf)
    if action == "analysis":
        limit(recent, 10)
        async with slots, asyncio.timeout(65):
            return send(await plan(p, request.state.client))
    if action == "connections":
        return send(apps.status(sid))
    if action == "connect":
        return send({"url": apps.begin(sid, p.provider)})
    if action == "disconnect":
        apps.forget(sid, p.provider)
        return send(apps.status(sid))
    if action == "preview":
        return send(
            {"items": await apps.preview(sid, p.provider, p.question[:160], request.state.client)}
        )
    if action == "rename" and p.chat and p.title.strip():
        await asyncio.to_thread(ws.rename, user, p.chat, p.title.strip())
        return send({})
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
    if action == "image":
        limit(images, 5)
        async with slots:
            return send(await generate(p.question, request.state.client))
    if action == "vision" and not p.pages:
        raise HTTPException(400, "Attach a document.")
    if action not in ("run", "vision"):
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
        turn = await respond(p, previous, request.state.client, sid)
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
        if isinstance(exc, RuntimeError):
            return send(
                {"error": "Model unavailable. Choose Auto or a different model and retry."}, 503
            )
        if isinstance(exc, ValueError):
            return send(
                {
                    "error": "Could not verify an answer. Check the source or specify a file to inspect."
                },
                422,
            )
        print("Request failed", request.path_params["action"], type(exc).__name__, flush=True)
        return send(
            {"error": "The service could not complete this request. Please retry shortly."}, 502
        )


app = Starlette(
    routes=[Route("/api/{action}", endpoint, methods=["GET", "POST"])], lifespan=lifespan
)
