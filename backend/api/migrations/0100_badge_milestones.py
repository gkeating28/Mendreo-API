import api.utils.Fields
import charidfield.fields
import cuid
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0099_badge_distinct_exercises"),
    ]

    operations = [
        # Nullable so every existing badge stays valid. The column is a varchar.
        migrations.AddField(
            model_name="badge",
            name="milestone_key",
            field=api.utils.Fields.EnumField(
                blank=True,
                choices=[
                    ("tour_finished", "tour_finished"),
                    ("insights_opened", "insights_opened"),
                    ("push_enabled", "push_enabled"),
                ],
                db_default=None,
                default=None,
                null=True,
            ),
        ),
        # Records the new rule value. Existing rows already have a rule and are unchanged.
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
                ],
                db_default=None,
                default=None,
                null=True,
            ),
        ),
        migrations.CreateModel(
            name="ConsumerMilestone",
            fields=[
                ("deleted_at", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True, db_index=True)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                (
                    "id",
                    charidfield.fields.CharIDField(
                        default=cuid.cuid,
                        help_text="cuid-format identifier for this entity.",
                        max_length=40,
                        prefix="cms_",
                        primary_key=True,
                        serialize=False,
                        unique=True,
                    ),
                ),
                ("key", api.utils.Fields.EnumField(
                    choices=[
                        ("tour_finished", "tour_finished"),
                        ("insights_opened", "insights_opened"),
                        ("push_enabled", "push_enabled"),
                    ],
                    default="tour_finished",
                )),
                ("achieved_at", models.DateTimeField()),
                (
                    "consumer",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="milestones",
                        to="api.consumer",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("consumer", "key"),
                        name="uniq_consumer_milestone_consumer_key",
                    )
                ],
            },
        ),
    ]
