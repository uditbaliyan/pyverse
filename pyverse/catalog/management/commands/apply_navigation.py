"""Set the primary navigation from ``docs/restructure/navigation.toml``.

    manage.py apply_navigation [--dry-run] [--file other.toml]

Idempotent: when the nav already matches, nothing is written. Replaces only the
nav rows of the default site's settings; footer links and every other setting
stay as they are. Run it after `load_content` (which restores the CMS nav).
"""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.db import transaction
from wagtail.models import Site

from pyverse.catalog import navigation as nav
from pyverse.home.models import NavItem
from pyverse.home.models import SiteSettings

DEFAULT_FILE = Path(settings.BASE_DIR) / "docs" / "restructure" / "navigation.toml"


class Command(BaseCommand):
    help = "Apply the new primary navigation (Courses, Question Bank, ...)."

    def add_arguments(self, parser):
        parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **opts):
        site = Site.objects.filter(is_default_site=True).first()
        if site is None:
            msg = "no default site"
            raise CommandError(msg)
        site_settings = SiteSettings.for_site(site)
        rows = list(site_settings.nav_items.all())
        try:
            target = nav.plan(nav.load(opts["file"]), {r.label: r.url for r in rows})
        except nav.NavigationError as exc:
            raise CommandError("\n  ".join(["navigation:", *exc.errors])) from exc

        if [(r.label, r.url) for r in rows] == target:
            self.stdout.write("navigation already up to date")
            return
        for label, url in target:
            self.stdout.write(f"  {label} -> {url}")
        if opts["dry_run"]:
            self.stdout.write("dry run: nothing written")
            return
        with transaction.atomic():
            NavItem.objects.filter(settings=site_settings).delete()
            for order, (label, url) in enumerate(target):
                NavItem.objects.create(
                    settings=site_settings,
                    label=label,
                    link_external=url,
                    sort_order=order,
                )
        self.stdout.write(f"navigation set ({len(target)} items)")
