"""The tables of a SQL playground, read from its schema so learners can see them."""

from __future__ import annotations

import re
import sqlite3


def read_tables(schema: str) -> list[dict]:
    db = sqlite3.connect(":memory:")
    db.executescript(schema)
    names = db.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY rowid",
    ).fetchall()
    tables = []
    for (name,) in names:
        cur = db.execute(f'SELECT * FROM "{name}"')  # noqa: S608
        columns = [d[0] for d in cur.description]
        rows = [["NULL" if v is None else v for v in row] for row in cur]
        tables.append(
            {"name": name, "columns": columns, "rows": rows[:10], "total": len(rows)},
        )
    db.close()
    return tables


def used_by(sql: str, tables: list[dict]) -> list[str]:
    """``name(col, col)`` for each table the query reads."""
    return [
        f"{t['name']}({', '.join(t['columns'])})"
        for t in tables
        if re.search(
            rf"\b(?:FROM|JOIN|INTO|UPDATE)\s+{t['name']}\b",
            sql,
            re.IGNORECASE,
        )
    ]
