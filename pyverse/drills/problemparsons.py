"""Parsons puzzles derived from coding problems: no puzzle is authored.

Each problem's reference ``solution_code`` already *is* a Parsons answer: the
non-blank, non-comment lines in order, each with an indent level. The browser
only ever compares a learner's (text, indent) sequence with that order
(``static/js/parsons.js``), so a derived puzzle needs no distractors, feedback
or stored rows. It is built at render time, like Black Box and Predict
(``problemquiz``), and rendered by the same ``drills/_parsons_item.html``.

A solution is skipped, not mangled, when it cannot be cut into one-line pieces:
a statement spanning several physical lines (wrapped call, docstring), tabs or
odd indentation, a syntax error, or a length outside ``MIN_LINES..MAX_LINES``.
"""

from __future__ import annotations

import io
import tokenize
from dataclasses import dataclass

from pyverse.drills import problemquiz

INDENT_WIDTH = 4
MIN_LINES = 3
MAX_LINES = 20
MAX_INDENT = 6  # what the browser lets a learner reach (parsons.js MAX_INDENT)
MAX_TEXT = 200
DESCRIPTION_CHARS = 360
SLUG_PREFIX = "arrange-"

_SKIPPED = {
    tokenize.INDENT,
    tokenize.DEDENT,
    tokenize.ENDMARKER,
    getattr(tokenize, "ENCODING", -1),
}


@dataclass(frozen=True)
class DerivedPuzzle:
    """Duck-types ``ParsonsProblem`` for ``drills/_parsons_item.html``."""

    slug: str
    title: str
    difficulty_label: str
    concept: str
    description: str
    expected_output: str
    lines: tuple[tuple[str, int], ...]
    source_url: str = ""

    def get_difficulty_display(self) -> str:
        return self.difficulty_label

    @property
    def payload(self) -> dict:
        return {
            "id": self.slug,
            "lines": [
                {
                    "id": f"{self.slug}-{i}",
                    "text": text,
                    "indent": indent,
                    "distractor": False,
                    "feedback": "",
                }
                for i, (text, indent) in enumerate(self.lines)
            ],
        }


def logical_lines(source: str) -> list[tuple[str, int]] | None:
    """``(text, indent level)`` per statement, or ``None`` if it cannot be cut.

    Blank lines and comment-only lines are dropped. Every statement must sit on
    exactly one physical line.
    """
    rows = source.splitlines()
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except tokenize.TokenError, SyntaxError:
        return None
    out: list[tuple[str, int]] = []
    current: list[tokenize.TokenInfo] = []
    for tok in tokens:
        if tok.type in _SKIPPED:
            continue
        if tok.type == tokenize.NL:
            if all(t.type == tokenize.COMMENT for t in current):
                current = []  # a blank or comment-only line
            continue
        if tok.type != tokenize.NEWLINE:
            current.append(tok)
            continue
        if current[0].start[0] != tok.start[0]:
            return None  # the statement wraps onto more lines
        raw = rows[tok.start[0] - 1]
        body = raw.lstrip(" ")
        spaces = len(raw) - len(body)
        if body.startswith("\t") or spaces % INDENT_WIDTH:
            return None
        out.append((body.strip(), spaces // INDENT_WIDTH))
        current = []
    return out


def puzzle_for(problem) -> DerivedPuzzle | None:
    lines = logical_lines(problem.solution_code or "")
    if lines is None or not MIN_LINES <= len(lines) <= MAX_LINES:
        return None
    if lines[0][1] != 0 or any(
        indent > MAX_INDENT or len(text) > MAX_TEXT for text, indent in lines
    ):
        return None
    example = problemquiz.visible_pairs(problem)[:1]
    expected = (
        f"{problem.function_name}({example[0]['input']})  →  {example[0]['expected']}"
        if example
        else ""
    )
    signature = problem.function_signature or ""
    return DerivedPuzzle(
        slug=f"{SLUG_PREFIX}{problem.slug}",
        title=problem.title,
        difficulty_label=problem.get_difficulty_display(),
        concept=problem.function_name,
        description=(
            f"{problemquiz.gist(problem, DESCRIPTION_CHARS)} Arrange the lines into "
            f"`{problem.function_name}{signature}`."
        ).strip(),
        expected_output=expected,
        lines=tuple(lines),
        source_url=problem.get_absolute_url(),
    )


def build(problems: list) -> list[DerivedPuzzle]:
    """Every puzzle the given problems can support, in the given order."""
    puzzles = (puzzle_for(p) for p in problems)
    return [p for p in puzzles if p is not None]
