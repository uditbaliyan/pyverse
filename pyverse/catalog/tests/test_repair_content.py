"""`repair_content_files`: bare-area subjects and repeated question uids."""

from __future__ import annotations

from pathlib import Path

import pytest

from pyverse.catalog.contentfiles import repair

QUIZ = """uid = "quiz:microbiology-bacteria"
slug = "microbiology-bacteria"
subject = "{subject}"
title = "Bacteria"
quiz_type = "mcq"
instructions = "Microbiology: 3 multiple-choice questions."
{questions}"""

QUESTION = """
[[questions]]
uid = "{uid}"
text = "{text}"

[[questions.choices]]
text = "a"
is_correct = true

[[questions.choices]]
text = "b"
"""

MAPPING = """[[subject]]
path = "python-basics"
title = "Python Basics"
order = 10

[practice_topic]

[quiz]
"""


def write(tmp_path: Path, subject: str, uids: list[str]) -> tuple[Path, Path]:
    folder = tmp_path / "items" / "quizzes"
    folder.mkdir(parents=True)
    questions = "".join(QUESTION.format(uid=u, text=f"q{i}") for i, u in enumerate(uids))
    (folder / "microbiology-bacteria.toml").write_text(
        QUIZ.format(subject=subject, questions=questions),
        encoding="utf-8",
    )
    mapping = tmp_path / "mapping.toml"
    mapping.write_text(MAPPING, encoding="utf-8")
    return folder / "microbiology-bacteria.toml", mapping


def test_dedupe_follows_question_uid_naming():
    text = 'uid = "mcq:a-1"\nuid = "mcq:a-1"\nuid = "mcq:a-1"\nuid = "mcq:a-1-2"\n'
    fixed, n = repair.dedupe_uids(text)
    assert n == 2
    uids = [line.split('"')[1] for line in fixed.splitlines()]
    assert len(set(uids)) == 4
    assert uids[0] == "mcq:a-1"  # the first keeps the bare hash


def test_area_subject_needs_the_slug_to_start_with_the_area():
    assert repair.area_subject("microbiology", "microbiology-bacteria") == (
        "microbiology/bacteria"
    )
    assert repair.area_subject("a/b", "a-b") == "a/b"
    assert repair.area_subject("microbiology", "other-bacteria") is None


@pytest.mark.parametrize("dry_run", [True, False])
def test_repair_rewrites_files_and_registers_subjects(tmp_path, dry_run):
    path, mapping = write(
        tmp_path,
        "microbiology",
        ["mcq:microbiology-bacteria-aaaaaaaa"] * 2 + ["mcq:microbiology-bacteria-bbbbbbbb"],
    )
    before = path.read_text(encoding="utf-8")

    report = repair.repair(tmp_path, mapping, dry_run=dry_run)

    assert (report.subjects_fixed, report.uids_fixed) == (1, 1)
    if dry_run:
        assert path.read_text(encoding="utf-8") == before
        return
    text = path.read_text(encoding="utf-8")
    assert 'subject = "microbiology/bacteria"' in text
    assert 'uid = "mcq:microbiology-bacteria-aaaaaaaa-2"' in text
    registered = mapping.read_text(encoding="utf-8")
    assert 'path = "microbiology/bacteria"' in registered
    assert '"quiz:microbiology-bacteria" = "microbiology/bacteria"' in registered
    assert registered.count('path = "python-basics"') == 1  # hand-written one untouched

    again = repair.repair(tmp_path, mapping)  # idempotent
    assert (again.subjects_fixed, again.uids_fixed) == (0, 0)
    assert mapping.read_text(encoding="utf-8") == registered
