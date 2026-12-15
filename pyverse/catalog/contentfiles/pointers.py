"""Question stems that only point at context the scraper lost.

IndiaBIX shows a direction line, passage, figure or circuit above many
questions. The scraper kept the stem and dropped that context, so a learner sees
"(solve as per the direction given above)" or "Find the number of triangles in
the given figure." with nothing to solve. The file schema has no image or
passage field, so such a question cannot be answered from what is stored.

``POINTER_PATTERNS`` is the single list used by both the validator
(``files._check_question``) and the importer (``indiabix._problem``).

Rules for the list, so it stays conservative:

* every pattern is matched against the whole stem (``fullmatch``) after
  whitespace is collapsed, except the few that name a deictic phrase ("the given
  circuit") and are checked with ``search``; those are marked below;
* a pattern names a phrase that can only refer to something that is not in the
  file. A bare word such as "figure" or "circuit" never matches on its own
  ("noise figure", "a series RC circuit" are real stems).
"""

from __future__ import annotations

import re

_I = re.IGNORECASE
_SOLO = r"[ ]?[.?]?"  # trailing space/dot/question mark the scraper leaves behind
_NUM = r"(?:\s*\(\d\))*"  # trailing "(1) (2) (3) (4)" option markers


def _whole(body: str) -> re.Pattern[str]:
    return re.compile(rf"(?:{body})", _I)


# Whole-stem patterns (fullmatch) ------------------------------------------
_WHOLE: tuple[re.Pattern[str], ...] = (
    # a direction line whose paragraph was lost
    _whole(r"\(?solve as per the directions? given (?:above|below)\)?\.?"),
    # a truncated stub: the thing to find is in cartoons that were not scraped
    _whole(r"find the \.{3,} that accompany these cartoons\.?"),
    # non-verbal reasoning: every stem is an instruction about missing figures
    _whole(rf"identify the figure that completes the pattern\.?(?:\s*\(x\))?{_NUM}"),
    _whole(
        rf"find out the alternative figure which contains figure \(x\) as its part\.?"
        rf"(?:\s*\(x\))?{_NUM}",
    ),
    _whole(
        r"choose a figure which would most closely resemble the unfolded form of "
        r"figure \(z\)\.?",
    ),
    _whole(r"find the number of triangles in the given figure\.?"),
    _whole(
        r"what is the number of straight lines and the number of triangles in the "
        r"given figure\.?",
    ),
    _whole(
        r"find the minimum number of straight lines required to make the given "
        r"figure\.?",
    ),
    _whole(
        r"choose the box that is similar to the box formed from the given sheet of "
        r"paper \(x\)\.?",
    ),
    _whole(
        r"select a suitable figure from the four alternatives that would complete "
        r"the figure matrix\.?",
    ),
    _whole(
        r"select the figure which satisfies the same conditions of placement of the "
        r"dots as in figure-x\.?",
    ),
    _whole(
        r"find out which of the figures \(1\), \(2\), \(3\) and \(4\) can be formed "
        r"from the pieces given in figure \(x\)\.?",
    ),
    _whole(
        r"group the given figures into three classes using each figure only once\.?",
    ),
    _whole(
        r"choose the alternative which (?:is )?closely resembles the "
        r"(?:mirror|water)[- ]image of the given combination\.?",
    ),
    _whole(
        rf"find out from amongst the four alternatives as to how the pattern would "
        rf"appear when the transparent sheet is folded at the dotted line\.?"
        rf"(?:\s*\(x\))?{_NUM}",
    ),
    _whole(
        r"select the alternative which represents three out of the five alternative "
        r"figures which when fitted into each other would form a complete square\.?",
    ),
    _whole(r"choose the set of figures which follows the given rule\. rule: .+"),
    _whole(
        r"(?:how many dots lie opposite to the face having \w+ dots, when the given "
        r"figure is folded to form a cube|when the following figure is folded to form "
        r"a cube, how many dots lie opposite the face bearing \w+ dots)\s*\?",
    ),
    _whole(
        r"which of the following finished patterns can be obtained from the piece of "
        r"cardboard \(x\) shown below\s*\?",
    ),
    # character puzzles: the grid holding the question mark was lost
    _whole(r"which one will replace the question mark\s*\?"),
    # electrical quizzes: the circuit was lost, only a component label is left
    _whole(r"find the node voltage v [a-z]{1,2}" + _SOLO),
    _whole(r"find branch current ir ?\d" + _SOLO),
    _whole(r"what is the (?:current through|voltage drop across) r ?\d" + _SOLO),
    _whole(r"determine v th (?:when|if) r ?\d+ is .{1,60}"),
)

