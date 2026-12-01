"""Count badge progress from existing rows and award published badges.

Nothing in this module stores a running total. A failure here is logged and
swallowed by schedule_badge_evaluation so the action that triggered it still
succeeds.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.utils import IntegrityError
from django.utils import timezone

from ..consumer.models import Consumer
from ..message.models import Message
from ..progress.models import ScaleSubmission
from ..session.models import Session
from ..utils import Constants
from .models import Badge, BadgeAward, ConsumerMilestone

logger = logging.getLogger(__name__)


def count_exercise_runs(consumer) -> int:
    """Completed exercise runs. Abandoned and authoring-test sessions are out."""
    return _exercise_runs(consumer).count()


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
    return _reflected_runs(consumer).count()


def _exercise_runs(consumer):
    return Session.objects.filter(
        consumer=consumer,
        exercise__isnull=False,
        completed=True,
        abandoned=False,
        authoring_test=False,
    )


def _reflected_runs(consumer):
    return _exercise_runs(consumer).filter(reflected_at__isnull=False)


def _consumer_zone(consumer):
    """IANA zone from UserSettings, or UTC when the consumer has none.

    Consumer itself does not store a timezone. UserSettings.timezone does,
    and its default is UTC. A missing row or an unknown name also falls back
    to UTC.
    """
    name = ""
    try:
        name = (consumer.user.settings.timezone or "").strip()
    except (AttributeError, ObjectDoesNotExist):
        name = ""
    if not name:
        return ZoneInfo("UTC")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def _local_date(when, zone):
    if when is None:
        return None
    if timezone.is_naive(when):
        when = timezone.make_aware(when, ZoneInfo("UTC"))
    return when.astimezone(zone).date()


def _local_today(consumer):
    return _local_date(timezone.now(), _consumer_zone(consumer))


def _dates_from(consumer, timestamps) -> set:
    zone = _consumer_zone(consumer)
    return {day for day in (_local_date(when, zone) for when in timestamps) if day is not None}


def _current_streak(days: set, today) -> int:
    """Length of the run that includes today, or yesterday if today is empty."""
    if today in days:
        cursor = today
    elif (today - timedelta(days=1)) in days:
        cursor = today - timedelta(days=1)
    else:
        return 0
    length = 0
    while cursor in days:
        length += 1
        cursor -= timedelta(days=1)
    return length


def _longest_streak(days: set) -> int:
    if not days:
        return 0
    ordered = sorted(days)
    best = 1
    run = 1
    for earlier, later in zip(ordered, ordered[1:]):
        gap = (later - earlier).days
        if gap == 1:
            run += 1
            if run > best:
                best = run
        elif gap > 1:
            run = 1
    return best


def _exercise_days(consumer) -> set:
    return _dates_from(
        consumer,
        _exercise_runs(consumer).values_list("completed_at", flat=True),
    )


def _reflection_days(consumer) -> set:
    return _dates_from(
        consumer,
        _reflected_runs(consumer).values_list("reflected_at", flat=True),
    )


def count_exercise_streak_days(consumer) -> int:
    """Current exercise streak, ending today or yesterday. A gap makes this 0."""
    return _current_streak(_exercise_days(consumer), _local_today(consumer))


def longest_exercise_streak_days(consumer) -> int:
    """Longest run of consecutive exercise days. Used by backfill."""
    return _longest_streak(_exercise_days(consumer))


def count_reflection_streak_days(consumer) -> int:
    """Current reflection streak. A finished reflection is the same set as reflected_runs."""
    return _current_streak(_reflection_days(consumer), _local_today(consumer))


def longest_reflection_streak_days(consumer) -> int:
    """Longest run of consecutive reflection days. Used by backfill."""
    return _longest_streak(_reflection_days(consumer))


def count_distinct_exercises(consumer) -> int:
    """Different exercises with at least one completed run.

    Repeat runs of the same exercise count once. The filter is
    completed_runs_queryset: completed, not abandoned, not an authoring test.
    """
    from ..run.services import completed_runs_queryset

    return (
        completed_runs_queryset(consumer)
        .order_by()
        .values("exercise_id")
        .distinct()
        .count()
    )


def count_suggested_exercise_runs(consumer) -> int:
    """Completed runs opened from an accepted Toni suggestion.

    The link is suggested_by_session. A library start leaves it empty, and
    resuming a run does not add it. The filter is completed_runs_queryset.
    """
    from ..run.services import completed_runs_queryset

    return completed_runs_queryset(consumer).filter(
        suggested_by_session__isnull=False
    ).count()


def count_check_in_days(consumer) -> int:
    """Distinct check-in dates. submitted_on is already that calendar day.

    Two scales on the same submitted_on are one day. This is the same count
    as count_check_ins. Mood entries and the pre-exercise check-in are not
    included.
    """
    return count_check_ins(consumer)


STREAK_RULES = {
    Constants.BADGE_RULE_EXERCISE_STREAK_DAYS,
    Constants.BADGE_RULE_REFLECTION_STREAK_DAYS,
}

DAY_PROGRESS_RULES = STREAK_RULES | {Constants.BADGE_RULE_CHECK_IN_DAYS}

COUNTERS = {
    Constants.BADGE_RULE_EXERCISE_RUNS: count_exercise_runs,
    Constants.BADGE_RULE_CHAT_SESSIONS: count_chat_sessions,
    Constants.BADGE_RULE_CHECK_INS: count_check_ins,
    Constants.BADGE_RULE_REFLECTED_RUNS: count_reflected_runs,
    Constants.BADGE_RULE_EXERCISE_STREAK_DAYS: count_exercise_streak_days,
    Constants.BADGE_RULE_REFLECTION_STREAK_DAYS: count_reflection_streak_days,
    Constants.BADGE_RULE_CHECK_IN_DAYS: count_check_in_days,
    Constants.BADGE_RULE_DISTINCT_EXERCISES: count_distinct_exercises,
    Constants.BADGE_RULE_SUGGESTED_EXERCISE_RUNS: count_suggested_exercise_runs,
}


def count_milestone(consumer, key) -> int:
    """1 when this consumer has reported that milestone, otherwise 0.

    Milestone badges are not in COUNTERS. Each badge names its own key, and
    backfill does not count these because nothing was stored before the report.
    """
    if not key:
        return 0
    if ConsumerMilestone.objects.filter(consumer=consumer, key=key).exists():
        return 1
    return 0


def record_milestone(consumer, key):
    """Store the milestone once. A repeat returns the original row and False."""
    existing = ConsumerMilestone.objects.filter(consumer=consumer, key=key).first()
    if existing is not None:
        return existing, False
    try:
        row = ConsumerMilestone.objects.create(
            consumer=consumer,
            key=key,
            achieved_at=timezone.now(),
        )
    except IntegrityError:
        return ConsumerMilestone.objects.get(consumer=consumer, key=key), False
    return row, True


def count_for_backfill(consumer, rule: str) -> int:
    """Live counts, except streak badges use the longest streak ever.

    A milestone has no history, so this stays 0 and backfill awards nothing.
    """
    if rule == Constants.BADGE_RULE_MILESTONE:
        return 0
    if rule == Constants.BADGE_RULE_EXERCISE_STREAK_DAYS:
        return longest_exercise_streak_days(consumer)
    if rule == Constants.BADGE_RULE_REFLECTION_STREAK_DAYS:
        return longest_reflection_streak_days(consumer)
    return count_for_rule(consumer, rule)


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
    if consumer is None:
        return 0
    milestone = rule == Constants.BADGE_RULE_MILESTONE
    if milestone:
        count = 0
    else:
        counter = COUNTERS.get(rule)
        if counter is None:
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
        reached = count_milestone(consumer, badge.milestone_key) if milestone else count
        if reached < badge.threshold:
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
            award = awards.get(badge.id)
            earned = award is not None
            if badge.rule == Constants.BADGE_RULE_MILESTONE:
                current = count_milestone(consumer, badge.milestone_key)
            else:
                if badge.rule not in counts:
                    counts[badge.rule] = count_for_rule(consumer, badge.rule)
                current = counts[badge.rule]
            if earned and badge.rule in DAY_PROGRESS_RULES:
                current = target
            elif target >= 0:
                current = min(current, target)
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
    Milestone badges have no history, so they are skipped too.
    Returns (candidates, awarded). Dry runs write nothing and report awarded 0.
    """
    badges = list(_awardable_badges().order_by("order", "id"))
    if not badges:
        return 0, 0
    rules = {badge.rule for badge in badges if badge.rule != Constants.BADGE_RULE_MILESTONE}
    consumer_ids = list(Consumer.objects.values_list("pk", flat=True))
    candidates = 0
    awarded = 0
    for consumer_id in consumer_ids:
        consumer = Consumer.objects.filter(pk=consumer_id).first()
        if consumer is None:
            continue
        counts = {rule: count_for_backfill(consumer, rule) for rule in rules}
        existing = set(
            BadgeAward.objects.filter(consumer=consumer, badge__in=badges).values_list(
                "badge_id", flat=True
            )
        )
        for badge in badges:
            if badge.rule == Constants.BADGE_RULE_MILESTONE:
                continue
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
