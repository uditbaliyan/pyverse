from pathlib import Path

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from pyverse.catalog.contentfiles import export
from pyverse.catalog.contentfiles import vocab_report


class Command(BaseCommand):
    help = "Write the vocabulary review report. Merges nothing."

    def add_arguments(self, parser):
        parser.add_argument("--out", default="docs/restructure/vocab-report.md")

    def handle(self, *args, **options):
        objects, errors = export.collect(include_admin=True)
        if errors:
            raise CommandError("\n".join(errors))
        Path(options["out"]).write_text(vocab_report.render(objects), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"wrote {options['out']}"))
