"""Content as files (phase 7): TOML writer, schema, validator, round trip, loader."""

import random
import tomllib
from typing import TYPE_CHECKING

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from wagtail.models import Site

from pyverse.catalog.contentfiles import export
from pyverse.catalog.contentfiles import files
from pyverse.catalog.contentfiles import loader
from pyverse.catalog.contentfiles import toml_io
from pyverse.catalog.models import ItemSource
from pyverse.catalog.models import ItemStatus
from pyverse.catalog.models import Subject
from pyverse.coding.models import CodingProblem
from pyverse.drills.models import ParsonsProblem
from pyverse.quiz.models import Question
from pyverse.quiz.models import Quiz
from pyverse.topics.models import PracticeHubPage
from pyverse.topics.models import PracticeTopicPage

if TYPE_CHECKING:
    from pathlib import Path

PUZZLES = 3  # seeded by seed_drills
SUBJECTS = {"dsa/stack", "dsa/sorting"}


# ------------------------------------------------------------- TOML writer
def test_toml_writer_round_trips_awkward_strings():
    rng = random.Random(7)  # noqa: S311 - deterministic fuzz, not security
    chars = "ab '\"\\\n\t\r\x00\x7f é€\U0001f600#=[]{}."
    alphabet = [*chars, "'''", "\n\n", "\n'"]

    def text():
        return "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 12)))

    for _ in range(1500):
        data = {
            "a": text(),
            "b": rng.randint(-5, 99),
            "c": rng.random() < 0.5,  # noqa: PLR2004
            "d": [text() for _ in range(3)],
            "t": [{"x": text(), "n": [{"y": text()}]} for _ in range(2)],
        }
        out = toml_io.dumps(data)
        assert tomllib.loads(out) == data
        assert toml_io.dumps(tomllib.loads(out)) == out


# --------------------------------------------------------------- validator
PROBLEM = """\
uid = "problem:two-sum"
slug = "two-sum"
subject = "dsa/stack"
topic = "practice/stack"
title = "Two Sum"
function_name = "two_sum"
techniques = ["Enumerate"]

[[test_cases]]
input = "1"
expected_output = "2"
"""
VOCAB = '[[term]]\nname = "Enumerate"\n'


def tree_of(tmp_path: Path, problem: str = PROBLEM, extra: dict | None = None):
    items = tmp_path / "items" / "problems"
    items.mkdir(parents=True)
    (items / "two-sum.toml").write_text(problem)
    (tmp_path / "vocab").mkdir()
    (tmp_path / "vocab" / "techniques.toml").write_text(VOCAB)
    for rel, text in (extra or {}).items():
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    return files.load_tree(tmp_path, SUBJECTS)


def test_valid_tree_has_no_errors(tmp_path):
    tree = tree_of(tmp_path)
    assert tree.errors == []
    assert [o.uid for o in tree.of_kind("problem")] == ["problem:two-sum"]


@pytest.mark.parametrize(
    ("problem", "needle"),
    [
        (
            PROBLEM.replace('title = "Two Sum"', 'title = "Two Sum"\nbogus = 1'),
            "unknown field 'bogus'",
        ),
        (
            PROBLEM.replace('uid = "problem:two-sum"\n', ""),
            "missing required field 'uid'",
        ),
        (
            PROBLEM.replace('subject = "dsa/stack"', 'subject = "dsa/nope"'),
            "unknown subject",
        ),
        (PROBLEM.replace('"Enumerate"', '"Nope"'), "unknown technique term 'Nope'"),
        (
            PROBLEM.replace("problem:two-sum", "problem:other"),
            "uid 'problem:other' must be",
        ),
        (PROBLEM.replace('title = "Two Sum"', "title = 3"), "title has the wrong type"),
        (
            PROBLEM.replace(
                'title = "Two Sum"',
                'title = "Two Sum"\ndifficulty = "huge"',
            ),
            "difficulty 'huge' is not one of",
        ),
        (PROBLEM.split("[[test_cases]]", maxsplit=1)[0], "at least one test case"),
    ],
)
def test_validator_rejects(tmp_path, problem, needle):
    errors = tree_of(tmp_path, problem).errors
    assert any(needle in e for e in errors), errors


def test_duplicate_uid_and_vocab_slug_collision(tmp_path):
    other = PROBLEM.replace('slug = "two-sum"', 'slug = "other"')
    tree = tree_of(
        tmp_path,
        extra={
            "items/problems/other.toml": other,
            "vocab/techniques.toml": VOCAB + '\n[[term]]\nname = "enumerate"\n',
        },
    )
    assert any("duplicate uid" in e for e in tree.errors)
    assert any(
        "share the slug 'enumerate' without a variant_of link" in e for e in tree.errors
    )


def test_variant_of_allows_a_pending_merge(tmp_path):
    vocab_text = VOCAB + '\n[[term]]\nname = "enumerate"\nvariant_of = "Enumerate"\n'
    assert tree_of(tmp_path, extra={"vocab/techniques.toml": vocab_text}).errors == []


