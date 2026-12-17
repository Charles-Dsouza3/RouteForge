import re

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import traverse_scope

TABLES = {"customers", "orders", "products", "items", "reviews"}
CAP = 200


class Blocked(ValueError):
    pass


def check_prompt(question: str):
    # Early refusal for explicit instructions. SQL policy remains authoritative.
    if re.search(
        r"(?i)\b(drop|delete|insert|update|attach|alter|truncate|pragma|detach|replace|vacuum|create|sqlite_\w+|load_extension)\b|;\s*\w|--|/\*",
        question,
    ):
        raise Blocked("Only read-only store questions are allowed")


def validate(sql: str) -> str:
    if len(sql) > 8000 or "\x00" in sql:
        raise Blocked("Invalid SQL length or encoding")
    try:
        trees = sqlglot.parse(sql, read="sqlite")
        if len(trees) != 1 or not isinstance(trees[0], exp.Select):
            raise Blocked("Expected one SELECT")
        tree = trees[0]
        for node in tree.walk():
            if isinstance(
                node,
                (exp.DML, exp.DDL, exp.Command, exp.Into, exp.SetOperation, exp.Pragma, exp.Lock),
            ):
                raise Blocked("Unsupported operation")
            if isinstance(node, exp.With) and node.args.get("recursive"):
                raise Blocked("No recursion")
            if isinstance(node, exp.Anonymous) and node.name.lower() not in {
                "strftime",
                "julianday",
                "ifnull",
                "date",
                "substr",
                "round",
            }:
                raise Blocked(f"Unsupported function {node.name}")
        for scope in traverse_scope(tree):
            for table in scope.tables:
                if (
                    table.db
                    or table.catalog
                    or not isinstance(table.this, exp.Identifier)
                    or (table.name.lower() not in TABLES and table.name not in scope.cte_sources)
                ):
                    raise Blocked(f"Unknown store table {table.name}")
        limit = tree.args.get("limit")
        if limit and not limit.expression.is_int:
            raise Blocked("LIMIT must be a nonnegative integer")
        return tree.limit(min(CAP, int(limit.expression.this) if limit else CAP)).sql(
            dialect="sqlite", comments=False, unsupported_level=sqlglot.ErrorLevel.RAISE
        )
    except (sqlglot.errors.SqlglotError, RecursionError, TypeError, AttributeError) as exc:
        raise Blocked(str(exc)) from exc
