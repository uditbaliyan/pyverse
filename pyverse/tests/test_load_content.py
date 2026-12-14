"""`load_content` must be safe to run again on the same database.

`make build-site` reuses a scratch database between builds. Raw-deleting pages
left their child-table rows behind, so the second run died in loaddata's
foreign-key check (`labs_labpage.page_ptr_id ... has an invalid foreign key`)
while CI, which always starts from an empty database, never noticed.
"""

from __future__ import annotations

import pytest
from django.core.management import call_command
from django.db import connection
from wagtail.models import Page

from pyverse.home.management.commands.load_content import (
    detach_rows_pointing_at_missing_pages,
)
from pyverse.home.management.commands.load_content import delete_orphaned_page_rows
from pyverse.home.models import NavItem
from pyverse.lms.models import LessonPage
from pyverse.quiz.models import Quiz

pytestmark = pytest.mark.django_db


def foreign_key_violations() -> list:
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA foreign_key_check")
        return cursor.fetchall()


def orphans(table: str) -> int:
    with connection.cursor() as cursor:
        cursor.execute(
            f"SELECT COUNT(*) FROM {table} "  # noqa: S608
            "WHERE page_ptr_id NOT IN (SELECT id FROM wagtailcore_page)",
        )
        return cursor.fetchone()[0]


def test_loading_the_same_content_repeatedly_succeeds_and_stays_consistent():
    call_command("load_content", verbosity=0)
    first = Page.objects.count()

    for _ in range(3):  # the second run is the one that used to fail
        call_command("load_content", verbosity=0)

    assert Page.objects.count() == first
    assert foreign_key_violations() == []


def test_orphaned_child_rows_are_removed_without_touching_live_pages():
    call_command("load_content", verbosity=0)
    live = Page.objects.count()
    # A lesson page nothing links to, so deleting just its parent row is a
    # faithful copy of what the raw delete in load_content leaves behind.
    victim = LessonPage.objects.exclude(
        # isnull=False: NOT IN (..., NULL) matches nothing, and external nav
        # items (Playground) have no link_page.
        pk__in=NavItem.objects.filter(link_page__isnull=False).values("link_page_id"),
    ).first()
    with connection.cursor() as cursor:  # FKs are deferred inside the test transaction
        cursor.execute("DELETE FROM wagtailcore_page WHERE id = %s", [victim.pk])
    assert orphans("lms_lessonpage") == 1

    removed = delete_orphaned_page_rows("default")

    assert removed == 1
    assert orphans("lms_lessonpage") == 0
    assert Page.objects.count() == live - 1


def test_reload_after_seed_drills_does_not_trip_on_quizzes_pointing_at_drill_pages():
    """`quiz_quiz.drill_topic_id contains a value '127' ...` on the second run.

    `seed_drills` (and `load_content_files`) create quizzes that are NOT in
    site.json and point at Drills pages. `load_content` clears the page tree, so
    those rows kept a dead page id and loaddata's foreign-key check rejected them.
    """
    call_command("load_content", verbosity=0)
    call_command("seed_drills", verbosity=0)
    quiz = Quiz.objects.filter(drill_topic__isnull=False).first()
    assert quiz is not None, "seed_drills should attach at least one quiz"

    call_command("load_content", verbosity=0)  # used to raise IntegrityError

    quiz.refresh_from_db()
    assert quiz.drill_topic_id is None  # detached, not left dangling
    assert foreign_key_violations() == []
    call_command("seed_drills", verbosity=0)  # the next build step re-attaches it
    quiz.refresh_from_db()
    assert quiz.drill_topic_id is not None


def test_links_to_pages_that_come_back_are_reattached_by_url_path():
    """Page ids change on every reload; the page a row belonged to must not."""
    from pyverse.topics.models import PracticeTopicPage  # noqa: PLC0415

    call_command("load_content", verbosity=0)
    topic = PracticeTopicPage.objects.first()
    quiz = Quiz.objects.create(title="Mine", slug="mine-not-in-the-fixture", topic=topic)
    url_path = topic.url_path

    call_command("load_content", verbosity=0)

    quiz.refresh_from_db()
    assert quiz.topic is not None
    assert quiz.topic.url_path == url_path
    assert foreign_key_violations() == []


def test_detach_is_a_no_op_on_a_consistent_database():
    call_command("load_content", verbosity=0)
    assert detach_rows_pointing_at_missing_pages("default") == (0, 0)
