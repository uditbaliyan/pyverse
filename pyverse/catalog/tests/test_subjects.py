import re
import textwrap
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError

from pyverse.catalog.models import Subject
from pyverse.catalog.subject_mapping import MappingError
from pyverse.catalog.subject_mapping import load_mapping
from pyverse.catalog.subject_mapping import upsert_subjects
from pyverse.drills.seed_data import PROBLEM_DRILL_SUBJECTS

ROOT = Path(__file__).resolve().parents[3]
PROPOSAL = ROOT / "docs" / "restructure" / "subject-mapping.toml"


def write(tmp_path, text):
    """Write a mapping file. ``seed_drills`` also creates the Black Box / Predict
    topic pages, which these hand-written files are not about, so any
    ``[drill_topic]`` table gets them mapped to the file's first subject."""
    text = textwrap.dedent(text)
    first = re.search(r'^\s*path = "([^"]+)"', text, re.MULTILINE)
    if first and re.search(r"^\s*\[drill_topic\]\n", text, re.MULTILINE):
        extra = "".join(
            f'"practice/{kind}/{path.replace("/", "-")}" = "{first.group(1)}"\n'
            for kind in ("blackbox", "predict", "parsons")
            for path in PROBLEM_DRILL_SUBJECTS
        )
        text = re.sub(
            r"^(\s*\[drill_topic\]\n)",
            lambda m: m.group(1) + extra,
            text,
            count=1,
            flags=re.MULTILINE,
        )
    f = tmp_path / "m.toml"
    f.write_text(text, encoding="utf-8")
    return f


def test_committed_proposal_is_valid():
    mapping = load_mapping(PROPOSAL)
    paths = {s["path"] for s in mapping.subjects}
    assert {"python-basics", "dsa", "dsa/stack"} <= paths
    for table in mapping.pages.values():
        assert all(v in paths for v in table.values())


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ('[[subject]]\npath = "a/b"\ntitle = "B"\n', "parent 'a' must be listed"),
        ('[[subject]]\npath = "page"\ntitle = "P"\n', "reserved"),
        ('[[subject]]\npath = "Bad Slug"\ntitle = "P"\n', "bad slug"),
        (
            '[[subject]]\npath = "a"\ntitle = "A"\n[practice_topic]\n"p/x" = "zz"\n',
            "no such subject",
        ),
        (
            (
                '[[subject]]\npath = "a"\ntitle = "A"\n'
                '[[subject]]\npath = "a"\ntitle = "A2"\n'
            ),
            "listed twice",
        ),
        ("[nonsense]\nx = 1\n", "unknown top-level key"),
    ],
)
def test_invalid_mapping_files_are_rejected(tmp_path, body, message):
    with pytest.raises(MappingError, match=message):
        load_mapping(write(tmp_path, body))


@pytest.mark.django_db
def test_subject_tree_slug_paths_and_ordering(tmp_path):
    entries = load_mapping(
        write(
            tmp_path,
            """
            [[subject]]
            path = "a"
            title = "A"
            [[subject]]
            path = "a/z"
            title = "Zed"
            order = 1
            [[subject]]
            path = "a/b"
            title = "Bee"
            order = 2
            [[subject]]
            path = "a/z/deep"
            title = "Deep"
            """,
        ),
    ).subjects
    nodes = upsert_subjects(entries)
    assert Subject.get_by_slug_path("a/z/deep") == nodes["a/z/deep"]
    assert nodes["a/z/deep"].slug_path == "a/z/deep"
    assert [c.slug for c in nodes["a"].children_ordered()] == ["z", "b"]
    assert Subject.get_by_slug_path("a/missing") is None
    # a second upsert changes nothing
    before = list(Subject.objects.values_list("pk", "path", "title", "order"))
    upsert_subjects(entries)
    assert list(Subject.objects.values_list("pk", "path", "title", "order")) == before


@pytest.mark.django_db
def test_sibling_slug_must_be_unique_and_not_reserved():
    root = Subject.add_root(title="A", slug="a")
    root.add_child(title="B", slug="b")
    other = root.add_child(title="C", slug="c")
    other.slug = "b"
    with pytest.raises(ValidationError, match="sibling"):
        other.clean()
    other.slug = "puzzles"
    with pytest.raises(ValidationError, match="reserved"):
        other.clean()


@pytest.fixture
def seeded(db):
    from wagtail.models import Page  # noqa: PLC0415
    from wagtail.models import Site  # noqa: PLC0415

    from pyverse.topics.models import PracticeHubPage  # noqa: PLC0415

    if not Site.objects.filter(is_default_site=True).exists():
        root = Page.get_first_root_node()
        home = root.add_child(title="Home", slug="home")
        Site.objects.create(hostname="localhost", root_page=home, is_default_site=True)
    home = Page.objects.get(slug="home")
    hub = home.add_child(instance=PracticeHubPage(title="Practice", slug="practice"))
    call_command("seed_drills", verbosity=0)
    return hub


def test_committed_mapping_covers_every_seeded_drill_page(seeded):
    from pyverse.catalog.subject_mapping import page_key  # noqa: PLC0415
    from pyverse.drills.models import DrillTopicPage  # noqa: PLC0415

    mapped = load_mapping(PROPOSAL).pages["drill_topic"]
    keys = {page_key(p) for p in DrillTopicPage.objects.all()}
    assert keys - set(mapped) == set()  # every seeded page maps to a subject
    assert any(k.startswith("practice/blackbox/") for k in keys)
    assert any(k.startswith("practice/predict/") for k in keys)


