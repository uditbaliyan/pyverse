"""Build the subject tree and point every topic and item at its subject.

    manage.py apply_subject_mapping            # docs/restructure/subject-mapping.toml
    manage.py apply_subject_mapping --dry-run  # report, write nothing
    manage.py apply_subject_mapping --file other.toml

Idempotent: a second run changes nothing. Never deletes. Fails loudly, with every
problem listed and nothing written, if any topic or published item has no subject.
Touches only the ``subject`` column: ``updated_at`` and revisions stay as they are.
"""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from pyverse.catalog.subject_mapping import MappingError
from pyverse.catalog.subject_mapping import apply_mapping
from pyverse.catalog.subject_mapping import load_mapping

DEFAULT_FILE = Path(settings.BASE_DIR) / "docs" / "restructure" / "subject-mapping.toml"


class Command(BaseCommand):
    help = "Create the subject tree and assign every topic and item to a subject."

    def add_arguments(self, parser):
        parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, file, dry_run, **options):
        try:
            result = apply_mapping(load_mapping(file), dry_run=dry_run)
        except MappingError as exc:
            lines = "\n  ".join(exc.problems)
            message = f"{len(exc.problems)} problem(s), nothing written:\n  {lines}"
            raise CommandError(message) from exc
        except FileNotFoundError as exc:
            message = f"mapping file not found: {file}"
            raise CommandError(message) from exc
        for line in result["stale"]:
            self.stderr.write(self.style.WARNING(f"warning: {line}"))
        rows = (
            ", ".join(f"{k}={v}" for k, v in sorted(result["changed"].items()))
            or "no rows changed"
        )
        verb = "would change" if dry_run else "changed"
        self.stdout.write(f"{result['subjects']} subjects; {verb}: {rows}")
