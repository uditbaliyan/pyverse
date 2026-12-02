"""The three tabs of a subject page and the kinds each one lists."""

from __future__ import annotations

QUESTIONS = "questions"
PUZZLES = "puzzles"
PROBLEMS = "problems"
TABS = (QUESTIONS, PUZZLES, PROBLEMS)

KINDS_BY_TAB = {
    QUESTIONS: ("mcq", "tf", "output", "trace"),
    PUZZLES: ("puzzle",),
    PROBLEMS: ("problem",),
}
TAB_BY_KIND = {k: tab for tab, kinds in KINDS_BY_TAB.items() for k in kinds}
TAB_LABELS = {QUESTIONS: "Questions", PUZZLES: "Puzzles", PROBLEMS: "Problems"}
#: Fixed; the old drill pages keep their own page size.
PAGE_SIZE = 20
