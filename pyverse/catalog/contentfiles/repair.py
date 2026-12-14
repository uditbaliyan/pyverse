"""Repair quiz files that were written outside ``import_indiabix``.

Two defects kept ``load_content_files`` from loading the bulk IndiaBIX quizzes:

* ``subject`` was the bare area (``"microbiology"``) and was never registered in
  ``subject-mapping.toml``. The importer's convention is ``<area>/<sub-topic>``
  (slug ``<area>-<sub-topic>``), so the sub-topic is recovered from the slug.
* questions with identical text (a direction line whose passage was lost in
  scraping) all got the same ``uid``. ``question_uid`` already defines the fix:
  first keeps the bare hash, later ones get ``-2``, ``-3``, ... in file order.

Edits are made to the text, line by line, so nothing else in a file changes.
Running it again changes nothing.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path
from types import SimpleNamespace

from pyverse.catalog import indiabix

_SUBJECT = re.compile(r'^subject = "[^"]*"$', re.MULTILINE)
_QUESTION_UID = re.compile(r'^uid = "(mcq:[^"]+)"$', re.MULTILINE)


@dataclass
class RepairReport:
    files: int = 0
    subjects_fixed: int = 0
    uids_fixed: int = 0
    skipped: list[str] = field(default_factory=list)


def dedupe_uids(text: str) -> tuple[str, int]:
    """Give repeated question uids ``-2``, ``-3`` ... in file order."""
    original = set(_QUESTION_UID.findall(text))
    seen: set[str] = set()
    fixed = 0

    def pick(match: re.Match) -> str:
        nonlocal fixed
        uid = match.group(1)
        if uid not in seen:
            seen.add(uid)
            return match.group(0)
        n = 2
        while f"{uid}-{n}" in original or f"{uid}-{n}" in seen:
            n += 1
        seen.add(f"{uid}-{n}")
        fixed += 1
        return f'uid = "{uid}-{n}"'

    return _QUESTION_UID.sub(pick, text), fixed


def area_subject(subject: str, slug: str) -> str | None:
    """``("microbiology", "microbiology-bacteria")`` -> ``"microbiology/bacteria"``."""
    if "/" in subject:
        return subject
    prefix = subject + "-"
    if slug.startswith(prefix) and len(slug) > len(prefix):
        return f"{subject}/{slug[len(prefix):]}"
    return None


def _hand_written_subjects(mapping_text: str) -> set[str]:
    """Subject paths declared outside the generated block (never re-register them)."""
    span = indiabix._block(mapping_text, indiabix.SUB_BEGIN, indiabix.SUB_END)  # noqa: SLF001
    if span:
        mapping_text = mapping_text[: span[0]] + mapping_text[span[1] :]
    mapping_text = re.sub(  # the quiz block is plain table data, not a subject
        r"^\[quiz\].*\Z",
        "",
        mapping_text,
        flags=re.MULTILINE | re.DOTALL,
    )
    return {s["path"] for s in tomllib.loads(mapping_text).get("subject", [])}


def repair(
    root: Path,
    mapping_file: Path,
    *,
    dry_run: bool = False,
) -> RepairReport:
    report = RepairReport()
    built = []
    hand = _hand_written_subjects(mapping_file.read_text(encoding="utf-8"))
    for path in sorted((root / "items" / "quizzes").glob("*.toml")):
        report.files += 1
        text = path.read_text(encoding="utf-8")
        data = tomllib.loads(text)
        subject = area_subject(data.get("subject", ""), data.get("slug", ""))
        if subject is None:
            report.skipped.append(
                f"{path.name}: cannot derive <area>/<sub-topic> from "
                f"subject {data.get('subject')!r} and slug {data.get('slug')!r}",
            )
            continue
        if subject != data["subject"]:
            text = _SUBJECT.sub(f'subject = "{subject}"', text, count=1)
            report.subjects_fixed += 1
        text, fixed = dedupe_uids(text)
        report.uids_fixed += fixed
        if not dry_run:
            path.write_text(text, encoding="utf-8")
        category = data.get("instructions", "").partition(":")[0].strip()
        built.append(
            indiabix.Built(
                quiz=SimpleNamespace(uid=data["uid"], subject=subject),
                area_slug=subject.partition("/")[0],
                area_title=category or subject.partition("/")[0],
                subject_title=data.get("title") or subject.partition("/")[2],
            ),
        )
    if built and not dry_run:
        original = mapping_file.read_text(encoding="utf-8")
        mapping_file.write_text(
            indiabix.update_mapping(original, built, frozenset(hand)),
            encoding="utf-8",
        )
    return report
