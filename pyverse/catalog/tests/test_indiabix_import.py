"""``import_indiabix``: JSONL -> quiz TOML + generated subject-mapping blocks."""

import json
import re
import tomllib

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from pyverse.catalog import indiabix
from pyverse.catalog.contentfiles import files
from pyverse.catalog.subject_mapping import load_mapping

REAL_MAPPING = files.MAPPING_FILE
TWO = 2
FOUR = 4

# Awkward names copied from the real structured_topics/ tree (repeats across categories,
# punctuation, '#', '+', '_').
KNOWN_NAMES = {
    "C Programming": ["Input _ Output", "Structures, Unions, Enums", "Const", "Arrays"],
    "C# Programming": ["Arrays", "Structures"],
    "C++ Programming": ["Functions", "OOPS Concepts"],
    "Arithmetic Aptitude": [
        "Banker's Discount",
        "Problems on H.C.F and L.C.M",
        "Alligation or Mixture",
    ],
    "Python Programming": ["Arrays", "Console Input_Output"],
    "Microbiology": [
        "Rhabdoviridae, Caliciviridae and  Astroviridae",
        "Fungi - Molds and Yeasts",
    ],
    "Computer Science": [
        "Disk Operating System (DOS)",
        "Object Oriented Programming Using C++",
        "Networking",
    ],
    "Networking": ["TCP_IP", "IPv6"],
    "Database": ["JDBC, Java Server Pages, and MySQL", "ODBC, OLE DB, ADO, and ASP"],
    "Java Programming": ["Java.lang Class"],
}


def rec(n, text="What is 2 + 2?", options=None, answer="B", **extra):
    base = {
        "main_category": "Arithmetic Aptitude",
        "sub_topic": "Alligation or Mixture",
        "source_url": "https://example.test/page/",
        "question_number": n,
        "question_text": text,
        "options": options or {"A": "3", "B": "4", "C": "5", "D": "6"},
        "correct_answer": answer,
        "explanation": "Because.",
        "discussion_url": "https://example.test/d",
    }
    return base | extra


def write(
    tmp_path,
    rows,
    name="Alligation or Mixture.jsonl",
    category="Arithmetic Aptitude",
):
    folder = tmp_path / "src" / category
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(
        "\n".join(r if isinstance(r, str) else json.dumps(r) for r in rows) + "\n",
        encoding="utf-8",
    )
    return tmp_path / "src"


@pytest.fixture
def sandbox(tmp_path):
    mapping = tmp_path / "subject-mapping.toml"
    mapping.write_text(REAL_MAPPING.read_text(encoding="utf-8"), encoding="utf-8")
    return tmp_path, tmp_path / "content", mapping


def test_slugs_of_awkward_names():
    cases = {
        "C# Programming": "c-sharp-programming",
        "C++ Programming": "c-plus-plus-programming",
        "C Programming": "c-programming",
        "Input _ Output": "input-output",
        "Banker's Discount": "bankers-discount",
        "Problems on H.C.F and L.C.M": "problems-on-h-c-f-and-l-c-m",
        "Rhabdoviridae, Caliciviridae and  Astroviridae": (
            "rhabdoviridae-caliciviridae-and-astroviridae"
        ),
        "Disk Operating System (DOS)": "disk-operating-system-dos",
        "Fungi - Molds and Yeasts": "fungi-molds-and-yeasts",
        "Java.lang Class": "java-lang-class",
    }
    for name, slug in cases.items():
        assert indiabix.slugify(name) == slug


def test_every_known_category_and_sub_topic_gets_a_valid_unique_slug():
    names = KNOWN_NAMES
    slug = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    seen = set()
    for category, subs in names.items():
        for sub in subs:
            quiz_slug = f"{indiabix.slugify(category)}-{indiabix.slugify(sub)}"
            assert slug.match(quiz_slug), quiz_slug
            assert quiz_slug not in seen
            seen.add(quiz_slug)


def test_import_builds_a_valid_quiz_and_mapping(tmp_path, sandbox):
    base, content, mapping = sandbox
    src = write(base, [rec(1), rec(2, "What is 3 + 3?", answer="D")])
    report = indiabix.run(src, content, mapping)
    assert (report.imported, report.quizzes) == (
        2,
        ["arithmetic-aptitude-alligation-or-mixture"],
    )
    data = tomllib.loads(
        (
            content / "items/quizzes/arithmetic-aptitude-alligation-or-mixture.toml"
        ).read_text(),
    )
    assert data["subject"] == "arithmetic-aptitude/alligation-or-mixture"
    assert data["quiz_type"] == "mcq"
    q1, q2 = data["questions"]
    assert [c["text"] for c in q1["choices"]] == ["3", "4", "5", "6"]
    assert [bool(c.get("is_correct")) for c in q1["choices"]] == [
        False,
        True,
        False,
        False,
    ]
    assert [bool(c.get("is_correct")) for c in q2["choices"]] == [
        False,
        False,
        False,
        True,
    ]
    tree = files.load_tree(content, subjects=indiabix_subjects(mapping))
    assert tree.errors == []


