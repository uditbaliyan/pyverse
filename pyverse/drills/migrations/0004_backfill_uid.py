from django.db import migrations

from pyverse.catalog import backfill


def forwards(apps, schema_editor):
    backfill.simple(apps.get_model("drills", "ParsonsProblem"), "puzzle", "puzzle")


class Migration(migrations.Migration):
    dependencies = [("drills", "0003_item_identity")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
