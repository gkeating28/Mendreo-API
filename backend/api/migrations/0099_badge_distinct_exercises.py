import api.utils.Fields
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0098_badge_day_rules"),
    ]

    operations = [
        # The column is already a varchar. This records distinct_exercises
        # so the migration state matches the model. Existing rows are unchanged.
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
                    ("exercise_streak_days", "exercise_streak_days"),
                    ("reflection_streak_days", "reflection_streak_days"),
                    ("check_in_days", "check_in_days"),
                    ("distinct_exercises", "distinct_exercises"),
                ],
                db_default=None,
                default=None,
                null=True,
            ),
        ),
    ]
