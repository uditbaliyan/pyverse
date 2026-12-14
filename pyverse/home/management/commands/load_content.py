"""Replace the default Wagtail scaffold with the committed content fixture.

    uv run python manage.py migrate
    uv run python manage.py load_content            # content/site.json

Safe to re-run (a test loads it repeatedly): it clears the page tree below the
root, and the child-table rows under it, first. Rows of other tables that point
at a cleared page (a quiz's practice / drill topic, a puzzle's topic, nav links)
are remembered by the page's ``url_path``, cleared for the load, and pointed at
the page that now lives there afterwards. Links to pages that only a later build
step creates (the Drills pages) stay empty until that step re-attaches them.
Never run it against a database holding content you have not dumped
(``dump_content``).
"""

from __future__ import annotations

from pathlib import Path

from django.apps import apps
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.db import connections
from django.db import models
from django.db import transaction
from wagtail.models import Page
from wagtail.models import Site
from wagtail.models import get_page_models

from pyverse.catalog.backfill import resolve_pending_uids

DEFAULT_PATH = Path("content/site.json")


def delete_orphaned_page_rows(db: str) -> int:
    """Remove child-table rows whose `page_ptr` no longer has a page.

    Raw-deleting `wagtailcore_page` rows skips Django's cascade, so the
    multi-table-inheritance rows below them (`lms_lessonpage`, `labs_labpage`,
    `topics_sheetsindexpage`, ...) are left behind pointing at pages that no
    longer exist. The next `loaddata` then fails its foreign-key check, so the
    command was only ever safe on its *first* run against a database.

    The ORM cannot select these rows (it INNER JOINs the missing parent), hence
    SQL. Models are processed shallowest-first so a grandchild table is judged
    against an already-cleaned parent table.
    """
    connection = connections[db]
    quote = connection.ops.quote_name
    removed = 0
    with connection.cursor() as cursor:
        for model in sorted(get_page_models(), key=lambda m: len(m.__mro__)):
            for parent, link in model._meta.parents.items():  # noqa: SLF001
                if link is None:
                    continue
                cursor.execute(
                    f"DELETE FROM {quote(model._meta.db_table)} "  # noqa: S608, SLF001
                    f"WHERE {quote(link.column)} NOT IN "
                    f"(SELECT {quote(parent._meta.pk.column)} "  # noqa: SLF001
                    f"FROM {quote(parent._meta.db_table)})",  # noqa: SLF001
                )
                removed += max(cursor.rowcount, 0)
    return removed


def _page_links(db: str):
    """Yield ``(model, field)`` for every real FK from a non-page table to a page.

    Page child tables are excluded (their rows are deleted with the page and the
    fixture recreates them). Tables a migrated database lacks are skipped.
    """
    existing = set(connections[db].introspection.table_names())
    for model in apps.get_models():
        if issubclass(model, Page) or model._meta.db_table not in existing:  # noqa: SLF001
            continue
        for field in model._meta.local_concrete_fields:  # noqa: SLF001
            remote = field.remote_field
            if not isinstance(field, models.ForeignKey) or remote is None:
                continue
            if not issubclass(remote.model, Page):
                continue
            if remote.model._meta.db_table not in existing:  # noqa: SLF001
                continue
            yield model, field


def snapshot_page_links(db: str) -> list[tuple[str, str, str, object, str]]:
    """Remember, for every nullable link to a page, *which page* it pointed at.

    Page ids are not stable across a reload (a fresh `loaddata` hands out new
    ones), but a page's ``url_path`` is. Rows: ``(table, pk_column, link_column,
    pk, url_path)``. Taken before the page tree is cleared.
    """
    connection = connections[db]
    quote = connection.ops.quote_name
    rows = []
    with connection.cursor() as cursor:
        for model, field in _page_links(db):
            if not field.null:
                continue
            pk_col = model._meta.pk.column  # noqa: SLF001
            table = quote(model._meta.db_table)  # noqa: SLF001
            cursor.execute(
                f"SELECT t.{quote(pk_col)}, p.url_path FROM {table} t "  # noqa: S608
                f"JOIN wagtailcore_page p ON p.id = t.{quote(field.column)}",
            )
            rows.extend(
                (model._meta.db_table, pk_col, field.column, pk, url_path)  # noqa: SLF001
                for pk, url_path in cursor.fetchall()
            )
    return rows


