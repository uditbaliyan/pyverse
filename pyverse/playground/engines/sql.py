# ruff: noqa: INP001, T201, C901, PLR0912, TRY003, EM101, PLR2004, FBT003
"""SQL playground engine. Each run gets a fresh in-memory database."""

import json
import re
import sqlite3
from pathlib import Path


def _query(code):
    db = sqlite3.connect(":memory:")
    db.executescript(Path("schema.sql").read_text())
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
                want = _query(c["solution"])[1]
                got = result[1] if result else []
                if not c.get("ordered"):
                    want, got = sorted(want, key=repr), sorted(got, key=repr)
                print("\nAccepted" if got == want else "\nWrong answer")
    except sqlite3.Error as exc:
        print(f"SQL error: {exc}")
        return False
    return True
