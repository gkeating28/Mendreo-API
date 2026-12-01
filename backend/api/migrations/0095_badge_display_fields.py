import api.utils.Fields
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0094_badge_badgeaward"),
    ]

    operations = [
        # Database defaults so a badges table that already has rows, and inserts
        # from code that does not name these columns, both succeed.
        migrations.AddField(
            model_name="badge",
            name="category",
            field=api.utils.Fields.EnumField(
                choices=[
                    ("getting_started", "getting_started"),
                    ("practice", "practice"),
                    ("reflection", "reflection"),
                    ("tony", "tony"),
                ],
                db_default="practice",
                default="practice",
            ),
        ),
        migrations.AddField(
            model_name="badge",
            name="icon",
            field=models.CharField(blank=True, db_default="", default="", max_length=64),
        ),
        migrations.AddField(
            model_name="badge",
            name="cta_label",
            field=models.CharField(blank=True, db_default="", default="", max_length=64),
        ),
        migrations.AddField(
            model_name="badge",
            name="cta_destination",
            field=api.utils.Fields.EnumField(
                blank=True,
                choices=[
                    ("home_check_in", "home_check_in"),
                    ("onboarding_tour", "onboarding_tour"),
                    ("settings_notifications", "settings_notifications"),
                    ("practice", "practice"),
                    ("reflect", "reflect"),
                    ("insights", "insights"),
                    ("chat", "chat"),
                ],
                db_default=None,
                default=None,
                null=True,
            ),
        ),
    ]