def restore_page_links(db: str, snapshot) -> int:
    """Point links that `detach_rows_pointing_at_missing_pages` cleared back at the
    page now living at the same ``url_path``. Only fills links that are still NULL,
    so anything the fixture set itself is never overwritten. A page that does not
    exist yet (the Drills pages `seed_drills` creates later) is left NULL."""
    connection = connections[db]
    quote = connection.ops.quote_name
    targets = {
        (m._meta.db_table, f.column): (  # noqa: SLF001
            f.target_field.model._meta.db_table,  # noqa: SLF001
            f.target_field.column,
        )
        for m, f in _page_links(db)
    }
    restored = 0
    with connection.cursor() as cursor:
        for table, pk_col, column, pk, url_path in snapshot:
            cursor.execute(
                "SELECT id FROM wagtailcore_page WHERE url_path = %s ORDER BY path",
                [url_path],
            )
            found = cursor.fetchone()
            if not found:
                continue
            target_table, target_col = targets[(table, column)]
            cursor.execute(
                f"UPDATE {quote(table)} SET {quote(column)} = %s "  # noqa: S608
                f"WHERE {quote(pk_col)} = %s AND {quote(column)} IS NULL "
                f"AND EXISTS (SELECT 1 FROM {quote(target_table)} "
                f"WHERE {quote(target_col)} = %s)",
                [found[0], pk, found[0]],
            )
            restored += max(cursor.rowcount, 0)
    return restored


def detach_rows_pointing_at_missing_pages(db: str) -> tuple[int, int]:
    """Clear plain-model rows whose foreign key points at a page that is gone.

    `delete_orphaned_page_rows` only tidies *page* child tables. Models that are
    not pages but reference one (`quiz_quiz.drill_topic_id`, `quiz_quiz.topic_id`,
    `drills_parsonsproblem.topic_id`, ...) keep their old page id after the raw
    delete in `handle`. Rows the fixture does not contain (quizzes added by
    `load_content_files`, puzzles by `seed_drills`) are never rewritten by
    `loaddata`, so they kept the dead id and its foreign-key check died with
    ``quiz_quiz.drill_topic_id contains a value '127' ...``.

    A nullable link is set to NULL (`restore_page_links` re-attaches it when the
    page comes back); a required link has no valid value left, so the row is
    deleted. Returns ``(nulled, deleted)``.
    """
    connection = connections[db]
    quote = connection.ops.quote_name
    nulled = deleted = 0
    with connection.cursor() as cursor:
        for model, field in _page_links(db):
            table, column = quote(model._meta.db_table), quote(field.column)  # noqa: SLF001
            target = field.target_field
            dangling = (
                f"{column} IS NOT NULL AND {column} NOT IN "  # noqa: S608
                f"(SELECT {quote(target.column)} "
                f"FROM {quote(target.model._meta.db_table)})"  # noqa: SLF001
            )
            if field.null:
                cursor.execute(f"UPDATE {table} SET {column} = NULL WHERE {dangling}")  # noqa: S608
                nulled += max(cursor.rowcount, 0)
            else:
                cursor.execute(f"DELETE FROM {table} WHERE {dangling}")  # noqa: S608
                deleted += max(cursor.rowcount, 0)
    return nulled, deleted

class Command(BaseCommand):
    help = "Load content/site.json into an otherwise empty, migrated database."

    def add_arguments(self, parser):
        parser.add_argument("--input", default=str(DEFAULT_PATH))
        parser.add_argument(
            "--hostname",
            default="localhost",
            help="hostname for the default Site (default: localhost)",
        )
        parser.add_argument("--port", type=int, default=80)

    @transaction.atomic
    def handle(self, *args, **options):
        src = Path(options["input"])
        if not src.is_file():
            msg = f"{src} not found; run `manage.py dump_content` first"
            raise CommandError(msg)

        # Raw deletes: Wagtail 7.4.x models reference tables (search promotions)
        # that no released migration creates, so the collector-based
        # ``Page.delete()`` fails on a clean database. The scaffold being
        # cleared is only the welcome page, which has no dependants.
        db = Page.objects.db
        links = snapshot_page_links(db)
        Site.objects.all()._raw_delete(db)  # noqa: SLF001
        Page.objects.filter(depth__gt=1)._raw_delete(db)  # noqa: SLF001
        delete_orphaned_page_rows(db)
        nulled, deleted = detach_rows_pointing_at_missing_pages(db)
        if nulled or deleted:
            self.stdout.write(
                f"cleared {nulled} link(s) and removed {deleted} row(s) that "
                "pointed at cleared pages",
            )
        call_command("loaddata", str(src), verbosity=0)
        resolve_pending_uids()

        Page.fix_tree()
        restored = restore_page_links(db, links)
        if restored:
            self.stdout.write(f"re-attached {restored} link(s) to their pages")
        if not Site.objects.exists():
            root = Page.objects.filter(slug="ghar").first() or Page.objects.get(depth=2)
            Site.objects.create(
                hostname=options["hostname"],
                port=options["port"],
                root_page=root,
                is_default_site=True,
                site_name="PyVerse",
            )
        self.stdout.write(
            self.style.SUCCESS(f"loaded {src}: {Page.objects.count()} pages"),
        )
