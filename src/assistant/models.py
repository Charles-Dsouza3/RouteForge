"""Server-side model catalog and bounded failover for web requests."""

import base64
import os
import re

import httpx2 as http
from starlette.exceptions import HTTPException

from llm.config import Config
from llm.providers import Session
from llm.router import route

MODELS = {
    "qwen": ("groq", "qwen/qwen3.8-27b"),
    "oss": ("groq", "openai/gpt-oss-120b"),
    "ultra": ("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free"),
    "vision": ("openrouter", "nvidia/nemotron-3.5-super-vl:free"),
    "flint": ("openrouter", "recursive/flint-v1.1:free"),
    "nemotron": ("openrouter", "nvidia/nemotron-3.5-lightning:free"),
    "gemma": ("openrouter", "google/gemma-4-26b-a4b-it:free"),
    "glm": ("openrouter", "z-ai/glm-5.3:free"),
    "gemma31": ("openrouter", "google/gemma-4-31b-it:free"),
}


def capabilities():
    return {
        "groq": bool(os.getenv("GROQ_API_KEY")),
        "openrouter": bool(os.getenv("OPENROUTER_API_KEY")),
        "cloudflare": bool(
            os.getenv("CLOUDFLARE_API_TOKEN") and os.getenv("CLOUDFLARE_ACCOUNT_ID")
        ),
    }


def targets(p):
    if p.pages:
        if p.mode != "chat" or p.model not in ("auto", "vision"):
            raise HTTPException(400, "Use Chat with Auto or Vision for documents.")
        return ["vision"]
    if p.model != "auto":
        return [p.model]
    if (
        p.mode == "agent"
        and p.repo
        or p.mode != "store"
        and re.search(
            r"(?i)\b(code|coding|python|javascript|typescript|debug|refactor|implement|unit tests?|pull request|stack trace|sql query|write a function)\b",
            p.question,
        )
    ):
        return ["flint", "ultra", "oss", "nemotron"]
    if (
        p.mode == "agent"
        or route(p.question, benchmark=True).tier == "big"
        or re.search(
            r"(?i)\b(prove|analy[sz]e|evaluate|derive|solve|architecture|strategy|complex)\b",
            p.question,
        )
    ):
        return ["ultra", "oss", "nemotron"]
    return ["qwen", "nemotron", "ultra", "oss"]


class Router:
    def __init__(self, p, client):
        requested = targets(p)
        self.options = [name for name in requested if capabilities()[MODELS[name][0]]]
        if not self.options:
            raise HTTPException(
                503, MODELS[requested[0]][0].title() + " is not configured on the server."
            )
        self.client = client
        self.fallback = p.model == "auto" and not p.pages
        self.used = []

    async def __call__(self, messages, tools=None):
        while self.options:
            provider, model = MODELS[self.options[0]]
            config = Config(provider=provider, small=model, big=model)
            try:
                reply = await Session(
                    config,
                    "small",
                    self.client,
                    fallback=False,
                    retries=1 if len(self.options) > 1 else 2,
                )(messages, tools)
            except RuntimeError:
                if len(self.options) == 1:
                    raise
                self.options.pop(0)
                continue
            if model not in self.used:
                self.used.append(model)
            return reply


def multimodal(q, pages):
    if not pages:
        return q
    result = [{"type": "text", "text": q}]
    for page in pages:
        head, _, data = page.partition(",")
        if head != "data:image/jpeg;base64":
            raise HTTPException(400, "Expected a rendered document page.")
        try:
            decoded = base64.b64decode(data, validate=True)
        except ValueError:
            decoded = b""
        if not decoded.startswith(b"\xff\xd8\xff"):
            raise HTTPException(400, "Invalid image.")
        result.append({"type": "image_url", "image_url": {"url": page}})
    return result


async def generate(prompt, client):
    if not capabilities()["cloudflare"]:
        raise HTTPException(
            503, "Cloudflare Workers AI needs an account ID and API token on Render."
        )
    account = os.environ["CLOUDFLARE_ACCOUNT_ID"]
    if not re.fullmatch(r"[a-zA-Z0-9]+", account) or not prompt.strip():
        raise HTTPException(400, "Check the image prompt and account configuration.")
    try:
        r = await client.post(
            f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/black-forest-labs/flux-1-schnell",
            headers={"Authorization": "Bearer " + os.environ["CLOUDFLARE_API_TOKEN"]},
            json={"prompt": prompt, "steps": 4},
            timeout=60,
        )
        if r.status_code == 429:
            raise HTTPException(429, "Cloudflare image quota reached. Try later.")
        r.raise_for_status()
        data = r.json()["result"]["image"]
        raw = base64.b64decode(data, validate=True)
        if raw.startswith(b"\xff\xd8\xff"):
            mime = "jpeg"
        elif raw.startswith(b"\x89PNG"):
            mime = "png"
        else:
            raise ValueError
        return {"image": f"data:image/{mime};base64," + data}
    except (ValueError, KeyError, TypeError, http.HTTPError):
        raise HTTPException(
            502, "Cloudflare could not generate the image. Check Workers AI access and quota."
        ) from None