def test_mcq_needs_a_correct_choice(tmp_path):
    quiz = (
        'uid = "quiz:q"\nslug = "q"\nsubject = "dsa/stack"\ntitle = "Q"\n\n'
        '[[questions]]\nuid = "mcq:q-aaaaaaaa"\ntext = "?"\n\n'
        '[[questions.choices]]\ntext = "a"\n\n[[questions.choices]]\ntext = "b"\n'
    )
    tree = tree_of(tmp_path, extra={"items/quizzes/q.toml": quiz})
    assert any("no correct choice" in e for e in tree.errors)


def test_committed_content_is_valid():
    tree = files.load_tree()
    assert tree.errors == []
    assert len(tree.items) > 0


def test_check_command_fails_loudly(tmp_path):
    tree_of(
        tmp_path,
        PROBLEM.replace('title = "Two Sum"', 'title = "Two Sum"\nbogus = 1'),
    )
    with pytest.raises(CommandError, match="unknown field"):
        call_command("check_content_files", root=str(tmp_path))


# ---------------------------------------------------------- database trip


@pytest.fixture
def world():
    root = Site.objects.get(is_default_site=True).root_page
    hub = root.add_child(instance=PracticeHubPage(title="Practice", slug="practice"))
    hub.add_child(instance=PracticeTopicPage(title="Stack", slug="stack"))
    area = Subject.add_root(title="DSA", slug="dsa", order=1)
    area.add_child(title="Stack", slug="stack", order=1)
    area.add_child(title="Sorting", slug="sorting", order=2)
    call_command("seed_drills")
    stack = Subject.objects.get(slug="stack")
    for model in (ParsonsProblem, Quiz, Question):
        model.objects.update(subject=stack)
    topic = PracticeTopicPage.objects.get(slug="stack")
    problem = CodingProblem.objects.create(
        title="Two Sum",
        slug="two-sum",
        topic=topic,
        subject=stack,
        function_name="two_sum",
        description="<p>Find two numbers.</p>",
        starter_code="def two_sum(nums, target):\n    pass\n",
        examples=[
            {"type": "example", "value": {"input": "a", "output": "b", "note": ""}},
        ],
        constraints=[{"type": "item", "value": "1 <= n"}],
        hint_tiers=[
            {"type": "hint", "value": {"tier": "nudge", "text": "<p>Think.</p>"}},
        ],
        test_cases=[
            {
                "type": "test_case",
                "value": {"input": "1", "expected_output": "2", "is_hidden": False},
            },
        ],
        source=ItemSource.REPO,
    )
    problem.patterns.add("Hash Map")
    problem.techniques.add("Enumerate", "enumerate")
    return problem


@pytest.mark.django_db
def test_round_trip_is_byte_identical_and_second_load_changes_nothing(world, tmp_path):
    first = tmp_path / "a"
    result = export.export_items(first)
    export.export_vocab(first, result.objects)
    assert result.written["problem"] == 1
    assert result.written["puzzle"] == PUZZLES
    assert result.written["quiz"] == 1

    tree = files.load_tree(first, {"dsa/stack", "dsa/sorting"})
    assert tree.errors == []
    report = loader.load_tree(tree)
    assert report.changed() == 0
    assert report.unchanged["problem"] == 1

    second = tmp_path / "b"
    again = export.export_items(second)
    export.export_vocab(second, again.objects)
    names = sorted(p.relative_to(first) for p in first.rglob("*.toml"))
    assert names == sorted(p.relative_to(second) for p in second.rglob("*.toml"))
    for name in names:
        assert (first / name).read_bytes() == (second / name).read_bytes()


@pytest.mark.django_db
def test_create_path_rebuilds_rows_with_the_same_uids(world, tmp_path):
    result = export.export_items(tmp_path)
    export.export_vocab(tmp_path, result.objects)
    uids = set(Question.objects.values_list("uid", flat=True))
    pks = dict(CodingProblem.objects.values_list("uid", "pk"))
    Question.objects.all().delete()
    Quiz.objects.all().delete()
    ParsonsProblem.objects.all().delete()
    CodingProblem.objects.all().delete()

    tree = files.load_tree(tmp_path, {"dsa/stack", "dsa/sorting"})
    report = loader.load_tree(tree)
    assert report.created["problem"] == 1
    assert report.created["puzzle"] == PUZZLES
    assert report.created["quiz"] == 1
    assert set(Question.objects.values_list("uid", flat=True)) == uids
    assert set(pks) == set(CodingProblem.objects.values_list("uid", flat=True))
    row = CodingProblem.objects.get(uid="problem:two-sum")
    assert row.source == ItemSource.REPO
    assert sorted(row.techniques.names()) == ["Enumerate", "enumerate"]
    # and loading again is a no-op
    assert loader.load_tree(tree).changed() == 0
    # exporting what was just created gives the same files
    other = tmp_path.parent / (tmp_path.name + "-again")
    export.export_items(other)
    originals = sorted((tmp_path / "items").rglob("*.toml"))
    assert originals
    for path in originals:
        assert path.read_bytes() == (other / path.relative_to(tmp_path)).read_bytes()


