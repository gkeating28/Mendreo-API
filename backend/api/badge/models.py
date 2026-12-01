from django.core.validators import MinValueValidator
from django.db import models

from ..image.models import Image
from ..consumer.models import Consumer
from ..utils import Constants
from ..utils.Fields import CharIDField, EnumField
from ..utils.Models import SmartModel


class BadgeGroup(SmartModel):
    """A shelf the Progress tab uses to cluster badges. Managed by admins."""

    id = CharIDField(primary_key=True, prefix="bgrp_")

    title = models.CharField(max_length=255)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return "BadgeGroup: {}".format(self.id)

    def get_permission_key(self):
        """Role checks pass the view in as this argument. Reuse exercises for now."""
        return "exercises"


class Badge(SmartModel):
    """A catalogue award. Progress is counted from live rows, never stored here."""

    id = CharIDField(primary_key=True, prefix="bdg_")

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    image = models.ForeignKey(
        Image,
        related_name="badges",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    # Empty when the badge is shown before its rule exists.
    # db_default keeps an insert that omits the column valid on the shared database.
    rule = EnumField(
        options=Constants.BADGE_RULES,
        null=True,
        blank=True,
        default=None,
        db_default=None,
    )
    earnable = models.BooleanField(default=True, db_default=True)
    threshold = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    status = EnumField(
        options=Constants.BADGE_STATUSES,
        default=Constants.BADGE_STATUS_DRAFT,
    )
    order = models.PositiveIntegerField(default=0)

    # Display only. Awarding does not read these.
    group = models.ForeignKey(
        BadgeGroup,
        related_name="badges",
        on_delete=models.PROTECT,
    )
    icon = models.CharField(max_length=64, blank=True, default="", db_default="")
    cta_label = models.CharField(max_length=64, blank=True, default="", db_default="")
    cta_destination = EnumField(
        options=Constants.BADGE_DESTINATIONS,
        null=True,
        blank=True,
        default=None,
        db_default=None,
    )
    # Which client event a milestone badge waits for. Empty for every other rule.
    milestone_key = EnumField(
        options=Constants.BADGE_MILESTONES,
        null=True,
        blank=True,
        default=None,
        db_default=None,
    )

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return "Badge: {}".format(self.id)

    def get_permission_key(self):
        """Role checks pass the view in as this argument. Reuse exercises for now."""
        return "exercises"


class BadgeAward(SmartModel):
    """One award of one badge to one consumer. seen_at stays null until they open it."""

    id = CharIDField(primary_key=True, prefix="bawd_")

    consumer = models.ForeignKey(
        Consumer,
        related_name="badge_awards",
        on_delete=models.CASCADE,
    )
    badge = models.ForeignKey(
        Badge,
        related_name="awards",
        on_delete=models.CASCADE,
    )
    awarded_at = models.DateTimeField()
    seen_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["consumer", "badge"],
                name="uniq_badge_award_consumer_badge",
            ),
        ]

    def __str__(self):
        return "BadgeAward: {}".format(self.id)


class ConsumerMilestone(SmartModel):
    """One client event the signed-in consumer has reported. There is no history before this row."""

    id = CharIDField(primary_key=True, prefix="cms_")

    consumer = models.ForeignKey(
        Consumer,
        related_name="milestones",
        on_delete=models.CASCADE,
    )
    key = EnumField(options=Constants.BADGE_MILESTONES)
    achieved_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["consumer", "key"],
                name="uniq_consumer_milestone_consumer_key",
            ),
        ]

    def __str__(self):
        return "ConsumerMilestone: {}".format(self.id)
