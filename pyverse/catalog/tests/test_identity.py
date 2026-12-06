import subprocess
from pathlib import Path

import pytest
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from pyverse.catalog.uids import question_hash
from pyverse.catalog.uids import question_uid
from pyverse.drills.models import ParsonsProblem
from pyverse.quiz.models import Question
from pyverse.quiz.models import Quiz

HASH_LEN = 8
ROOT = Path(__file__).resolve().parents[3]


def test_question_hash_ignores_case_and_whitespace():
    assert question_hash("What  is X?") == question_hash(" what is x? ")
    assert len(question_hash("x")) == HASH_LEN


def test_duplicate_text_in_one_quiz_gets_deterministic_suffix():
    taken: set[str] = set()
    first = question_uid("q", "Same?", taken)
    second = question_uid("q", "same?", taken)
    assert second == f"{first}-2"


@pytest.fixture
def seeded(db):
    from wagtail.models import Page  # noqa: PLC0415
    from wagtail.models import Site  # noqa: PLC0415

    if not Site.objects.filter(is_default_site=True).exists():
        root = Page.get_first_root_node()
        home = root.add_child(title="Home", slug="home")
        Site.objects.create(hostname="localhost", root_page=home, is_default_site=True)
    call_command("seed_drills", verbosity=0)


def _snapshot():
    return (
        sorted(Question.objects.values_list("pk", "uid", "status")),
        sorted(Quiz.objects.values_list("pk", "uid")),
        sorted(ParsonsProblem.objects.values_list("pk", "uid", "status")),
    )


def test_seed_is_idempotent_and_keeps_primary_keys(seeded):
    before = _snapshot()
    assert before[0], "seed produced no questions"
    call_command("seed_drills", verbosity=0)
    assert _snapshot() == before


def test_every_item_has_a_uid_and_kind(seeded):
    for model in (Question, Quiz, ParsonsProblem):
        assert not model.objects.filter(uid__isnull=True).exists()
        assert not model.objects.filter(kind="").exists()
    assert all(
        u.startswith("mcq:") for u in Question.objects.values_list("uid", flat=True)
    )


def test_question_missing_from_seed_is_retired_not_deleted(seeded):
    quiz = Quiz.objects.filter(drill_topic__isnull=False).first()
    extra = Question.objects.create(
        quiz=quiz,
        text="Stale seeded question?",
        correct_bool=True,
        question_type="true_false",
        sort_order=99,
        source="repo",
    )
    pk = extra.pk
    call_command("seed_drills", verbosity=0)
    extra.refresh_from_db()
    assert extra.pk == pk
    assert extra.status == "retired"


def test_admin_question_survives_a_reseed(seeded):
    """Phase 7: only repo-owned rows are retired; admin-created ones are left alone."""
    quiz = Quiz.objects.filter(drill_topic__isnull=False).first()
    mine = Question.objects.create(
        quiz=quiz,
        text="Admin-only extra?",
        correct_bool=True,
        question_type="true_false",
        sort_order=99,
    )
    assert mine.source == "admin"
    call_command("seed_drills", verbosity=0)
    mine.refresh_from_db()
    assert mine.status == "published"


def test_uid_is_not_recomputed_when_text_changes(seeded):
    q = Question.objects.first()
    uid = q.uid
    q.text = "Completely different text?"
    q.save()
    q.refresh_from_db()
    assert q.uid == uid


@pytest.mark.run_last
@pytest.mark.django_db(transaction=True)
def test_backfill_migration_assigns_uids_and_reverses():
    executor = MigrationExecutor(connection)
    executor.migrate([("quiz", "0006_quiz_drill_topic")])
    apps = executor.loader.project_state([("quiz", "0006_quiz_drill_topic")]).apps
    quiz = apps.get_model("quiz", "Quiz").objects.create(title="T", slug="t")
    question_model = apps.get_model("quiz", "Question")
    question_model.objects.create(quiz=quiz, text="One?", sort_order=0)
    question_model.objects.create(
        quiz=quiz,
        text="one?",
        sort_order=1,
    )  # duplicate text

    executor = MigrationExecutor(connection)
    executor.migrate([("quiz", "0009_uid_required")])
    apps = executor.loader.project_state([("quiz", "0009_uid_required")]).apps
    uids = list(
        apps.get_model("quiz", "Question")
        .objects.order_by("sort_order")
        .values_list("uid", flat=True),
    )
    assert uids[0].startswith("mcq:t-")
    assert uids[1] == f"{uids[0]}-2"
    assert apps.get_model("quiz", "Quiz").objects.get().uid == "quiz:t"

    executor = MigrationExecutor(connection)
    executor.migrate([("quiz", "0006_quiz_drill_topic")])  # reversible
    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())
    # Flushing this transactional test empties django_content_type; re-warm the
    # per-process cache so later DB-less tests that build Wagtail pages keep working.
    from django.apps import apps as live_apps  # noqa: PLC0415
    from django.contrib.contenttypes.models import ContentType  # noqa: PLC0415

    ContentType.objects.clear_cache()
    for model in live_apps.get_models():
        ContentType.objects.get_for_model(model)


def test_progress_shim_translates_legacy_keys():
    script = str(ROOT / "pyverse/catalog/tests/shim.test.js")
    result = subprocess.run(  # noqa: S603
        ["node", script],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout
