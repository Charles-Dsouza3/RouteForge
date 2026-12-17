import json
import math
import statistics
import time
from pathlib import Path

import httpx2 as http

from assistant.host import ask, connect
from llm.providers import Session
from llm.router import route

from .replay import TASKS, Replay
from .sql_eval import cases, evaluate


async def synthesis(case, session, tools):
    question, calls, facts = case
    result = await ask(question, session, tools)
    text = result["answer"].casefold()
    hits = [fact.casefold() in text for fact in facts]
    evidence = [key in result["sources"] for key, _ in calls]
    cited = all(f"[{key}]" in text for key, _ in calls)
    return {
        **result,
        "passed": all(hits + evidence) and cited,
        "score": 1 + sum([any(hits), all(hits), all(evidence), cited]),
        "facts": facts,
        "hits": hits,
        "evidence": evidence,
        "cited": cited,
    }


async def measure(case, mode, config, client, tools):
    start = time.perf_counter()
    sql = isinstance(case, dict)
    question = case["question"] if sql else case[0]
    choice = route(question, model=None if mode == "router" else mode, benchmark=True)
    session = Session(config, choice.tier, client, fallback=False) if config else Replay()
    try:
        detail = await evaluate(case, session) if sql else await synthesis(case, session, tools)
    except Exception as exc:  # noqa: BLE001 - preserve remaining benchmark cases
        detail = {"passed": False, "error": str(exc)[:500]}
    elapsed = (time.perf_counter() - start) * 1000
    detail.setdefault("score", 5 if detail["passed"] else 1)
    return dict(
        prompt=question,
        kind=("unsafe" if case["block"] else "sql") if sql else "tools",
        tier=choice.tier,
        reason=choice.reason,
        ms=round(elapsed, 4),
        tokens=session.tokens,
        attempts=session.attempts,
        **detail,
    )


def summarize(rows, wall):
    times = sorted(r["ms"] for r in rows)
    tokens = [r["tokens"] for r in rows if r["tokens"] is not None]
    return {
        "passed": sum(r["passed"] for r in rows),
        "count": len(rows),
        "quality": round(statistics.mean(r["score"] for r in rows), 2),
        "p50": statistics.median(times),
        "p95": times[math.ceil(len(rows) * 0.95) - 1],
        "mean": statistics.mean(times),
        "wall": round(wall, 3),
        "tokens": sum(tokens) if tokens else None,
        "accuracy": {
            k: sum(r["passed"] for r in rows if r["kind"] == k)
            / max(1, sum(r["kind"] == k for r in rows))
            for k in ("sql", "unsafe", "tools")
        },
    }


def save(report):
    folder = Path("reports")
    folder.mkdir(exist_ok=True)
    (folder / "benchmark_results.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    lines = [
        "# RouteForge routing benchmark",
        "",
        report["label"],
        "",
        "| Strategy | Passed | Quality /5 | p50 ms | p95 ms | Mean ms | Wall s | Tokens |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, data in report["runs"].items():
        s = data["summary"]
        lines.append(
            f"| {name} | {s['passed']}/{s['count']} | {s['quality']} | {s['p50']:.3f} | {s['p95']:.3f} | {s['mean']:.3f} | {s['wall']} | {s['tokens'] if s['tokens'] is not None else 'N/A'} |"
        )
    lines += [
        "",
        "SQL and refusals score 5 for correct and 1 otherwise. Tool answers start at 1 and earn one point each for any target fact, all facts, all required successful calls and all required bracketed citations. Matching uses case-insensitive substrings. Extra claims and contradictions need human review.",
        "",
        "Sequential, one pass per strategy. Timings include routing and retries, exclude server startup. Six refusals need no inference. Tokens reflect reported usage only.",
    ]
    (folder / "benchmark_summary.md").write_text("\n".join(lines) + "\n", encoding="utf8")


async def run(config=None, sql_only=False, mode="router"):
    if config and config.small == config.big:
        raise ValueError("Set distinct small and big model IDs for comparison")
    if mode not in {"router", "small", "big"}:
        raise ValueError("Choose router, small or big")
    label = (
        f"Live {config.provider} | small {config.small} | big {config.big}"
        if config
        else "OFFLINE REPLAY | scripted responses, no inference. These timings measure the harness only."
    )
    print(label)
    report = {"label": label, "runs": {}}
    async with (
        http.AsyncClient(timeout=90, trust_env=False) as client,
        connect(offline=True) as tools,
    ):
        for strategy in [mode] if sql_only else ["small", "big", "router"]:
            rows = []
            start = time.perf_counter()
            for i, case in enumerate(cases() + ([] if sql_only else TASKS), 1):
                r = await measure(case, strategy, config, client, tools)
                rows.append(r)
                print(
                    strategy,
                    i,
                    "PASS" if r["passed"] else "FAIL",
                    r["tier"],
                    r["prompt"],
                    "" if r["passed"] else r,
                    flush=True,
                )
            summary = summarize(rows, time.perf_counter() - start)
            print(summary)
            report["runs"][strategy] = {"summary": summary, "queries": rows}
    if not sql_only:
        save(report)
    return all(r["passed"] for run in report["runs"].values() for r in run["queries"])
