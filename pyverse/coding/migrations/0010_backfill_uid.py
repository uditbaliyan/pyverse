from django.db import migrations

from pyverse.catalog import backfill


def forwards(apps, schema_editor):
    backfill.simple(apps.get_model("coding", "CodingProblem"), "problem", "problem")


class Migration(migrations.Migration):
    dependencies = [("coding", "0009_item_identity")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
