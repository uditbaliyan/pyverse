from pathlib import Path

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from pyverse.catalog import indiabix
from pyverse.catalog.contentfiles import files


class Command(BaseCommand):
    help = (
        "Convert IndiaBIX-style JSONL question files (a file, or a directory "
        "laid out <main_category>/<sub_topic>.jsonl) into "
        "content/items/quizzes/*.toml and register their subjects in "
        "docs/restructure/subject-mapping.toml. Records are never edited; "
        "unusable ones are skipped and listed. Then run: apply_subject_mapping, "
        "load_content_files, rebuild_content_index."
    )

    def add_arguments(self, parser):
        parser.add_argument("source", help="a .jsonl file or a directory of them")
        parser.add_argument("--content-root", default=str(files.CONTENT_ROOT))
        parser.add_argument("--mapping-file", default=str(files.MAPPING_FILE))
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="report only; write nothing",
        )

    def handle(self, *args, **options):
        source = Path(options["source"])
        if not source.exists():
            msg = f"{source} does not exist"
            raise CommandError(msg)
        report = indiabix.run(
            source,
            Path(options["content_root"]),
            Path(options["mapping_file"]),
            dry_run=options["dry_run"],
        )
        out = self.stdout.write
        out(f"read {report.files} file(s), {report.records} record(s)")
        out(
            f"{'would import' if options['dry_run'] else 'imported'} "
            f"{report.imported} question(s) into {len(report.quizzes)} quiz(zes)",
        )
        for label, items in (
            ("invalid", report.invalid),
            ("duplicate", report.duplicates),
            ("warning", report.warnings),
        ):
            for item in items:
                out(self.style.WARNING(f"{label}: {item}"))
        if report.flattened_fractions:
            out(
                self.style.WARNING(
                    f"warning: {report.flattened_fractions} question(s) have "
                    "options like "
                    "'1 3' that look like fractions flattened by the scraper "
                    "(kept as is)",
                ),
            )
        if report.errors:
            raise CommandError("\n".join(report.errors))
        if not options["dry_run"]:
            tree = files.load_tree(Path(options["content_root"]))
            if tree.errors:
                raise CommandError(
                    "written files do not validate:\n" + "\n".join(tree.errors),
                )
            out(self.style.SUCCESS("content files valid"))