# Deictic phrases (search) -------------------------------------------------
_THE = r"(?:the )?"
_DEIXIS = (
    # "Referring to the given circuit, ...", "Referring this figure, ..."
    _whole(
        r"referring (?:to |this )?" + _THE + r"(?:give[n]? |above |below |this )?"
        r"(?:circuit|figure|diagram|network)\b.*",
    ),
    # "Referring to Problem 15, ...", "The voltages in Problem 5 are ..."
    re.compile(r"\b(?:referring to|refer to|in|from) problem \d+\b", _I),
    # "... of the given circuit", "in the above figure", "for the given figure"
    re.compile(
        r"\b(?:the|in|of|for) (?:given|above|below) "
        r"(?:circuit|figure|diagram|network)\b",
        _I,
    ),
    # "for the circuit given below", "the circuit shown", "figure shown below"
    re.compile(
        r"\b(?:circuit|figure|diagram|network) (?:given|shown)(?: below| above)?\b",
        _I,
    ),
    # "shown in the below figure", "as shown in the figure", "in the shown figure"
    re.compile(
        r"\bshown in (?:the )?(?:given |above |below )?(?:figure|circuit)\b",
        _I,
    ),
    re.compile(r"\bin the shown figure\b", _I),
    # stems that start from a figure: "In figure ...", "Figure shows ..."
    re.compile(r"\b(?:in|of) figure\b|\bfigure (?:shows|refers)\b", _I),
    re.compile(r"\bin the figure\b", _I),
    # a drawing "shown below" (not code), or a graph that was not kept
    re.compile(r"\b(?:is|are) shown below\b|\breaction shown below\b", _I),
    re.compile(r"\bin the following (?:non[- ]planar )?graph\b", _I),
    # dice and cubes: the positions drawn above the question were lost
    re.compile(
        r"\b(?:\w+ )?positions? of (?:a |the )?(?:dice|cube|cubical block)\b"
        r"|\bface opposite to\b|\bopposite to in face\b|\bits upper surface\b"
        r"|\bthe dice \(one to six dots\)",
        _I,
    ),
)

POINTER_PATTERNS: tuple[re.Pattern[str], ...] = (*_WHOLE, *_DEIXIS)

_WS = re.compile(r"\s+")


def normalise(text: str) -> str:
    return _WS.sub(" ", (text or "").strip())


def pointer_pattern(text: str) -> re.Pattern[str] | None:
    """The pattern that makes ``text`` pointer-only, or ``None``."""
    stem = normalise(text)
    if not stem:
        return None
    for pattern in _WHOLE:
        if pattern.fullmatch(stem):
            return pattern
    for pattern in _DEIXIS:
        if pattern.search(stem):
            return pattern
    return None


def has_blank_choice(choices) -> bool:
    """True when a choice has no text: its options were images or formulas that
    the scraper could not keep, so nothing is left to choose between."""
    return any(
        not (c["text"] if isinstance(c, dict) else c.text).strip() for c in choices
    )


BLANK_MESSAGE = "a choice has no text (its options were images or formulas)"


def is_pointer_only(text: str) -> bool:
    return pointer_pattern(text) is not None


MESSAGE = "question text only points at missing context"

__all__ = [
    "BLANK_MESSAGE",
    "MESSAGE",
    "POINTER_PATTERNS",
    "has_blank_choice",
    "is_pointer_only",
    "normalise",
    "pointer_pattern",
]
