"""Count badge progress from existing rows and award published badges.

Nothing in this module stores a running total. A failure here is logged and
swallowed by schedule_badge_evaluation so the action that triggered it still
succeeds.
"""

from __future__ import annotations

import logging

from django.db import transaction
from django.db.utils import IntegrityError
from django.utils import timezone

from ..consumer.models import Consumer
from ..message.models import Message
from ..progress.models import ScaleSubmission
from ..session.models import Session
from ..utils import Constants
from .models import Badge, BadgeAward

logger = logging.getLogger(__name__)


def count_exercise_runs(consumer) -> int:
    """Completed exercise runs. Abandoned and authoring-test sessions are out."""
    return Session.objects.filter(
        consumer=consumer,
        exercise__isnull=False,
        completed=True,
        abandoned=False,
        authoring_test=False,
    ).count()


def count_chat_sessions(consumer) -> int:
    """General chats that ended normally and contain a consumer message.

    A consumer message is a non-deleted Message whose sender Participant has
    consumer_id set and whose text is not "". That is the same test as
    session_close._user_spoke. The saved first-chat opener is an agent
    Participant (consumer_id is null), so a chat the person never answered
    does not count. Session.consumer_messages_no is not read.

    Ended means closed_at is set and close_reason is client or inactivity.
    high_risk does not count. Exercise runs and authoring tests are not
    general chats.
    """
    spoken = (
        Message.objects.filter(sender__consumer_id__isnull=False)
        .exclude(text="")
        .values("session_id")
    )
    return Session.objects.filter(
        consumer=consumer,
        exercise__isnull=True,
        authoring_test=False,
        closed_at__isnull=False,
        close_reason__in=(
            Constants.CLOSE_REASON_CLIENT,
            Constants.CLOSE_REASON_INACTIVITY,
        ),
        id__in=spoken,
    ).count()


def count_check_ins(consumer) -> int:
    """Distinct Ireland days with a Progress scale submission.

    MoodEntry rows and the pre-exercise check-in on a Session are different
    tables and are not counted. Two scales on the same submitted_on are one day.
    """
    return (
        ScaleSubmission.objects.filter(consumer=consumer)
        .values("submitted_on")
        .distinct()
        .count()
    )


def count_reflected_runs(consumer) -> int:
    """Completed exercise runs whose reflection was finished."""
    return Session.objects.filter(
        consumer=consumer,
        exercise__isnull=False,
        completed=True,
        abandoned=False,
        authoring_test=False,
        reflected_at__isnull=False,
    ).count()


COUNTERS = {
    Constants.BADGE_RULE_EXERCISE_RUNS: count_exercise_runs,
    Constants.BADGE_RULE_CHAT_SESSIONS: count_chat_sessions,
    Constants.BADGE_RULE_CHECK_INS: count_check_ins,
    Constants.BADGE_RULE_REFLECTED_RUNS: count_reflected_runs,
}


def count_for_rule(consumer, rule: str) -> int:
    counter = COUNTERS.get(rule)
    if counter is None:
        return 0
    return counter(consumer)


def _consumer_id(consumer):
    if consumer is None:
        return None
    if isinstance(consumer, str):
        return consumer
    return getattr(consumer, "pk", None)


def _award(consumer, badge, *, seen: bool) -> bool:
    """Create the award once. True when this call inserted the row."""
    if BadgeAward.objects.filter(consumer=consumer, badge=badge).exists():
        return False
    now = timezone.now()
    try:
        BadgeAward.objects.create(
            consumer=consumer,
            badge=badge,
            awarded_at=now,
            seen_at=now if seen else None,
        )
    except IntegrityError:
        return False
    return True


def _awardable_badges(rule=None):
    """Published badges that can still be awarded.

    A coming-soon badge (earnable false, or no rule yet) is never included.
    """
    query = (
        Badge.objects.filter(status=Constants.BADGE_STATUS_PUBLISHED, earnable=True)
        .exclude(rule__isnull=True)
        .exclude(rule="")
    )
    if rule is not None:
        query = query.filter(rule=rule)
    return query


def evaluate_badges(consumer, rule: str) -> int:
    """Award every published earnable badge of this rule whose count is already met.

    Existing awards are left alone, including seen_at. Drafts, badges with no
    rule, and badges that are not earnable are skipped.
    Returns the number of awards created.
    """
    counter = COUNTERS.get(rule)
    if counter is None or consumer is None:
        return 0
    count = counter(consumer)
    badges = _awardable_badges(rule)
    existing = set(
        BadgeAward.objects.filter(consumer=consumer, badge__in=badges).values_list(
            "badge_id", flat=True
        )
    )
    created = 0
    for badge in badges:
        if not badge.earnable or not badge.rule:
            continue
        if badge.id in existing or badge.threshold < 1:
            continue
        if count < badge.threshold:
            continue
        if _award(consumer, badge, seen=False):
            created += 1
    return created


