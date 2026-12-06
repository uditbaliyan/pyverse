from pathlib import Path

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from pyverse.catalog.contentfiles import files


class Command(BaseCommand):
    help = (
        "Validate content/items and content/vocab: unknown fields, missing or "
        "duplicate uids, unknown subjects and vocabulary terms. No database."
    )

    def add_arguments(self, parser):
        parser.add_argument("--root", default=str(files.CONTENT_ROOT))

    def handle(self, *args, **options):
        tree = files.load_tree(Path(options["root"]))
        if tree.errors:
            raise CommandError(
                f"{len(tree.errors)} problem(s):\n" + "\n".join(tree.errors),
            )
        kinds = ", ".join(
            f"{len(tree.of_kind(k))} {k}" for k in ("problem", "puzzle", "quiz")
        )
        self.stdout.write(self.style.SUCCESS(f"content files valid: {kinds}"))
