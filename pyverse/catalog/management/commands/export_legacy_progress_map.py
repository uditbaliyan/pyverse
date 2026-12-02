"""Write the legacy-key -> uid map the browser shim uses.

    manage.py export_legacy_progress_map [--output PATH]

Run it ONLY against a database equal to the one the live site was built from,
and BEFORE the first reseed with the uid-based loader: learners' saved progress
is keyed ``q<pk>`` and the pks are only meaningful in that database.
"""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from pyverse.quiz.models import Question


class Command(BaseCommand):
    help = "Export {q<pk>: uid} for the legacy-progress shim."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output",
            default=str(
                Path(settings.BASE_DIR)
                / "pyverse/static/data/legacy-progress-map.json",
            ),
        )

    def handle(self, *args, **options):
        mapping = {
            f"q{pk}": uid
            for pk, uid in Question.objects.order_by("pk").values_list(
                "pk",
                "uid",
            )
        }
        out = Path(options["output"])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(mapping, indent=1, sort_keys=True) + "\n")
        self.stdout.write(self.style.SUCCESS(f"{len(mapping)} entries -> {out}"))
        self.stdout.write(
            self.style.WARNING(
                "Only valid if this database equals the one the live site "
                "was built from.",
            ),
        )
