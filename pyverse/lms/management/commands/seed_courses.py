"""Create Learn courses from the Markdown packs in ``pyverse/lms/courses/``.

    python manage.py seed_courses --list
    python manage.py seed_courses                      # every pack, skip what exists
    python manage.py seed_courses --course dsa-python  # one pack (repeatable)
    python manage.py seed_courses --update             # overwrite existing content
    python manage.py seed_courses --dry-run            # do it all, then roll back
    python manage.py seed_courses --draft              # create unpublished

Builds ``LMSIndexPage > TopicPage > CoursePage > LessonPage``, reusing the
Learn index and the topic (matched by slug) when they already exist. It is
idempotent: without ``--update`` an existing course or lesson is left alone, so
your hand edits in the CMS are never overwritten by accident.
"""

from __future__ import annotations

import json

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.db import transaction
from wagtail.models import Page
from wagtail.models import Site

from pyverse.lms.coursepacks import CoursePack
from pyverse.lms.coursepacks import PackError
from pyverse.lms.coursepacks import load_packs
from pyverse.lms.models import CoursePage
from pyverse.lms.models import LessonPage
from pyverse.lms.models import LMSIndexPage
from pyverse.lms.models import TopicPage

DEFAULT_TOPIC_ICON = "code"
DEFAULT_TOPIC_COLOR = "#3776AB"


def _items(values: list[str]) -> str:
    """Values for a ``StreamField`` of ``item`` CharBlocks, as raw JSON."""
    return json.dumps([{"type": "item", "value": value} for value in values])


