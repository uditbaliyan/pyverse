"""The retired Question Bank URL space, and where each URL now goes.

Pure file work, like ``generate_redirects``: the subjects and their item counts
come from ``content/items/{problems,quizzes,puzzles}/*.toml``, never from the
database, so the redirect table is deterministic and reviewable.

Old shapes (all with ``/question-bank/<path>/`` as the node, 20 rows a page):

* ``<node>/``             the questions tab (every node with any content)
* ``<node>/puzzles/``     the puzzles tab, only when the node has puzzles
* ``<node>/problems/``    the problems tab, only when the node has problems
* each of those plus ``page/<n>/`` for n >= 2
* ``/problems/subject/<path>/``  the directory's landing page per node with
  problems

A *node* is a subject or one of its areas (counts roll up). New homes:

* an area has no page of its own in the new IA   -> ``/practice/`` (or
  ``/problems/`` for its old problems landing page);
* a subject's problems tab / landing page        -> ``/problems/<path>/``;
* a subject's questions tab                      -> ``/quiz/<path>/`` when it has
  quiz items, else ``/problems/<path>/``, else (puzzles only) ``/drills/``;
* a subject's puzzles tab                        -> ``/drills/`` (Puzzles are
  out of scope for Practice and untouched);
* a paged old URL goes to the first page of its new home.
"""

from __future__ import annotations

import tomllib
from collections import Counter
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

OLD_PAGE_SIZE = 20
HUB = "/question-bank/"
PRACTICE = "/practice/"
DRILLS = "/drills/"


def read_counts(items_dir: Path) -> dict[str, Counter]:
    """``{"area/subject": Counter(problems=, questions=, puzzles=)}`` from files."""
    out: dict[str, Counter] = {}

    def add(folder: str, key: str, amount) -> None:
        for path in sorted((items_dir / folder).glob("*.toml")):
            data = tomllib.loads(path.read_text(encoding="utf-8"))
            subject = data.get("subject")
            if subject:
                out.setdefault(subject, Counter())[key] += amount(data)

    add("problems", "problems", lambda _data: 1)
    add("quizzes", "questions", lambda data: len(data.get("questions", [])))
    add("puzzles", "puzzles", lambda _data: 1)
    return out


def _rolled(counts: dict[str, Counter]) -> dict[str, Counter]:
    """Every subject AND area node, counts summed up the tree."""
    nodes: dict[str, Counter] = {}
    for path, c in counts.items():
        parts = path.split("/")
        for depth in range(1, len(parts) + 1):
            nodes.setdefault("/".join(parts[:depth]), Counter()).update(c)
    return nodes


def _pages(base: str, n: int) -> list[str]:
    last = -(-n // OLD_PAGE_SIZE)
    return [base] + [f"{base}page/{p}/" for p in range(2, last + 1)]


def _homes(path: str, c: Counter) -> tuple[str, str, str, str]:
    """New homes ``(questions tab, puzzles tab, problems tab, landing page)``."""
    if "/" not in path:  # an area has no page of its own in the new IA
        return PRACTICE, PRACTICE, PRACTICE, "/problems/"
    problems = f"/problems/{path}/"
    if c["questions"]:
        questions = f"/quiz/{path}/"
    else:
        questions = problems if c["problems"] else DRILLS
    return questions, DRILLS, problems, problems


def legacy_rules(counts: dict[str, Counter]) -> list[tuple[str, str]]:
    """``[(old path, new path)]`` for every retired URL. No chains, no dupes."""
    rules: dict[str, str] = {HUB: PRACTICE}
    for path, c in sorted(_rolled(counts).items()):
        if not (c["questions"] or c["puzzles"] or c["problems"]):
            continue
        node = f"{HUB}{path}/"
        questions, puzzles, problems, landing = _homes(path, c)
        tabs = (
            (node, c["questions"], questions),
            (f"{node}puzzles/", c["puzzles"], puzzles),
            (f"{node}problems/", c["problems"], problems),
        )
        for base, n, home in tabs:
            # the questions tab always exists; the others only with items
            if n or base == node:
                rules.update(dict.fromkeys(_pages(base, n), home))
        if c["problems"]:
            rules[f"/problems/subject/{path}/"] = landing
    return sorted(rules.items())
