import api.utils.Fields
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0095_badge_display_fields"),
    ]

    operations = [
        # Database default so a badges table that already has rows, and inserts
        # that omit the column, both keep today's earnable behaviour.
        migrations.AddField(
            model_name="badge",
            name="earnable",
            field=models.BooleanField(db_default=True, default=True),
        ),
        # Nullable so a coming-soon badge can be stored before its rule exists.
        # Existing rows already have a rule, so this does not rewrite them.
        migrations.AlterField(
            model_name="badge",
            name="rule",
            field=api.utils.Fields.EnumField(
                blank=True,
                choices=[
                    ("exercise_runs", "exercise_runs"),
                    ("chat_sessions", "chat_sessions"),
                    ("check_ins", "check_ins"),
                    ("reflected_runs", "reflected_runs"),
                ],
                db_default=None,
                default=None,
                null=True,
            ),
        ),
    ]
