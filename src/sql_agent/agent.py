import sqlite3

from pydantic import BaseModel

from .db import query
from .guardrails import check_prompt
from .seed import DB, DDL


class Answer(BaseModel):
    question: str
    sql: str
    columns: list[str]
    rows: list[list]
    explanation: str
    corrections: list[str]


async def answer(question, complete, path=DB):
    check_prompt(question)
    system = (
        "Return only one SQLite SELECT, no markdown. Use paid orders for revenue. Prices are cents. Schema:\n"
        + DDL
    )
    errors = []
    for attempt in range(3):
        sql = (
            await complete(
                [{"role": "system", "content": system}, {"role": "user", "content": question}]
            )
        ).content.strip()
        try:
            safe, columns, rows = query(sql, path)
        except (sqlite3.Error, ValueError, OverflowError) as exc:
            if attempt == 2:
                raise
            errors.append(str(exc))
            system += (
                f"\nFailed SQL: {sql}\nExact error: {exc}\nCorrect the query under the same schema."
            )
            continue
        preview = [
            " and ".join(
                f"{key} is {value if value is not None else 'missing'}"
                for key, value in zip(columns, row)
            )
            for row in rows[:3]
        ]
        explanation = (
            "No rows matched."
            if not rows
            else f"The query returned {len(rows)} {'row' if len(rows) == 1 else 'rows'}. "
            + ". ".join(preview)
            + "."
        )
        if len(rows) > 3:
            explanation += " Only the first three are described here."
        return Answer(
            question=question,
            sql=safe,
            columns=columns,
            rows=rows,
            explanation=explanation,
            corrections=errors,
        )