def schedule_badge_evaluation(consumer, rule: str) -> None:
    """Run evaluate_badges after the current transaction commits.

    The callback catches every exception. Callers can invoke this directly.
    """
    try:
        consumer_id = _consumer_id(consumer)
        if not consumer_id:
            return

        def _run():
            try:
                fresh = Consumer.objects.filter(pk=consumer_id).first()
                if fresh is None:
                    return
                evaluate_badges(fresh, rule)
            except Exception:
                logger.exception(
                    "Badge evaluation failed for consumer %s rule %s",
                    consumer_id,
                    rule,
                )

        transaction.on_commit(_run)
    except Exception:
        logger.exception("Badge evaluation could not be scheduled for rule %s", rule)


def badge_image_url(image) -> str | None:
    """Original image URL, or null when the badge has no image."""
    if image is None:
        return None
    from ..image.serializers import ImageListSerializer

    return ImageListSerializer().get_original(image)


def _progress_cta(badge, earned: bool):
    """Button for an unearned badge. Earned badges, and badges with no pair, omit it."""
    if earned:
        return None
    label = (badge.cta_label or "").strip()
    destination = badge.cta_destination or None
    if not label or not destination:
        return None
    return {"label": label, "destination": destination}


def progress_for(consumer) -> list[dict]:
    """Every published badge, in catalogue order, with this consumer's own progress."""
    badges = list(
        Badge.objects.filter(status=Constants.BADGE_STATUS_PUBLISHED)
        .select_related("image", "group")
        .order_by("order", "id")
    )
    awards = {
        award.badge_id: award
        for award in BadgeAward.objects.filter(consumer=consumer, badge__in=badges)
    }
    counts = {}
    payload = []
    for badge in badges:
        target = badge.threshold
        # Coming soon: show the badge, but do not count activity or offer the button.
        if not badge.earnable:
            award = None
            current = 0
            earned = False
        else:
            if badge.rule not in counts:
                counts[badge.rule] = count_for_rule(consumer, badge.rule)
            award = awards.get(badge.id)
            current = counts[badge.rule]
            if target >= 0:
                current = min(current, target)
            earned = award is not None
        payload.append(
            {
                "id": badge.id,
                "title": badge.title,
                "description": badge.description,
                "image": badge_image_url(badge.image),
                "rule": badge.rule,
                "threshold": badge.threshold,
                "earned": earned,
                "awardedAt": award.awarded_at.isoformat() if award else None,
                "seen": bool(award and award.seen_at),
                "progress": {"current": current, "target": target},
                "group": {
                    "id": badge.group_id,
                    "title": badge.group.title,
                    "order": badge.group.order,
                },
                "icon": badge.icon or "",
                "cta": None if not badge.earnable else _progress_cta(badge, earned),
                "earnable": bool(badge.earnable),
            }
        )
    return payload


def mark_badges_seen(consumer, badge_ids: list[str]) -> list[str]:
    """Set seen_at on this consumer's own unseen awards. Other consumers are untouched."""
    now = timezone.now()
    awards = list(
        BadgeAward.objects.filter(
            consumer=consumer,
            badge_id__in=badge_ids,
            seen_at__isnull=True,
        )
    )
    ids = [award.badge_id for award in awards]
    if ids:
        BadgeAward.objects.filter(id__in=[award.id for award in awards]).update(
            seen_at=now,
            updated_at=now,
        )
    return ids


def backfill_badges(*, apply: bool) -> tuple[int, int]:
    """Award published earnable badges already earned. seen_at matches awarded_at.

    Badges that are not earnable, or have no rule, are skipped.
    Returns (candidates, awarded). Dry runs write nothing and report awarded 0.
    """
    badges = list(_awardable_badges().order_by("order", "id"))
    if not badges:
        return 0, 0
    rules = {badge.rule for badge in badges}
    consumer_ids = list(Consumer.objects.values_list("pk", flat=True))
    candidates = 0
    awarded = 0
    for consumer_id in consumer_ids:
        consumer = Consumer.objects.filter(pk=consumer_id).first()
        if consumer is None:
            continue
        counts = {rule: count_for_rule(consumer, rule) for rule in rules}
        existing = set(
            BadgeAward.objects.filter(consumer=consumer, badge__in=badges).values_list(
                "badge_id", flat=True
            )
        )
        for badge in badges:
            if not badge.earnable or not badge.rule:
                continue
            if badge.id in existing or badge.threshold < 1:
                continue
            if counts.get(badge.rule, 0) < badge.threshold:
                continue
            candidates += 1
            if not apply:
                continue
            if _award(consumer, badge, seen=True):
                awarded += 1
    return candidates, awarded
