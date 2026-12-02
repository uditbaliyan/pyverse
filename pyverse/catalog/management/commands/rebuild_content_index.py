from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from pyverse.catalog.index import MissingSubjectError
from pyverse.catalog.index import rebuild


class Command(BaseCommand):
    help = (
        "Rebuild the ContentItem index (idempotent; never deletes). Fails and "
        "writes nothing if a published item has no subject."
    )

    def handle(self, *args, **options):
        try:
            stats = rebuild()
        except MissingSubjectError as exc:
            msg = f"{exc}\nRun apply_subject_mapping first."
            raise CommandError(msg) from exc
        self.stdout.write(
            "content index: " + ", ".join(f"{k}={v}" for k, v in stats.items()),
        )
