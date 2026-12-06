from pathlib import Path

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from pyverse.catalog.contentfiles import files
from pyverse.catalog.contentfiles import loader


class Command(BaseCommand):
    help = (
        "Upsert content/items/** into the database by uid. Never deletes; "
        "never overwrites items created in the admin (source=admin)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--root", default=str(files.CONTENT_ROOT))
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument(
            "--adopt",
            action="store_true",
            help="One-off: take over admin-source rows whose uid has a file.",
        )

    def handle(self, *args, **options):
        tree = files.load_tree(Path(options["root"]))
        try:
            report = loader.load_tree(
                tree,
                adopt=options["adopt"],
                dry_run=options["dry_run"],
            )
        except loader.LoadError as exc:
            raise CommandError("nothing written:\n" + "\n".join(exc.errors)) from exc
        out = self.stdout.write
        for label in ("created", "updated", "unchanged", "retired"):
            counts = getattr(report, label)
            out(
                f"{label}: "
                + (", ".join(f"{n} {k}" for k, n in sorted(counts.items())) or "0"),
            )
        if report.skipped_admin:
            out(
                self.style.WARNING(
                    f"{len(report.skipped_admin)} admin item(s) left alone "
                    "(use --adopt once to hand them to the files): "
                    + ", ".join(sorted(report.skipped_admin)[:10])
                    + (" ..." if len(report.skipped_admin) > 10 else ""),  # noqa: PLR2004
                ),
            )
        if options["dry_run"]:
            out(self.style.WARNING("dry run: nothing written"))
