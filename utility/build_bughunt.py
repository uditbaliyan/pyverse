# ruff: noqa: INP001, T201, S102, S307
"""Plant one bug in each problem's solution: ``python utility/build_bughunt.py``.

A bug is kept only if the real solution passes every test case and the broken
one fails at least one. Each candidate runs in its own short-lived process.
"""

import ast
import json
import re
import sys
import zlib
from multiprocessing import Pipe
from multiprocessing import Process
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from pyverse.playground.games import BUGS
from pyverse.playground.games import problems

# (pattern, replacement, what went wrong)
MUTATIONS = [
    (
        r" <= ",
        " < ",
        "The boundary case is skipped: the comparison must include equality.",
    ),
    (r" < ", " <= ", "Off by one: equality must not pass this comparison."),
    (
        r" >= ",
        " > ",
        "The boundary case is skipped: the comparison must include equality.",
    ),
    (r" > ", " >= ", "Off by one: equality must not pass this comparison."),
    (r" == ", " != ", "The condition is inverted."),
    (r" != ", " == ", "The condition is inverted."),
    (r" \+= ", " -= ", "The value is updated in the wrong direction."),
    (r" -= ", " += ", "The value is updated in the wrong direction."),
    (r" \+ 1\b", "", "A needed + 1 is missing, so the result is off by one."),
    (r" - 1\b", "", "A needed - 1 is missing, so the result is off by one."),
    (r" and ", " or ", "Both conditions must hold, not just one."),
    (r" or ", " and ", "Either condition is enough; requiring both is too strict."),
    (r"\bmax\(", "min(", "The wrong extreme is kept."),
    (r"\bmin\(", "max(", "The wrong extreme is kept."),
    (r" \+ ", " - ", "The wrong arithmetic operator is used."),
    (r"return True", "return False", "The wrong boolean is returned."),
]


def run(code, name, cases, pipe):
    """Send back the first failing case, ``None`` if all pass."""
    space = {}
    header = (
        "from typing import *\nfrom collections import *\n"
        "import collections, heapq, math, bisect, itertools, functools\n"
    )
    exec(header + code, space)
    for case in cases:
        args = eval(f"({case['input']},)", space)
        expected = eval(str(case["expected_output"]), space)
        try:
            got = space[name](*args)
        except Exception as exc:  # noqa: BLE001
            got = f"{type(exc).__name__}"
        if got != expected:
            pipe.send(
                {
                    "input": case["input"],
                    "expected": str(case["expected_output"]),
                    "got": repr(got)[:200],
                },
            )
            return
    pipe.send(None)


def check(code, name, cases):
    """``(finished, first failure)``; a loop that never ends is not finished."""
    here, there = Pipe()
    child = Process(target=run, args=(code, name, cases, there), daemon=True)
    child.start()
    there.close()
    try:
        result = (True, here.recv()) if here.poll(1) else (False, None)
    except EOFError:  # the child crashed before answering
        result = (False, None)
    child.kill()
    child.join()
    return result


def bug_for(problem):
    code = problem.get("solution_code", "").strip()
    name, cases = problem.get("function_name"), problem.get("test_cases", [])
    if not (code and name and cases) or check(code, name, cases) != (True, None):
        return None
    lines = code.splitlines()
    body = [
        i
        for i, line in enumerate(lines)
        if not re.match(r"\s*(#|def |class |from |import |\"|$)", line)
    ]
    found = [
        (i, m)
        for i in body
        for m in MUTATIONS
        if re.search(m[0], lines[i].split("#")[0])
    ]
    # A stable shuffle, so bugs are not always on the first line or of one kind.
    found.sort(key=lambda c: zlib.crc32(f"{problem['slug']}{c[0]}{c[1][0]}".encode()))
    for i, (pattern, new, why) in found:
        broken = lines.copy()
        broken[i] = re.sub(pattern, new, lines[i], count=1)
        source = "\n".join(broken)
        try:
            ast.parse(source)
        except SyntaxError:
            continue
        done, failure = check(source, name, cases)
        if done and failure:
            return {
                "line": i + 1,
                "fixed": lines[i],
                "broken": broken[i],
                "why": why,
                "failure": failure,
            }
    return None


if __name__ == "__main__":
    out = {slug: bug for slug, p in problems().items() if (bug := bug_for(p))}
    BUGS.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", "utf-8")
    print(f"{len(out)} bugs from {len(problems())} problems")
