from django.db import migrations

from pyverse.catalog import backfill


def forwards(apps, schema_editor):
    backfill.simple(apps.get_model("quiz", "Quiz"), "quiz", "quiz")
    backfill.questions(apps.get_model("quiz", "Question"))


class Migration(migrations.Migration):
    dependencies = [("quiz", "0007_item_identity")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