def indiabix_subjects(mapping):
    return {s["path"] for s in load_mapping(mapping).subjects}


def test_rerun_is_idempotent_and_accumulates(tmp_path, sandbox):
    base, content, mapping = sandbox
    src = write(base, [rec(1)])
    indiabix.run(src, content, mapping)
    first = (
        mapping.read_text(),
        sorted(p.name for p in (content / "items/quizzes").iterdir()),
    )
    indiabix.run(src, content, mapping)
    assert (
        mapping.read_text(),
        sorted(p.name for p in (content / "items/quizzes").iterdir()),
    ) == first
    # a second sub-topic keeps the first one's entries
    other = [rec(1, sub_topic="Area")]
    write(base, other, name="Area.jsonl")
    indiabix.run(base / "src", content, mapping)
    text = mapping.read_text()
    assert text.count("# >>> indiabix subjects") == 1
    assert "arithmetic-aptitude/area" in text
    assert "arithmetic-aptitude/alligation-or-mixture" in text
    # the sandbox mapping is a copy of the real one, so count these two entries
    # (each exactly once), not everything the committed file already registers
    for uid in ("area", "alligation-or-mixture"):
        assert text.count(f'"quiz:arithmetic-aptitude-{uid}" =') == 1
    assert indiabix_subjects(mapping) >= {"arithmetic-aptitude/area"}


def test_unusable_records_are_skipped_and_reported_not_fixed(tmp_path, sandbox):
    base, content, mapping = sandbox
    rows = [
        rec(1),
        "{not json",
        rec(3, answer="Z"),
        {k: v for k, v in rec(4).items() if k != "options"},
        rec(5, options={"A": "x", "B": ""}),
        rec(1),  # exact repeat of the first
    ]
    report = indiabix.run(write(base, rows), content, mapping)
    assert report.imported == 1
    assert len(report.invalid) == FOUR
    assert len(report.duplicates) == 1
    assert any("not one of" in m for m in report.invalid)


def test_question_number_is_not_a_key(tmp_path, sandbox):
    """Numbers restart on every source page, so the same number twice is fine."""
    base, content, mapping = sandbox
    report = indiabix.run(
        write(base, [rec(1, "First?"), rec(1, "Second?")]),
        content,
        mapping,
    )
    assert report.imported == TWO
    assert report.duplicates == []


def test_flattened_fraction_options_are_counted_but_kept(tmp_path, sandbox):
    base, content, mapping = sandbox
    options = {"A": "1 3", "B": "1 4", "C": "1 5", "D": "1 7"}
    report = indiabix.run(
        write(base, [rec(1, options=options, answer="C")]),
        content,
        mapping,
    )
    assert report.flattened_fractions == 1
    text = next((content / "items/quizzes").glob("*.toml")).read_text()
    assert 'text = "1 3"' in text


def test_records_are_grouped_by_their_own_fields_not_the_file_name(tmp_path, sandbox):
    base, content, mapping = sandbox
    rows = [rec(1), rec(2, "Other?", sub_topic="Area")]
    report = indiabix.run(write(base, rows, name="mixed.jsonl"), content, mapping)
    assert sorted(report.quizzes) == [
        "arithmetic-aptitude-alligation-or-mixture",
        "arithmetic-aptitude-area",
    ]
    assert any("file name differs" in w for w in report.warnings)


def test_reserved_subject_slug_is_an_error_and_writes_nothing(tmp_path, sandbox):
    base, content, mapping = sandbox
    before = mapping.read_text()
    report = indiabix.run(write(base, [rec(1, sub_topic="Problems")]), content, mapping)
    assert report.errors
    assert not content.exists()
    assert mapping.read_text() == before


def test_a_hand_written_quiz_is_never_overwritten(tmp_path, sandbox):
    base, content, mapping = sandbox
    quizzes = content / "items/quizzes"
    quizzes.mkdir(parents=True)
    target = quizzes / "arithmetic-aptitude-alligation-or-mixture.toml"
    target.write_text(
        'uid = "quiz:x"\nsubject = "dsa/arrays-and-hashing"\n',
        encoding="utf-8",
    )
    report = indiabix.run(write(base, [rec(1)]), content, mapping)
    assert any("not overwritten" in e for e in report.errors)
    assert "dsa/arrays-and-hashing" in target.read_text()


def test_dry_run_writes_nothing(tmp_path, sandbox):
    base, content, mapping = sandbox
    before = mapping.read_text()
    report = indiabix.run(write(base, [rec(1)]), content, mapping, dry_run=True)
    assert report.imported == 1
    assert not content.exists()
    assert mapping.read_text() == before


def test_command_reports_and_fails_on_missing_source(tmp_path, sandbox):
    with pytest.raises(CommandError):
        call_command("import_indiabix", str(tmp_path / "nope"))
    base, content, mapping = sandbox
    call_command(
        "import_indiabix",
        str(write(base, [rec(1)])),
        content_root=str(content),
        mapping_file=str(mapping),
    )
    assert (content / "items/quizzes").exists()