class Command(BaseCommand):
    help = "Create Learn courses and lessons from Markdown course packs."

    def add_arguments(self, parser):
        parser.add_argument(
            "--list",
            action="store_true",
            help="list the available packs and exit",
        )
        parser.add_argument(
            "--course",
            action="append",
            metavar="SLUG",
            help="only this pack (repeat for several)",
        )
        parser.add_argument(
            "--update",
            action="store_true",
            help="overwrite courses and lessons that already exist",
        )
        parser.add_argument(
            "--draft",
            action="store_true",
            help="create new pages unpublished",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="run everything, then roll the database back",
        )

    def handle(self, *args, **options):
        try:
            packs = load_packs()
        except PackError as error:
            raise CommandError(str(error)) from error
        if options["list"]:
            self._list(packs)
            return
        packs = self._select(packs, options["course"])
        self.update = options["update"]
        self.publish = not options["draft"]
        self.counts = {"created": 0, "updated": 0, "skipped": 0}
        with transaction.atomic():
            index = self._index()
            for pack in packs:
                self._seed(index, pack)
            if options["dry_run"]:
                transaction.set_rollback(True)
        suffix = " (dry run, rolled back)" if options["dry_run"] else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{len(packs)} course(s), pages: {self.counts['created']} created, "
                f"{self.counts['updated']} updated, "
                f"{self.counts['skipped']} skipped{suffix}",
            ),
        )

    # ── selection ───────────────────────────────────────────────────────
    def _list(self, packs: list[CoursePack]) -> None:
        for pack in packs:
            self.stdout.write(
                f"{pack.slug:24} {pack.difficulty:13} {len(pack.lessons):2} lessons "
                f"{pack.minutes:4} min  {pack.title}",
            )

    @staticmethod
    def _select(packs: list[CoursePack], wanted: list[str] | None) -> list[CoursePack]:
        if not wanted:
            return packs
        known = {pack.slug for pack in packs}
        unknown = sorted(set(wanted) - known)
        if unknown:
            message = (
                f"unknown course(s): {', '.join(unknown)}. "
                f"Available: {', '.join(sorted(known))}"
            )
            raise CommandError(message)
        return [pack for pack in packs if pack.slug in wanted]

    # ── tree ────────────────────────────────────────────────────────────
    def _index(self) -> LMSIndexPage:
        index = LMSIndexPage.objects.first()
        if index is not None:
            return index
        site = Site.objects.filter(is_default_site=True).first()
        root = site.root_page if site else Page.get_first_root_node()
        index = LMSIndexPage(title="Learn", slug="learn", live=self.publish)
        root.add_child(instance=index)
        self.stdout.write("  create  index  learn")
        return index

    def _topic(self, index: LMSIndexPage, pack: CoursePack) -> TopicPage:
        topic = TopicPage.objects.child_of(index).filter(slug=pack.topic).first()
        if topic is not None:
            return topic
        topic = TopicPage(
            title=pack.topic_title or pack.topic.replace("-", " ").title(),
            slug=pack.topic,
            description=pack.topic_description,
            icon=pack.topic_icon or DEFAULT_TOPIC_ICON,
            color=pack.topic_color or DEFAULT_TOPIC_COLOR,
            live=self.publish,
        )
        index.add_child(instance=topic)
        self.stdout.write(f"  create  topic  {topic.slug}")
        return topic

    def _seed(self, index: LMSIndexPage, pack: CoursePack) -> None:
        topic = self._topic(index, pack)
        course = self._course(topic, pack)
        if course is None:
            self.counts["skipped"] += 1
            self.stdout.write(f"  skip    course {pack.slug} (exists; use --update)")
            return
        for lesson in pack.lessons:
            self._lesson(course, lesson)
        self._ensure_order(course, [lesson.slug for lesson in pack.lessons])

    def _course(self, topic: TopicPage, pack: CoursePack) -> CoursePage | None:
        existing = CoursePage.objects.child_of(topic).filter(slug=pack.slug).first()
        if existing is not None and not self.update:
            return None
        course = existing or CoursePage(slug=pack.slug, live=self.publish)
        course.title = pack.title
        course.search_description = pack.summary[:255]
        course.summary = pack.summary
        course.course_type = pack.course_type
        course.difficulty = pack.difficulty
        course.language = pack.language
        course.estimated_hours = pack.hours
        course.display_order = pack.order
        course.is_featured = pack.featured
        course.what_you_learn = _items(pack.learn)
        course.prerequisites = _items(pack.prerequisites)
        if existing is None:
            topic.add_child(instance=course)
            self.counts["created"] += 1
        else:
            course.save()
            self.counts["updated"] += 1
        self._publish_revision(course)
        self.stdout.write(
            f"  {'update' if existing else 'create'}  course  {pack.slug}",
        )
        return course

    def _lesson(self, course: CoursePage, lesson) -> None:
        existing = LessonPage.objects.child_of(course).filter(slug=lesson.slug).first()
        if existing is not None and not self.update:
            self.counts["skipped"] += 1
            self.stdout.write(f"  skip    lesson {lesson.slug}")
            return
        page = existing or LessonPage(slug=lesson.slug, live=self.publish)
        page.title = lesson.title
        page.estimated_minutes = lesson.minutes
        page.body = json.dumps(lesson.stream())
        page.search_description = lesson.title
        if existing is None:
            course.add_child(instance=page)
            self.counts["created"] += 1
        else:
            page.save()
            self.counts["updated"] += 1
        self._publish_revision(page)
        self.stdout.write(
            f"  {'update' if existing else 'create'}  lesson  {lesson.slug}",
        )

    def _publish_revision(self, page: Page) -> None:
        revision = page.save_revision()
        if self.publish:
            revision.publish()

    @staticmethod
    def _ensure_order(course: CoursePage, slugs: list[str]) -> None:
        """Lessons read in tree order; keep it equal to the pack's file order.

        New lessons are appended, so a lesson added mid-course (or a pack that
        was reordered) needs the siblings moved. Pages not in the pack stay
        after the pack's own lessons, in their existing order.
        """
        course = CoursePage.objects.get(pk=course.pk)  # fresh tree numbers
        children = {child.slug: child for child in course.get_children()}
        wanted = [children[slug] for slug in slugs if slug in children]
        current = [child.slug for child in course.get_children()][: len(wanted)]
        if current == [page.slug for page in wanted]:
            return
        for page in wanted:
            page.specific.move(course, pos="last-child")
        for page in course.get_children():
            if page.slug not in slugs:
                page.specific.move(course, pos="last-child")
