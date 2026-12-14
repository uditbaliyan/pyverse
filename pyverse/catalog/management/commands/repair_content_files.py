from pathlib import Path

from django.core.management.base import BaseCommand

from pyverse.catalog.contentfiles import files
from pyverse.catalog.contentfiles import repair


class Command(BaseCommand):
    help = (
        "Normalise content/items/quizzes: subject -> <area>/<sub-topic>, unique "
        "question uids, and register the subjects in subject-mapping.toml. "
        "Idempotent. Then run check_content_files."
    )

    def add_arguments(self, parser):
        parser.add_argument("--content-root", default=str(files.CONTENT_ROOT))
        parser.add_argument("--mapping-file", default=str(files.MAPPING_FILE))
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        report = repair.repair(
            Path(options["content_root"]),
            Path(options["mapping_file"]),
            dry_run=options["dry_run"],
        )
        for line in report.skipped:
            self.stdout.write(self.style.WARNING(f"skipped: {line}"))
        verb = "would fix" if options["dry_run"] else "fixed"
        self.stdout.write(
            f"{report.files} quiz file(s); {verb} {report.subjects_fixed} "
            f"subject(s), {report.uids_fixed} duplicate uid(s)",
        )
