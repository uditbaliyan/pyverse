from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("quiz", "0008_backfill_uid")]
    operations = [
        migrations.AlterField(
            model_name="quiz",
            name="uid",
            field=models.CharField(
                editable=False,
                help_text="Stable id, assigned once. Progress and directories key on it.",
                max_length=200,
                unique=True,
            ),
        ),
        migrations.AlterField(
            model_name="question",
            name="uid",
            field=models.CharField(
                editable=False,
                help_text="Stable id, assigned once. Progress and directories key on it.",
                max_length=200,
                unique=True,
            ),
        ),
    ]