def test_apply_fails_loudly_on_unmapped_and_writes_nothing(seeded, tmp_path):
    from pyverse.coding.models import CodingProblem  # noqa: PLC0415
    from pyverse.topics.models import PracticeTopicPage  # noqa: PLC0415

    seeded.add_child(instance=PracticeTopicPage(title="Stack", slug="stack"))
    f = write(
        tmp_path,
        """
        [[subject]]
        path = "dsa"
        title = "DSA"
        [drill_topic]
        "practice/parsons/control-flow-and-loops" = "dsa"
        "practice/parsons/comprehensions" = "dsa"
        "drills/quiz/python-basics" = "dsa"
        """,
    )
    with pytest.raises(
        CommandError,
        match=r"\[practice_topic\] practice/stack: unmapped",
    ):
        call_command("apply_subject_mapping", file=f)
    assert Subject.objects.count() == 0  # rolled back, subjects included
    assert CodingProblem.objects.filter(subject__isnull=False).count() == 0


def test_apply_assigns_items_and_is_idempotent(seeded, tmp_path):
    from pyverse.drills.models import ParsonsProblem  # noqa: PLC0415
    from pyverse.quiz.models import Question  # noqa: PLC0415
    from pyverse.quiz.models import Quiz  # noqa: PLC0415

    f = write(
        tmp_path,
        """
        [[subject]]
        path = "basics"
        title = "Basics"
        [[subject]]
        path = "basics/loops"
        title = "Loops"
        [[subject]]
        path = "basics/quizzes"
        title = "Quizzes"
        [drill_topic]
        "practice/parsons/control-flow-and-loops" = "basics/loops"
        "practice/parsons/comprehensions" = "basics/loops"
        "drills/quiz/python-basics" = "basics/quizzes"
        """,
    )

    def snapshot():
        return (
            list(Subject.objects.values_list("pk", "path")),
            list(
                ParsonsProblem.objects.values_list(
                    "pk",
                    "uid",
                    "subject_id",
                    "updated_at",
                ),
            ),
            list(Question.objects.values_list("pk", "uid", "subject_id")),
        )

    call_command("apply_subject_mapping", file=f, verbosity=0)
    first = snapshot()
    assert all(
        p.subject.slug_path == "basics/loops" for p in ParsonsProblem.objects.all()
    )
    quiz_subject = Quiz.objects.get().subject
    assert quiz_subject.slug_path == "basics/quizzes"
    assert {q.subject_id for q in Question.objects.all()} == {quiz_subject.pk}
    call_command("apply_subject_mapping", file=f, verbosity=0)
    assert snapshot() == first  # same pks, uids, subjects; updated_at untouched


def test_dry_run_writes_nothing(seeded, tmp_path):
    f = write(
        tmp_path,
        """
        [[subject]]
        path = "basics"
        title = "Basics"
        [drill_topic]
        "practice/parsons/control-flow-and-loops" = "basics"
        "practice/parsons/comprehensions" = "basics"
        "drills/quiz/python-basics" = "basics"
        """,
    )
    call_command("apply_subject_mapping", file=f, dry_run=True, verbosity=0)
    assert Subject.objects.count() == 0


def test_conflicting_quiz_topics_need_an_override(seeded, tmp_path):
    from pyverse.quiz.models import Quiz  # noqa: PLC0415
    from pyverse.topics.models import PracticeTopicPage  # noqa: PLC0415

    topic = seeded.add_child(instance=PracticeTopicPage(title="Stack", slug="stack"))
    quiz = Quiz.objects.get()
    Quiz.objects.filter(pk=quiz.pk).update(topic=topic)
    body = """
        [[subject]]
        path = "a"
        title = "A"
        [[subject]]
        path = "b"
        title = "B"
        [practice_topic]
        "practice/stack" = "a"
        [drill_topic]
        "practice/parsons/control-flow-and-loops" = "a"
        "practice/parsons/comprehensions" = "a"
        "drills/quiz/python-basics" = "b"
        """
    with pytest.raises(CommandError, match="add a \\[quiz\\] override"):
        call_command("apply_subject_mapping", file=write(tmp_path, body), verbosity=0)
    ok = body + f'[quiz]\n"{quiz.uid}" = "b"\n'
    call_command("apply_subject_mapping", file=write(tmp_path, ok), verbosity=0)
    assert Quiz.objects.get().subject.slug_path == "b"


def test_empty_lms_table_leaves_topic_pages_unmapped(seeded, tmp_path):
    from pyverse.lms.models import TopicPage  # noqa: PLC0415

    home = seeded.get_parent()
    from pyverse.lms.models import LMSIndexPage  # noqa: PLC0415

    index = home.add_child(instance=LMSIndexPage(title="Learn", slug="learn"))
    topic = index.add_child(instance=TopicPage(title="Basics", slug="basics"))
    f = write(
        tmp_path,
        """
        [[subject]]
        path = "a"
        title = "A"
        [drill_topic]
        "practice/parsons/control-flow-and-loops" = "a"
        "practice/parsons/comprehensions" = "a"
        "drills/quiz/python-basics" = "a"
        """,
    )
    call_command("apply_subject_mapping", file=f, verbosity=0)
    topic.refresh_from_db()
    assert topic.subject_id is None
