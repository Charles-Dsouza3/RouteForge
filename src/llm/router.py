import os
import re
from dataclasses import dataclass

RULES = {
    "analytics": r"join|rank|running|revenue|average|group by|by status|by month|each|multiple|between|at least|never|no orders|who placed|units in",
    "reasoning": r"explain|debug|compare|why|reason|diagnose|implement|refactor|synthesize|trade.off|then|code|plan",
    "sources": r"\w+\.md|gmail|email|notes?|github|repo|readme|issues?",
}


@dataclass(frozen=True)
class Route:
    tier: str
    reason: str


def route(prompt, task="ask", model=None, no_route=False, benchmark=False):
    override = model or ("small" if no_route else None)
    if not benchmark:
        override = override or os.getenv(task.upper() + "_MODEL") or os.getenv("MODEL")
    if override:
        if override not in {"small", "big"}:
            raise ValueError("Choose small or big")
        return Route(override, "override")
    for reason, pattern in RULES.items():
        if len(re.findall(r"\b(?:" + pattern + r")\b", prompt, re.IGNORECASE)) > int(
            reason == "sources"
        ):
            return Route("big", reason)
    return Route("big", "length") if len(prompt.split()) > 35 else Route("small", "simple")
