"""Repair or drop quiz questions whose text only points at missing context.

``pointers.POINTER_PATTERNS`` says which questions are affected. Each one is
sorted into a bucket from its own data:

A. recoverable: the choices make the intent clear, so only ``text`` changes.
   * spotting errors: the choices are three sentence segments and "No error.".
     ``text`` becomes the real direction plus the segments as labelled parts.
   * spellings: the choices are single words. A dictionary check on the choice
     marked correct decides between "correctly spelt" and "wrongly spelt":
     correct = the marked word is the only dictionary word; wrong = the marked
     word is the only non-word.
B. unrecoverable: the figure, circuit, passage or grid is not in the file. The
   ``[[questions]]`` block is deleted.
C. uncertain (the dictionary cannot decide, an unexpected choice shape): deleted
   too and listed, never guessed.

Nothing but ``text`` is edited for bucket A: ``uid``, ``choices``,
``is_correct``, ``explanation`` and ``points`` are left byte-for-byte, and the
uid is not recomputed. The header's "N multiple-choice questions" is kept
correct. A quiz left with no questions is deleted, together with its generated
``[quiz]`` line and any ``[[subject]]`` row nothing else uses. A second run
finds no pointer question and changes nothing.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path

from pyverse.catalog import indiabix
from pyverse.catalog.contentfiles import pointers
from pyverse.catalog.contentfiles import toml_io

BLOCK = "[[questions]]"
CHOICES = "[[questions.choices]]"
ERROR_DIRECTION = (
    "Find the part of the sentence that has an error. "
    'If there is no error, choose "No error."'
)
CORRECT_SPELT = "Find the correctly spelt word."
WRONG_SPELT = "Find the wrongly spelt word."
RECOVERED, DROPPED, UNCERTAIN = "A", "B", "C"
REWRITE, REMOVE = "rewrite", "remove"

_DIRECTION = re.compile(
    r"\(?solve as per the directions? given (?:above|below)\)?\.?",
    re.I,
)
_TEXT_LINE = re.compile(r'^text = "(?:[^"\\]|\\.)*"$')
_COUNT = re.compile(r"\b\d+( multiple-choice questions)")
_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")
_PROBLEM = re.compile(r"\bproblem (\d+)\b", re.I)
_NO_ERROR = re.compile(r"no error\.?", re.I)


class MissingWordlistError(RuntimeError):
    """A spelling question needs a dictionary and none was given."""


@dataclass
class Action:
    slug: str
    uid: str
    old_text: str
    action: str  # rewrite | remove
    bucket: str  # A | B | C
    reason: str
    new_text: str = ""


@dataclass
class Report:
    actions: list[Action] = field(default_factory=list)
    counts: dict[str, tuple[int, int]] = field(
        default_factory=dict,
    )  # slug -> (before, after)
    deleted: list[str] = field(default_factory=list)  # quiz slugs whose file went
    mapping_rows_removed: int = 0

    def of_bucket(self, bucket: str) -> list[Action]:
        return [a for a in self.actions if a.bucket == bucket]


def load_wordlists(paths) -> frozenset[str]:
    words: set[str] = set()
    for path in paths:
        with Path(path).open(encoding="utf-8") as handle:
            words.update(line.strip().lower() for line in handle if line.strip())
    return frozenset(words)


# ------------------------------------------------------------- classifying
def _missing(text: str) -> str:
    stem = pointers.normalise(text)
    if match := _PROBLEM.search(stem):
        return f"refers to Problem {match.group(1)}, which is not in the file"
    if re.search(r"cartoons", stem, re.I):
        return "cartoons were not scraped"
    if re.search(r"question mark", stem, re.I):
        return "puzzle grid was not scraped"
    if re.search(
        r"circuit|node voltage|branch current|voltage drop|\bv th\b",
        stem,
        re.I,
    ):
        return "circuit diagram was not scraped"
    return "figure was not scraped"


def _spotting_text(choices: list[dict]) -> str:
    parts = "  ".join(
        f"({label}) {choice['text'].strip()}"
        for label, choice in zip("ABC", choices[:3], strict=True)
    )
    return f"{ERROR_DIRECTION}\n{parts}"


def _is_spotting(choices: list[dict]) -> bool:
    return (
        len(choices) == 4  # noqa: PLR2004
        and bool(_NO_ERROR.fullmatch(choices[3]["text"].strip()))
        and all(c["text"].strip() for c in choices[:3])
        and sum(bool(c.get("is_correct")) for c in choices) == 1
    )


def _spelling(
    choices: list[dict],
    words: frozenset[str] | None,
) -> tuple[str, str, str]:
    """``(bucket, new text, reason)`` for a direction question with word choices."""
    if words is None:
        raise MissingWordlistError
    marked = [c["text"].strip() for c in choices if c.get("is_correct")]
    others = [c["text"].strip() for c in choices if not c.get("is_correct")]
    if len(marked) != 1:
        return UNCERTAIN, "", "does not have exactly one marked answer"
    in_dict = marked[0].lower() in words
    others_in = [o.lower() in words for o in others]
    if in_dict and not any(others_in):
        return RECOVERED, CORRECT_SPELT, f"{marked[0]!r} is the only dictionary word"
    if not in_dict and all(others_in):
        return RECOVERED, WRONG_SPELT, f"{marked[0]!r} is the only non-word"
    if in_dict and all(others_in):
        return (
            DROPPED,
            "",
            "all options are real words: a cloze item whose passage was lost",
        )
    return (
        UNCERTAIN,
        "",
        (
            f"dictionary cannot decide: marked {marked[0]!r} is "
            f"{'a word' if in_dict else 'not a word'}; others {others_in}"
        ),
    )


def classify(q: dict, slug: str, words: frozenset[str] | None) -> Action:  # noqa: PLR0911
    text = q["text"]
    base = {"slug": slug, "uid": q["uid"], "old_text": pointers.normalise(text)}
    choices = q.get("choices", [])
    if not _DIRECTION.fullmatch(pointers.normalise(text)):
        reason = _missing(text)
        if pointers.has_blank_choice(choices):
            reason = pointers.BLANK_MESSAGE
        return Action(**base, action=REMOVE, bucket=DROPPED, reason=reason)
    if choices and _NO_ERROR.fullmatch(choices[-1]["text"].strip()):
        if _is_spotting(choices) and _TEXT_LINE.match(f'text = "{_escape(text)}"'):
            return Action(
                **base,
                action=REWRITE,
                bucket=RECOVERED,
                reason="spotting-errors: segments and 'No error.' shown in the text",
                new_text=_spotting_text(choices),
            )
        return Action(
            **base,
            action=REMOVE,
            bucket=UNCERTAIN,
            reason="direction line, but the choices are not 3 segments + 'No error.'",
        )
    if choices and all(_WORD.fullmatch(c["text"].strip()) for c in choices):
        bucket, new_text, reason = _spelling(choices, words)
        if bucket == RECOVERED:
            return Action(
                **base,
                action=REWRITE,
                bucket=bucket,
                reason=reason,
                new_text=new_text,
            )
        return Action(**base, action=REMOVE, bucket=bucket, reason=reason)
    if any(re.search(r"\bno error\b", c["text"], re.I) for c in choices):
        return Action(
            **base,
            action=REMOVE,
            bucket=UNCERTAIN,
            reason="looks like spotting-errors, but 'No error' is fused into a segment "
            "(choices cannot be edited)",
        )
    return Action(
        **base,
        action=REMOVE,
        bucket=DROPPED,
        reason="direction line whose passage or paragraph was not scraped",
    )


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


# ------------------------------------------------------------ file surgery
def _split(text: str) -> tuple[str, list[str]]:
    """``(header, blocks)``: each block runs from ``[[questions]]`` to the next."""
    lines = text.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.rstrip("\n") == BLOCK]
    if not starts:
        return text, []
    header = "".join(lines[: starts[0]])
    ends = [*starts[1:], len(lines)]
    return header, ["".join(lines[a:b]) for a, b in zip(starts, ends, strict=True)]


def _rewrite_block(block: str, new_text: str) -> str:
    lines = block.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.rstrip("\n") == CHOICES:
            break
        if _TEXT_LINE.match(line.rstrip("\n")):
            lines[i] = f"text = {toml_io._string(new_text)}\n"  # noqa: SLF001
            return "".join(lines)
    msg = "no single-line text field before the choices"
    raise ValueError(msg)


def _apply(path_text: str, data: dict, actions: dict[str, Action]) -> tuple[str, int]:
    """The new file text and the number of questions left."""
    header, blocks = _split(path_text)
    if len(blocks) != len(data["questions"]):
        msg = "question blocks and parsed questions disagree"
        raise ValueError(msg)
    kept = []
    for block, q in zip(blocks, data["questions"], strict=True):
        action = actions.get(q["uid"])
        if action is None:
            kept.append(block)
        elif action.action == REWRITE:
            kept.append(_rewrite_block(block, action.new_text))
    if kept:
        header = _COUNT.sub(rf"{len(kept)}\1", header, count=1)
    body = header + "".join(kept)
    return body.rstrip("\n") + "\n", len(kept)


def _check_untouched(before: dict, after_text: str, actions: dict[str, Action]) -> None:
    """Only ``text`` of rewritten questions may differ in what remains."""
    after = tomllib.loads(after_text) if after_text.strip() else {"questions": []}
    expected = [
        q
        for q in before["questions"]
        if actions.get(q["uid"]) is None or actions[q["uid"]].action == REWRITE
    ]
    got = after.get("questions", [])
    if len(expected) != len(got):
        msg = "unexpected number of questions after the edit"
        raise ValueError(msg)
    for old, new in zip(expected, got, strict=True):
        action = actions.get(old["uid"])
        want = dict(old)
        if action is not None:
            want["text"] = action.new_text
        if want != new:
            msg = f"{old['uid']}: more than text changed"
            raise ValueError(msg)
    for key in (
        ("uid", "slug", "subject", "title", "quiz_type") if after_text.strip() else ()
    ):
        if before.get(key) != after.get(key):
            msg = f"header field {key} changed"
            raise ValueError(msg)


# ---------------------------------------------------------------- the run
def _subjects_in_use(root: Path, skip: set[Path]) -> frozenset[str]:
    used: set[str] = set()
    for path in sorted((root / "items").glob("*/*.toml")):
        if path in skip:
            continue
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        if data.get("subject"):
            used.add(data["subject"])
        used.update(q["subject"] for q in data.get("questions", []) if q.get("subject"))
    return frozenset(used)


def repair(
    root: Path,
    mapping_file: Path,
    *,
    words: frozenset[str] | None = None,
    dry_run: bool = False,
) -> Report:
    report = Report()
    removed: dict[str, str] = {}
    deleted_paths: set[Path] = set()
    writes: list[tuple[Path, str | None]] = []
    for path in sorted((root / "items" / "quizzes").glob("*.toml")):
        text = path.read_text(encoding="utf-8")
        data = tomllib.loads(text)
        hits = {
            q["uid"]: classify(q, data["slug"], words)
            for q in data.get("questions", [])
            if pointers.is_pointer_only(q["text"])
            or pointers.has_blank_choice(q.get("choices", []))
        }
        if not hits:
            continue
        report.actions.extend(hits.values())
        new_text, left = _apply(text, data, hits)
        _check_untouched(data, new_text if left else "", hits)
        report.counts[data["slug"]] = (len(data["questions"]), left)
        if left:
            writes.append((path, new_text))
        else:
            writes.append((path, None))
            deleted_paths.add(path)
            report.deleted.append(data["slug"])
            removed[data["uid"]] = data["subject"]
    mapping_text = mapping_file.read_text(encoding="utf-8")
    new_mapping = mapping_text
    if removed:
        keep = _subjects_in_use(root, deleted_paths)
        new_mapping = indiabix.prune_mapping(mapping_text, removed, keep)
        report.mapping_rows_removed = mapping_text.count("\n") - new_mapping.count("\n")
    if not dry_run:
        for path, new_text in writes:
            if new_text is None:
                path.unlink()
            else:
                path.write_text(new_text, encoding="utf-8")
        if new_mapping != mapping_text:
            mapping_file.write_text(new_mapping, encoding="utf-8")
    return report


# ------------------------------------------------------------ the report
def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


_ROW = re.compile(
    r"^\| `([^`]+)` \| `([^`]+)` \| (.*) \| (rewrite|remove) \(([ABC])\) \| (.*) \|$",
)


def parse_report(text: str) -> list[Action]:
    """The actions recorded in a report written by :func:`render_report`."""
    actions = []
    for line in text.splitlines():
        if match := _ROW.match(line):
            slug, uid, old, action, bucket, reason = match.groups()
            actions.append(
                Action(
                    slug,
                    uid,
                    old.replace("\\|", "|"),
                    action,
                    bucket,
                    reason.replace("\\|", "|"),
                ),
            )
    return actions


def merge_report(existing: str, report: Report) -> Report:
    """A report holding the rows already on file plus this run's.

    A later run only sees what is left, so writing its report alone would erase
    the record of earlier removals.
    """
    kept = {a.uid: a for a in parse_report(existing)}
    kept.update({a.uid: a for a in report.actions})
    deleted = sorted({*report.deleted, *_deleted_in(existing)})
    return Report(
        actions=list(kept.values()),
        counts=report.counts,
        deleted=deleted,
        mapping_rows_removed=report.mapping_rows_removed,
    )


def _deleted_in(text: str) -> list[str]:
    for line in text.splitlines():
        if line.startswith("Deleted quiz files: "):
            return re.findall(r"`([^`]+)`", line)
    return []


def render_report(report: Report) -> str:
    dropped = report.of_bucket(DROPPED) + report.of_bucket(UNCERTAIN)
    fixed = report.of_bucket(RECOVERED)
    lines = [
        "# Pointer-only questions",
        "",
        "Generated by `manage.py repair_pointer_questions`. A question whose text only",
        "points at context the IndiaBIX scraper lost (a direction line, passage, figure,",  # noqa: E501
        "circuit or grid) cannot be answered. Those in bucket B or C were removed; the",
        "list below is what to re-scrape with the images. Bucket A questions kept their",  # noqa: E501
        "uid, choices and explanation; only the text was rewritten.",
        "",
        f"- A (text rewritten): {len(fixed)}",
        f"- B (removed, context not in the file): {len(report.of_bucket(DROPPED))}",
        f"- C (removed, uncertain): {len(report.of_bucket(UNCERTAIN))}",
        f"- quiz files deleted (no question left): {len(report.deleted)}",
        "",
    ]
    if report.deleted:
        lines += [
            "Deleted quiz files: "
            + ", ".join(f"`{s}`" for s in sorted(report.deleted)),
            "",
        ]
    header = [
        "| quiz | uid | old text | action | reason |",
        "| --- | --- | --- | --- | --- |",
    ]
    for title, rows in (("Removed (B and C)", dropped), ("Rewritten (A)", fixed)):
        lines += [f"## {title}", "", *header]
        for a in sorted(rows, key=lambda a: (a.slug, a.uid)):
            lines.append(
                f"| `{a.slug}` | `{a.uid}` | {_cell(a.old_text)} "
                f"| {a.action} ({a.bucket}) | {_cell(a.reason)} |",
            )
        lines.append("")
    return "\n".join(lines)


__all__ = [
    "Action",
    "MissingWordlistError",
    "Report",
    "classify",
    "load_wordlists",
    "merge_report",
    "parse_report",
    "render_report",
    "repair",
]
