import os
from typing import Literal

from pydantic import BaseModel, model_validator


class Config(BaseModel):
    provider: Literal["ollama", "openrouter", "groq"] = "ollama"
    small: str = "qwen3:4b"
    big: str = "qwen3:14b"

    @model_validator(mode="after")
    def free_only(self):
        if not self.small or not self.big:
            raise ValueError("Configure both model IDs")
        if self.provider == "openrouter" and not all(
            m.endswith(":free") or m == "openrouter/free" for m in (self.small, self.big)
        ):
            raise ValueError("Only OpenRouter :free IDs allowed")
        if self.provider == "ollama" and any("cloud" in m.lower() for m in (self.small, self.big)):
            raise ValueError("Use local models")
        return self

    @classmethod
    def load(cls, provider=None):
        p = provider or os.getenv("PROVIDER", "ollama")
        return cls(
            provider=p,
            small=os.getenv(p.upper() + "_SMALL", "qwen3:4b" if p == "ollama" else ""),
            big=os.getenv(p.upper() + "_BIG", "qwen3:14b" if p == "ollama" else ""),
        )