@pytest.mark.django_db
def test_admin_items_are_never_overwritten_or_retired(world, tmp_path):
    result = export.export_items(tmp_path)
    export.export_vocab(tmp_path, result.objects)
    mine = CodingProblem.objects.create(
        title="Mine",
        slug="mine",
        function_name="mine",
        subject=Subject.objects.get(slug="stack"),
    )
    assert mine.source == ItemSource.ADMIN
    CodingProblem.objects.filter(pk=world.pk).update(
        title="Edited in admin",
        source=ItemSource.ADMIN,
    )

    tree = files.load_tree(tmp_path, SUBJECTS)
    report = loader.load_tree(tree)
    assert report.skipped_admin == ["problem:two-sum"]
    world.refresh_from_db()
    mine.refresh_from_db()
    assert world.title == "Edited in admin"
    assert mine.status == ItemStatus.PUBLISHED  # not retired: it is admin-owned

    adopted = loader.load_tree(tree, adopt=True)
    world.refresh_from_db()
    assert adopted.updated["problem"] == 1
    assert world.title == "Two Sum"
    assert world.source == ItemSource.REPO


@pytest.mark.django_db
def test_repo_item_without_a_file_is_retired_not_deleted(world, tmp_path):
    result = export.export_items(tmp_path)
    export.export_vocab(tmp_path, result.objects)
    (tmp_path / "items/problems/two-sum.toml").unlink()
    extra = CodingProblem.objects.create(
        title="Gone",
        slug="gone",
        function_name="gone",
        subject=Subject.objects.get(slug="stack"),
        source=ItemSource.REPO,
        test_cases=[
            {
                "type": "test_case",
                "value": {"input": "1", "expected_output": "2", "is_hidden": False},
            },
        ],
    )
    # the only problem file is gone: an empty kind retires nothing (guard)
    loader.load_tree(files.load_tree(tmp_path, SUBJECTS))
    extra.refresh_from_db()
    assert extra.status == ItemStatus.PUBLISHED
    # with one file present, the unlisted repo problem is retired
    (tmp_path / "items/problems").mkdir(exist_ok=True)
    keep = export.render(
        export.problem_to_schema(CodingProblem.objects.get(slug="two-sum"), []),
    )
    (tmp_path / "items/problems/two-sum.toml").write_text(keep)
    report = loader.load_tree(files.load_tree(tmp_path, SUBJECTS))
    extra.refresh_from_db()
    assert extra.status == ItemStatus.RETIRED
    assert report.retired["problem"] == 1
    assert CodingProblem.objects.filter(slug="gone").exists()


@pytest.mark.django_db
def test_unknown_subject_in_database_writes_nothing(world, tmp_path):
    result = export.export_items(tmp_path)
    export.export_vocab(tmp_path, result.objects)
    path = tmp_path / "items/problems/two-sum.toml"
    path.write_text(
        path.read_text()
        .replace("dsa/stack", "dsa/sorting")
        .replace("two-sum", "two-sum"),
    )
    CodingProblem.objects.filter(slug="two-sum").update(source=ItemSource.REPO)
    Subject.objects.filter(slug="sorting").delete()
    tree = files.load_tree(tmp_path, SUBJECTS)
    with pytest.raises(loader.LoadError, match="not in the database"):
        loader.load_tree(tree)


@pytest.mark.django_db
def test_editorial_approach_code_and_pythonic_fields_survive_a_round_trip(
    world,
    tmp_path,
):
    """Approach ``code`` used to be dropped by the exporter and the schema."""
    world.solution_code = "def two_sum(nums, target):\n    return [0, 1]\n"
    world.editorial_approaches = [
        {
            "type": "approach",
            "value": {
                "name": "Pairs",
                "description": "<p>Try all.</p>",
                "time_complexity": "O(n^2)",
                "space_complexity": "O(1)",
                "is_optimal": False,
                "code": "def two_sum(nums, target):\n    return [0, 1]\n",
                "pythonic_code": (
                    "def two_sum(nums, target):\n    return [0, 1]  # idiomatic\n"
                ),
                "pythonic": "<p><code>enumerate</code> beats indexing.</p>",
            },
        },
    ]
    world.save()
    first = tmp_path / "a"
    result = export.export_items(first)
    export.export_vocab(first, result.objects)
    assert result.written["problem"] == 1  # ExportError would have been raised
    text = next(first.rglob("two-sum.toml")).read_text(encoding="utf-8")
    for key in ("code", "pythonic_code", "pythonic"):
        assert f"\n{key} = " in text

    tree = files.load_tree(first, {"dsa/stack", "dsa/sorting"})
    assert tree.errors == []
    assert loader.load_tree(tree).changed() == 0  # the DB already matches the files

    world.editorial_approaches = []
    world.save()
    assert loader.load_tree(tree).changed() >= 1  # loading restores it from the files
    world.refresh_from_db()
    value = world.editorial_approaches[0].value
    assert value["code"].startswith("def two_sum")
    assert "idiomatic" in value["pythonic_code"]
    assert "enumerate" in value["pythonic"].source
