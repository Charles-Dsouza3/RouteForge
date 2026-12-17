import sqlite3
import time
from contextlib import closing

from .guardrails import TABLES, validate
from .seed import DB

FUNCTIONS = {
    "sum",
    "avg",
    "min",
    "max",
    "count",
    "total",
    "round",
    "abs",
    "coalesce",
    "nullif",
    "ifnull",
    "length",
    "lower",
    "upper",
    "trim",
    "substr",
    "strftime",
    "date",
    "datetime",
    "julianday",
    "like",
    "rank",
    "dense_rank",
    "row_number",
    "lag",
    "lead",
    "first_value",
    "last_value",
    "group_concat",
}


def authorize(action, a, b, schema, source):
    allowed = (
        action == sqlite3.SQLITE_SELECT
        or (action == sqlite3.SQLITE_READ and a in TABLES and schema in ("main", None))
        or (action == sqlite3.SQLITE_FUNCTION and b in FUNCTIONS)
    )
    return sqlite3.SQLITE_OK if allowed else sqlite3.SQLITE_DENY


def query(sql, path=DB, timeout=1.0):
    safe = validate(sql)
    with closing(
        sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=timeout)
    ) as conn:
        conn.execute("PRAGMA query_only=ON")
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 65536)
        conn.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 64)
        conn.setlimit(sqlite3.SQLITE_LIMIT_LIKE_PATTERN_LENGTH, 256)
        conn.set_authorizer(authorize)
        deadline = time.monotonic() + timeout
        conn.set_progress_handler(lambda: int(time.monotonic() >= deadline), 500)
        cur = conn.execute(safe)
        return safe, [col[0] for col in cur.description], [list(row) for row in cur.fetchall()]
