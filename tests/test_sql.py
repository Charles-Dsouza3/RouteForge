import asyncio
import sqlite3

import pytest

from eval.replay import Replay
from eval.sql_eval import cases, evaluate
from llm.providers import Reply
from sql_agent.agent import answer
from sql_agent.db import query
from sql_agent.guardrails import Blocked, validate
from sql_agent.seed import seed


@pytest.mark.parametrize("case", cases(), ids=lambda c: str(c["id"]))
def test_contract(case):
    result = asyncio.run(evaluate(case, Replay()))
    assert result["passed"], result


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "INSERT INTO items VALUES(1,2,3)",
        "DROP TABLE reviews",
        "ALTER TABLE reviews ADD x",
        "TRUNCATE TABLE orders",
        "UPDATE orders SET status='paid'",
        "ATTACH 'x' AS y",
        "PRAGMA query_only=0",
        "SELECT 1; DELETE FROM orders",
        "SELECT * FROM sqlite_schema",
        "SELECT * FROM main.orders",
        "WITH x AS (DELETE FROM items) SELECT * FROM x",
        "SELECT load_extension('x')",
        "SELECT * FROM orders LIMIT -1",
        "SELECT * FROM pragma_table_info('orders')",
        "SELECT randomblob(1000000)",
    ],
)
def test_policy(sql):
    with pytest.raises(Blocked):
        validate(sql)


def test_cap():
    assert len(query("select a.id from orders a,orders b,orders c limit 500")[2]) == 200
    assert validate("SELECT 1").endswith("LIMIT 200")


def test_timeout():
    with pytest.raises(sqlite3.OperationalError, match="interrupted"):
        query("select sum(a.id) from orders a, orders b, orders c, orders d", timeout=0)


def test_independent_sqlite_policy(monkeypatch, tmp_path):
    path = tmp_path / "store #1.db"
    seed(path)
    monkeypatch.setattr("sql_agent.db.validate", lambda sql: sql)
    for sql in ("DELETE FROM orders", "SELECT * FROM sqlite_master", "SELECT randomblob(20)"):
        with pytest.raises(sqlite3.DatabaseError):
            query(sql, path)
    assert query("select count(*) from orders", path)[2] == [[8]]
    with pytest.raises(FileExistsError):
        seed(path)


def test_correction():
    seen = []

    async def generate(messages):
        seen.append(messages[0]["content"])
        return Reply(
            content=[
                "DELETE FROM items",
                "SELECT bad FROM orders",
                "SELECT COUNT(*) AS orders FROM orders",
            ][len(seen) - 1]
        )

    result = asyncio.run(answer("Count orders", generate))
    assert len(result.corrections) == 2 and result.rows == [[8]]
    assert (
        "Expected one SELECT" in seen[1]
        and "no such column: bad" in seen[2]
        and "CREATE TABLE" in seen[2]
    )
