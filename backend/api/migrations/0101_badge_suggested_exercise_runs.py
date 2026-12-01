import django.db.models.deletion
import api.utils.Fields
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0100_badge_milestones"),
    ]

    operations = [
        # Nullable so every existing session stays valid. Old runs have no suggestion.
        migrations.AddField(
            model_name="session",
            name="suggested_by_session",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="suggested_runs",
                to="api.session",
            ),
        ),
        # Records the new rule value. Existing badge rows are unchanged.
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
                    ("milestone", "milestone"),
                    ("suggested_exercise_runs", "suggested_exercise_runs"),
                ],
                db_default=None,
                default=None,
                null=True,
            ),
        ),
    ]
