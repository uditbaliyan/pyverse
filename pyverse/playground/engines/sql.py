# ruff: noqa: INP001, T201, C901, PLR0912, TRY003, EM101, PLR2004, FBT003
"""SQL playground engine. Each run gets a fresh in-memory database."""

import json
import re
import sqlite3
from pathlib import Path


def _query(code, setup=""):
    db = sqlite3.connect(":memory:")
    for schema in ("schema.sql", "club.sql"):
        if Path(schema).exists():
            db.executescript(Path(schema).read_text())
    db.executescript(setup)
    result, buf = None, ""
    for line in [*code.splitlines(True), "\n;"]:
        buf += line
        if sqlite3.complete_statement(buf):
            cur = db.execute(buf)
            if cur.description:
                result = ([d[0] for d in cur.description], cur.fetchall())
            buf = ""
    if buf.strip():  # unclosed quote or comment: let SQLite report it
        db.execute(buf)
    db.close()
    return result


def _comparable(rows):
    return [
        tuple(round(v, 6) if isinstance(v, float) else v for v in row) for row in rows
    ]


def _matches(challenge, result, setup, code=None):
    check = challenge.get("check")
    want = challenge["solution"]
    if check:  # the query changes data: compare the table afterwards
        result = _query(f"{code}\n;\n{check};", setup)
        want = f"{want}\n;\n{check};"
    elif result is None and code is not None:
        result = _query(code, setup)
    want = _comparable(_query(want, setup)[1])
    got = _comparable(result[1]) if result else []
    if not challenge.get("ordered"):
        want, got = sorted(want, key=repr), sorted(got, key=repr)
    return got == want


def _pg_engine(code):
    try:
        result = _query(code)
        if result:
            print(" | ".join(result[0]))
            for row in result[1]:
                print(" | ".join("NULL" if v is None else str(v) for v in row))
        found = re.search(r"challenge:\s*([\w-]+)", code)
        for c in json.loads(_CHALLENGES_JSON):  # noqa: F821
            if found and c["id"] == found[1]:
                if not _matches(c, result, "", code):
                    print("\nWrong answer")
                elif c.get("hidden") and not _matches(c, None, c["hidden"], code):
                    print(
                        "\nWrong answer: fails a hidden test",
                    )
                else:
                    print("\nAccepted")
    except sqlite3.Error as exc:
        print(f"SQL error: {exc}")
        return False
    return True
