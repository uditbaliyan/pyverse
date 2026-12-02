from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("drills", "0004_backfill_uid")]
    operations = [
        migrations.AlterField(
            model_name="parsonsproblem",
            name="uid",
            field=models.CharField(
                editable=False,
                help_text="Stable id, assigned once. Progress and directories key on it.",
                max_length=200,
                unique=True,
            ),
        ),
    ]
