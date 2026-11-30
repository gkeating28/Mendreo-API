from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0092_consumer_crisis_notice_pending"),
    ]

    operations = [
        migrations.AddField(
            model_name="session",
            name="reflection_started_at",
            field=models.DateTimeField(blank=True, null=True, db_default=None),
        ),
        migrations.AddField(
            model_name="session",
            name="reflected_at",
            field=models.DateTimeField(blank=True, null=True, db_default=None),
        ),
    ]
