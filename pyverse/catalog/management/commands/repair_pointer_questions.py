from pathlib import Path

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from pyverse.catalog.contentfiles import files
from pyverse.catalog.contentfiles import pointer_repair as repair

DEFAULT_WORDLISTS = (
    "/usr/share/dict/american-english",
    "/usr/share/dict/british-english",
)
DEFAULT_REPORT = files.MAPPING_FILE.parent / "dropped-questions.md"


class Command(BaseCommand):
    help = (
        "Repair or remove quiz questions whose text only points at missing context "
        "(see catalog/contentfiles/pointers.py). Rewrites recoverable ones (text "
        "only; uids, choices and explanations untouched), removes the rest, deletes "
        "quizzes left empty with their generated mapping rows, and writes "
        "docs/restructure/dropped-questions.md. Idempotent: a second run changes "
        "nothing. Run check_content_files afterwards."
    )

    def add_arguments(self, parser):
        parser.add_argument("--content-root", default=str(files.CONTENT_ROOT))
        parser.add_argument("--mapping-file", default=str(files.MAPPING_FILE))
        parser.add_argument("--report", default=str(DEFAULT_REPORT))
        parser.add_argument(
            "--wordlist",
            action="append",
            help="dictionary for the spelling questions (repeatable; default: "
            "the system american and british word lists)",
        )
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        paths = [Path(p) for p in options["wordlist"] or DEFAULT_WORDLISTS]
        words = None
        if all(p.is_file() for p in paths):
            words = repair.load_wordlists(paths)
        elif options["wordlist"]:
            missing = ", ".join(str(p) for p in paths if not p.is_file())
            msg = f"word list not found: {missing}"
            raise CommandError(msg)
        try:
            report = repair.repair(
                Path(options["content_root"]),
                Path(options["mapping_file"]),
                words=words,
                dry_run=options["dry_run"],
            )
        except repair.MissingWordlistError as exc:
            msg = (
                "spelling questions need a dictionary to tell 'correctly spelt' from "
                "'wrongly spelt'; pass --wordlist PATH (one word per line)"
            )
            raise CommandError(msg) from exc
        if not report.actions:
            self.stdout.write("no pointer-only questions; nothing to do")
            return
        verb = "would change" if options["dry_run"] else "changed"
        for slug, (before, after) in sorted(report.counts.items()):
            self.stdout.write(f"{slug}: {before} -> {after}")
        for action in report.of_bucket(repair.UNCERTAIN):
            self.stdout.write(
                self.style.WARNING(f"C {action.slug} {action.uid}: {action.reason}"),
            )
        self.stdout.write(
            f"{verb}: A={len(report.of_bucket(repair.RECOVERED))} "
            f"B={len(report.of_bucket(repair.DROPPED))} "
            f"C={len(report.of_bucket(repair.UNCERTAIN))}; "
            f"{len(report.deleted)} quiz file(s) deleted; "
            f"{report.mapping_rows_removed} mapping line(s) removed",
        )
        if not options["dry_run"]:
            report_path = Path(options["report"])
            if report_path.exists():
                report = repair.merge_report(
                    report_path.read_text(encoding="utf-8"),
                    report,
                )
            report_path.write_text(repair.render_report(report), encoding="utf-8")
            self.stdout.write(f"report: {report_path}")
