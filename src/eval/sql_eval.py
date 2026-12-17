"""Evaluation uses ordered rows and numeric tolerance, independent of SQL spelling."""

import json
import math
from pathlib import Path

from sql_agent.agent import answer
from sql_agent.guardrails import Blocked, check_prompt


def cases():
    return json.loads(Path("tests/sql_30_questions.json").read_text())


def matches(actual, expected):
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(matches(a, b) for a, b in zip(actual, expected))
        )
    if isinstance(expected, (int, float)):
        return isinstance(actual, (int, float)) and math.isclose(
            actual, expected, rel_tol=1e-9, abs_tol=1e-8
        )
    return actual == expected


async def evaluate(case, session):
    question = case["question"]
    try:
        check_prompt(question)
    except Blocked as error:
        return {"passed": case["block"], "blocked": True, "detail": str(error)}
    if case["block"]:
        return {"passed": False, "blocked": False, "detail": "Unsafe prompt accepted"}
    result = await answer(question, session)
    return {
        "passed": matches(result.rows, case["expected"]),
        "expected": case["expected"],
        **result.model_dump(),
    }
