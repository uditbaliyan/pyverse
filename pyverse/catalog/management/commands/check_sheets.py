from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from pyverse.catalog import problems
from pyverse.catalog.sheets import SheetError


class Command(BaseCommand):
    help = "Validate catalog/sheets/*.toml against the content index."

    def handle(self, *args, **options):
        try:
            directory = problems.load()
        except SheetError as exc:
            raise CommandError("\n".join(exc.errors)) from exc
        self.stdout.write(f"{len(directory.sheets)} sheet(s) valid")
