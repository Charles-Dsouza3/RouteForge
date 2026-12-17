"""Both backends implement the OpenAI-compatible chat protocol."""

import asyncio
import json
import os
import random
from dataclasses import dataclass, field

import httpx2 as http
from pydantic import BaseModel, Field

from .config import Config

ENDPOINTS = {
    "ollama": "http://127.0.0.1:11434/v1/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}


class Reply(BaseModel):
    content: str = ""
    tool_calls: list[dict] = Field(default_factory=list)


@dataclass
class Session:
    config: Config
    tier: str
    client: http.AsyncClient
    fallback: bool = True
    attempts: list = field(default_factory=list)
    tokens: int | None = None

    async def __call__(self, messages, tools=None):
        p = self.config.provider
        headers = {}
        if p == "openrouter":
            if not (key := os.getenv("OPENROUTER_API_KEY")):
                raise ValueError("Set OPENROUTER_API_KEY")
            headers["Authorization"] = "Bearer " + key
        tiers = [self.tier]
        if self.fallback and self.config.small != self.config.big:
            tiers.append("big" if self.tier == "small" else "small")
        for tier in tiers:
            model = getattr(self.config, tier)
            payload = {
                "model": model,
                "messages": messages,
                "temperature": 0,
                "max_tokens": 2048,
                "stream": False,
            }
            if tools:
                payload["tools"] = tools
            for retry in range(3):
                delay = 0
                record = {"model": model}
                self.attempts.append(record)
                try:
                    response = await self.client.post(ENDPOINTS[p], headers=headers, json=payload)
                    record["status"] = response.status_code
                    if response.is_success:
                        data = response.json()
                        if (usage := (data.get("usage") or {}).get("total_tokens")) is not None:
                            self.tokens = (self.tokens or 0) + usage
                        message = data["choices"][0]["message"]
                        if not (message.get("content") or "").strip() and not (
                            tools and message.get("tool_calls")
                        ):
                            record["status"] = "empty response"
                            if self.fallback and len(tiers) > 1:
                                break
                            raise ValueError("Empty response")
                        self.tier = tier
                        return Reply(
                            content=message.get("content") or "",
                            tool_calls=message.get("tool_calls") or [],
                        )
                    if response.status_code not in (404, 408, 429) and response.status_code < 500:
                        raise RuntimeError(
                            f"{p} rejected {model}: HTTP {response.status_code}. Check credentials and model tool support."
                        )
                    hint = response.headers.get("retry-after", "")
                    if hint.isdigit():
                        delay = int(hint)
                except http.TransportError as exc:
                    record["status"] = type(exc).__name__
                except (KeyError, ValueError, IndexError, TypeError):
                    record["status"] = "invalid reply"
                if delay > 10:
                    break
                if retry < 2:
                    await asyncio.sleep(max(delay, 0.5 * 2**retry + random.random() * 0.25))
        raise RuntimeError(
            f"{p} unavailable or rate limited. Retry later. {json.dumps(self.attempts)}"
        )
