# ruff: noqa: INP001, T201, C901, PLR0912, TRY003, EM101, PLR2004, FBT003
"""A teaching subset of ArangoDB's AQL over JSON collections. Not a database.

Supported: FOR, FILTER, LET, SORT, LIMIT, COLLECT (WITH COUNT INTO), RETURN
[DISTINCT], and LENGTH/SUM/UPPER/LOWER/CONCAT.
"""

import json
import re
from pathlib import Path

_TOKEN = re.compile(
    r"//[^\n]*|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|\d+(?:\.\d+)?|\w+"
    r"|==|!=|<=|>=|&&|\|\||\S",
)
_CLAUSES = {"FOR", "FILTER", "LET", "SORT", "LIMIT", "COLLECT", "RETURN"}
_WORDS = {
    "&&": "and",
    "||": "or",
    "!": "not",
    "AND": "and",
    "OR": "or",
    "NOT": "not",
    "IN": "in",
    "true": "True",
    "false": "False",
    "null": "None",
}


class Doc(dict):
    def __getattr__(self, key):
        return self.get(key)


_FUNCS = {
    "LENGTH": len,
    "SUM": sum,
    "UPPER": str.upper,
    "LOWER": str.lower,
    "CONCAT": lambda *a: "".join(map(str, a)),
    "__builtins__": {},
}


def _split(tokens, sep):
    parts, depth = [[]], 0
    for t in tokens:
        depth += (t in "([{") - (t in ")]}")
        if t == sep and not depth:
            parts.append([])
        else:
            parts[-1].append(t)
    return parts


def _value(tokens, row):
    out = []
    for i, t in enumerate(tokens):
        if tokens[i + 1 : i + 2] == [":"] and t.isidentifier():
            out.append(repr(t))
        else:
            out.append(t if i and tokens[i - 1] == "." else _WORDS.get(t, t))
    return eval(" ".join(out), _FUNCS, dict(row))  # noqa: S307


def _key(value):
    return (value is not None, value if value is not None else 0)


def run_aql(code, data):
    clauses, depth, prev = [], 0, ""
    for t in _TOKEN.findall(code):
        if t.startswith("//"):
            continue
        if not depth and prev != "." and t.upper() in _CLAUSES:
            clauses.append((t.upper(), []))
        elif clauses:
            clauses[-1][1].append(t)
        else:
            raise ValueError("a query starts with FOR, LET or RETURN")
        depth += (t in "([{") - (t in ")]}")
        prev = t
    rows = [{}]
    for name, body in clauses:
        if name == "FOR":
            var, source = body[0], body[2:]
            coll = data.get(source[0]) if len(source) == 1 else None
            rows = [
                {**r, var: Doc(d) if isinstance(d, dict) else d}
                for r in rows
                for d in (coll if coll is not None else _value(source, r))
            ]
        elif name == "FILTER":
            rows = [r for r in rows if _value(body, r)]
        elif name == "LET":
            rows = [{**r, body[0]: _value(body[2:], r)} for r in rows]
        elif name == "SORT":
            for part in reversed(_split(body, ",")):
                desc = part[-1].upper() == "DESC"
                expr = part[:-1] if part[-1].upper() in {"ASC", "DESC"} else part
                rows.sort(key=lambda r: _key(_value(expr, r)), reverse=desc)
        elif name == "LIMIT":
            nums = [int(p[0]) for p in _split(body, ",")]
            skip, count = nums if len(nums) == 2 else (0, nums[0])
            rows = rows[skip : skip + count]
        elif name == "COLLECT":
            var, expr, into = body[0], body[2:], None
            upper = [t.upper() for t in expr]
            if "WITH" in upper:
                into, expr = expr[-1], expr[: upper.index("WITH")]
            groups = {}
            for r in rows:
                value = _value(expr, r)
                groups.setdefault(value, []).append(r)
            rows = [
                {var: k, **({into: len(v)} if into else {})}
                for k, v in sorted(groups.items(), key=lambda g: _key(g[0]))
            ]
        elif name == "RETURN":
            distinct = body[0].upper() == "DISTINCT"
            out = [_value(body[1:] if distinct else body, r) for r in rows]
            if distinct:
                out = [v for i, v in enumerate(out) if v not in out[:i]]
            return out
    raise ValueError("missing RETURN")


def _pg_engine(code):
    try:
        data = json.loads(Path("data.json").read_text())
        got = run_aql(code, data)
        print(json.dumps(got, indent=2))
        found = re.search(r"challenge:\s*([\w-]+)", code)
        for c in json.loads(_CHALLENGES_JSON):  # noqa: F821
            if found and c["id"] == found[1]:
                want = run_aql(c["solution"], data)
                if not c.get("ordered"):
                    want, got = sorted(want, key=repr), sorted(got, key=repr)
                print("\nAccepted" if got == want else "\nWrong answer")
    except Exception as exc:  # noqa: BLE001
        print(f"AQL error: {exc}")
        return False
    return True
