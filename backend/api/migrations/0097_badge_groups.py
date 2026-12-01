import charidfield.fields
import cuid
import django.db.models.deletion
from django.db import migrations, models


# Titles are the shelf labels. The third value is the old category key.
_SEED = (
    (1, "Getting started", "getting_started"),
    (2, "Practice", "practice"),
    (3, "Reflection", "reflection"),
    (4, "Chatting with Toni", "tony"),
)


def seed_groups(apps, schema_editor):
    BadgeGroup = apps.get_model("api", "BadgeGroup")
    for order, title, _category in _SEED:
        if BadgeGroup.objects.filter(title=title, deleted_at=None).exists():
            continue
        BadgeGroup.objects.create(title=title, order=order)


def assign_groups(apps, schema_editor):
    Badge = apps.get_model("api", "Badge")
    BadgeGroup = apps.get_model("api", "BadgeGroup")
    for _order, title, category in _SEED:
        group = (
            BadgeGroup.objects.filter(title=title, deleted_at=None)
            .order_by("order", "id")
            .first()
        )
        if group is None:
            raise RuntimeError(f"Seeded badge group {title} is missing.")
        Badge.objects.filter(category=category).update(group_id=group.id)
    missing = Badge.objects.filter(group__isnull=True).count()
    if missing:
        raise RuntimeError(
            f"{missing} badges have no group because their category did not match a seeded group."
        )


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0096_badge_earnable"),
    ]

    operations = [
        migrations.CreateModel(
            name="BadgeGroup",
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
                        prefix="bgrp_",
                        primary_key=True,
                        serialize=False,
                        unique=True,
                    ),
                ),
                ("title", models.CharField(max_length=255)),
                ("order", models.PositiveIntegerField(default=0)),
            ],
            options={
                "ordering": ["order", "id"],
            },
        ),
        migrations.RunPython(seed_groups, migrations.RunPython.noop),
        # Nullable first so the live table can take the column before rows are filled.
        migrations.AddField(
            model_name="badge",
            name="group",
            field=models.ForeignKey(
                blank=True,
                db_default=None,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="badges",
                to="api.badgegroup",
            ),
        ),
        migrations.RunPython(assign_groups, migrations.RunPython.noop),
        # Every badge now has a group, so the column can be required.
        migrations.AlterField(
            model_name="badge",
            name="group",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="badges",
                to="api.badgegroup",
            ),
        ),
        migrations.RemoveField(
            model_name="badge",
            name="category",
        ),
    ]
