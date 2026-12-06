from pathlib import Path

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from pyverse.catalog.contentfiles import export
from pyverse.catalog.contentfiles import files


class Command(BaseCommand):
    help = (
        "Write one TOML file per published item under <dest>/items/. "
        "Mechanical: no text is edited. Re-running leaves identical files alone."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dest", default=str(files.CONTENT_ROOT))
        parser.add_argument(
            "--all",
            action="store_true",
            help="Include items created in the admin (the one-off bootstrap export).",
        )
        parser.add_argument(
            "--vocab",
            action="store_true",
            help="Also (re)write <dest>/vocab/*.toml from the tags in use.",
        )

    def handle(self, *args, **options):
        dest = Path(options["dest"])
        try:
            result = export.export_items(dest, include_admin=options["all"])
        except export.ExportError as exc:
            raise CommandError("nothing written:\n" + "\n".join(exc.errors)) from exc
        if options["vocab"]:
            export.export_vocab(dest, result.objects)
        counts = (
            ", ".join(f"{n} {k}" for k, n in sorted(result.written.items()))
            or "nothing"
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"exported {counts} to {dest} ({result.unchanged} files unchanged)",
            ),
        )
