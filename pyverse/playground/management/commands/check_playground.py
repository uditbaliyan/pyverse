from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from pyverse.playground.libraries import LibraryError
from pyverse.playground.libraries import load_libraries


class Command(BaseCommand):
    help = "Validate playground/library_configs/*.toml."

    def handle(self, *args, **options):
        try:
            libraries = load_libraries()
        except LibraryError as exc:
            raise CommandError("\n".join(exc.errors)) from exc
        self.stdout.write(f"{len(libraries)} playground librar(ies) valid")
