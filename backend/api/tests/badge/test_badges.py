from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone as dt_timezone
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework import status

from api.badge.models import Badge, BadgeAward, BadgeGroup, ConsumerMilestone
from api.badge.services import (
    count_chat_sessions,
    count_check_in_days,
    count_check_ins,
    count_distinct_exercises,
    count_exercise_runs,
    count_exercise_streak_days,
    count_milestone,
    count_reflected_runs,
    count_reflection_streak_days,
    count_suggested_exercise_runs,
    evaluate_badges,
    longest_exercise_streak_days,
    longest_reflection_streak_days,
    progress_for,
)
from api.image.models import Image
from api.image.serializers import ImageListSerializer
from api.message.models import Message
from api.mood.models import MoodEntry
from api.participant.models import Participant
from api.permissions.models import Permissions
from api.progress.models import ScaleSubmission
from api.progress.services import submit_check_in
from api.role.models import Role
from api.session.models import Session
from api.user.models import UserSettings
from api.utils import Constants
from api.utils.session_close import close_session

from ..TestCase import TestCase as ApiTestCase
from ..utils.BaseTest import BaseTest
from ..utils.manager import Auth
from ..utils.test_session_progress import _consumer, _exercise


def _practice_group():
    group = BadgeGroup.objects.filter(title="Practice").order_by("order", "id").first()
    if group is None:
        group = BadgeGroup.objects.create(title="Practice", order=2)
    return group


def _badge(
    rule,
    threshold=1,
    *,
    status=None,
    order=1,
    title="Badge",
    image=None,
    group=None,
    earnable=True,
    milestone_key=None,
):
    return Badge.objects.create(
        title=title,
        description="",
        rule=rule,
        threshold=threshold,
        status=status or Constants.BADGE_STATUS_PUBLISHED,
        order=order,
        image=image,
        group=group or _practice_group(),
        earnable=earnable,
        milestone_key=milestone_key,
    )


def _run(consumer, exercise, **kwargs):
    fields = dict(
        consumer=consumer,
        exercise=exercise,
        completed=True,
        abandoned=False,
        authoring_test=False,
        completed_at=timezone.now(),
    )
    fields.update(kwargs)
    return Session.objects.create(**fields)


def _speak(session, text="hello", *, consumer=True):
    user, agent = Participant.create_participants(session)
    sender = user if consumer else agent
    return Message.objects.create(session=session, sender=sender, text=text)


@contextmanager
def _quiet_close():
    with (
        patch("api.utils.session_close._rate"),
        patch("api.utils.session_close._extract_pending_question"),
        patch("api.utils.session_close._update_exercise_summary"),
        patch("api.utils.session_close._update_run_summary"),
    ):
        yield


class BadgeCountTests(TestCase):
    def setUp(self):
        self.consumer = _consumer()
        self.exercise = _exercise(1)

    def test_exercise_runs_count_completed_only(self):
        _run(self.consumer, self.exercise)
        _run(self.consumer, self.exercise)
        _run(self.consumer, self.exercise, abandoned=True)
        _run(self.consumer, self.exercise, authoring_test=True)
        _run(self.consumer, self.exercise, completed=False, completed_at=None)
        Session.objects.create(consumer=self.consumer, exercise=None, completed=True)

        self.assertEqual(count_exercise_runs(self.consumer), 2)

    def test_chat_sessions_require_a_consumer_message_and_a_normal_close(self):
        def chat(**kwargs):
            text = kwargs.pop("text", "hello")
            speaker = kwargs.pop("speaker", "consumer")
            session = Session.objects.create(consumer=self.consumer, exercise=None, **kwargs)
            if speaker == "consumer":
                _speak(session, text, consumer=True)
            elif speaker == "agent":
                _speak(session, text, consumer=False)
            return session

        closed = dict(closed_at=timezone.now(), close_reason=Constants.CLOSE_REASON_CLIENT)
        chat(**closed)
        chat(**closed, text="")
        chat(**closed, speaker="agent")
        chat(**closed, speaker=None)
        chat(closed_at=None, close_reason=None)
        chat(
            closed_at=timezone.now(),
            close_reason=Constants.CLOSE_REASON_HIGH_RISK,
        )
        chat(
            closed_at=timezone.now(),
            close_reason=Constants.CLOSE_REASON_INACTIVITY,
        )
        chat(**closed, authoring_test=True)
        exercise_chat = _run(self.consumer, self.exercise)
        exercise_chat.closed_at = timezone.now()
        exercise_chat.close_reason = Constants.CLOSE_REASON_CLIENT
        exercise_chat.save(update_fields=["closed_at", "close_reason", "updated_at"])
        _speak(exercise_chat, "done")

        # client + inactivity. Blank, agent-only, unclosed, high risk,
        # authoring, and the exercise run are excluded.
        self.assertEqual(count_chat_sessions(self.consumer), 2)

    def test_check_ins_are_distinct_scale_days(self):
        ScaleSubmission.objects.create(
            consumer=self.consumer,
            scale_type=Constants.SCALE_TYPE_ANXIETY,
            total_score=4,
            submitted_on=date(2026, 11, 1),
        )
        ScaleSubmission.objects.create(
            consumer=self.consumer,
            scale_type=Constants.SCALE_TYPE_POSITIVE_EMOTION,
            total_score=6,
            submitted_on=date(2026, 11, 1),
        )
        ScaleSubmission.objects.create(
            consumer=self.consumer,
            scale_type=Constants.SCALE_TYPE_ANXIETY,
            total_score=2,
            submitted_on=date(2026, 11, 2),
        )
        MoodEntry.objects.create(consumer=self.consumer, mood_score=4, note="ok")
        Session.objects.create(
            consumer=self.consumer,
            exercise=self.exercise,
            pre_exercise_completed_at=timezone.now(),
            pre_exercise_prompt_summary="A bit tense",
        )

        self.assertEqual(count_check_ins(self.consumer), 2)

    def test_reflected_runs_are_finished_reflections_on_completed_runs(self):
        _run(self.consumer, self.exercise, reflected_at=timezone.now())
        _run(self.consumer, self.exercise, reflected_at=None)
        _run(self.consumer, self.exercise, reflected_at=timezone.now(), abandoned=True)
        _run(
            self.consumer,
            self.exercise,
            reflected_at=timezone.now(),
            authoring_test=True,
        )
        Session.objects.create(
            consumer=self.consumer,
            exercise=None,
            reflected_at=timezone.now(),
            completed=True,
        )

        self.assertEqual(count_reflected_runs(self.consumer), 1)


class BadgeDayRuleTests(TestCase):
    def setUp(self):
        self.consumer = _consumer()
        self.exercise = _exercise(1)
        self.now = timezone.now()

    def _days_ago(self, days, hours=0):
        return self.now - timedelta(days=days, hours=hours)

    def test_exercise_streak_counts_each_day_once_and_a_gap_resets_it(self):
        _run(self.consumer, self.exercise, completed_at=self.now)
        _run(self.consumer, self.exercise, completed_at=self.now - timedelta(hours=3))
        _run(self.consumer, self.exercise, completed_at=self._days_ago(1))
        self.assertEqual(count_exercise_streak_days(self.consumer), 2)
        self.assertEqual(longest_exercise_streak_days(self.consumer), 2)

        for days_ago in (6, 5, 4):
            _run(self.consumer, self.exercise, completed_at=self._days_ago(days_ago))
        self.assertEqual(count_exercise_streak_days(self.consumer), 2)
        self.assertEqual(longest_exercise_streak_days(self.consumer), 3)

        only_old = _consumer()
        _run(only_old, self.exercise, completed_at=self._days_ago(3))
        _run(only_old, self.exercise, completed_at=self._days_ago(2))
        self.assertEqual(count_exercise_streak_days(only_old), 0)
        self.assertEqual(longest_exercise_streak_days(only_old), 2)

    def test_a_streak_that_ended_yesterday_still_counts(self):
        _run(self.consumer, self.exercise, completed_at=self._days_ago(1))
        _run(self.consumer, self.exercise, completed_at=self._days_ago(2))
        self.assertEqual(count_exercise_streak_days(self.consumer), 2)

    def test_reflection_streak_uses_finished_reflections(self):
        _run(self.consumer, self.exercise, reflected_at=self.now, completed_at=self._days_ago(3))
        _run(self.consumer, self.exercise, reflected_at=self._days_ago(1))
        _run(self.consumer, self.exercise, reflected_at=None, completed_at=self.now)
        _run(self.consumer, self.exercise, reflected_at=self.now, abandoned=True)
        _run(self.consumer, self.exercise, reflected_at=self.now, authoring_test=True)
        self.assertEqual(count_reflection_streak_days(self.consumer), 2)
        self.assertEqual(longest_reflection_streak_days(self.consumer), 2)

    def test_check_in_days_count_a_calendar_day_once(self):
        ScaleSubmission.objects.create(
            consumer=self.consumer,
            scale_type=Constants.SCALE_TYPE_ANXIETY,
            total_score=4,
            submitted_on=date(2026, 11, 1),
        )
        ScaleSubmission.objects.create(
            consumer=self.consumer,
            scale_type=Constants.SCALE_TYPE_POSITIVE_EMOTION,
            total_score=6,
            submitted_on=date(2026, 11, 1),
        )
        ScaleSubmission.objects.create(
            consumer=self.consumer,
            scale_type=Constants.SCALE_TYPE_ANXIETY,
            total_score=2,
            submitted_on=date(2026, 11, 3),
        )
        self.assertEqual(count_check_in_days(self.consumer), 2)

    def test_distinct_exercises_count_each_exercise_once(self):
        other = _exercise(1)
        _run(self.consumer, self.exercise)
        _run(self.consumer, self.exercise)
        _run(self.consumer, other)
        _run(self.consumer, self.exercise, abandoned=True)
        _run(self.consumer, other, authoring_test=True)
        Session.objects.create(
            consumer=self.consumer,
            exercise=None,
            completed=True,
            abandoned=False,
            authoring_test=False,
        )
        self.assertEqual(count_distinct_exercises(self.consumer), 2)

        badge = _badge(Constants.BADGE_RULE_DISTINCT_EXERCISES, 2, title="Two exercises")
        self.assertEqual(progress_for(self.consumer)[0]["progress"], {"current": 2, "target": 2})
        self.assertFalse(progress_for(self.consumer)[0]["earned"])
        self.assertEqual(
            evaluate_badges(self.consumer, Constants.BADGE_RULE_DISTINCT_EXERCISES),
            1,
        )
        self.assertEqual(
            evaluate_badges(self.consumer, Constants.BADGE_RULE_DISTINCT_EXERCISES),
            0,
        )
        self.assertEqual(BadgeAward.objects.filter(badge=badge).count(), 1)
        earned = progress_for(self.consumer)[0]
        self.assertTrue(earned["earned"])
        self.assertEqual(earned["progress"], {"current": 2, "target": 2})

        capped = _badge(Constants.BADGE_RULE_DISTINCT_EXERCISES, 1, title="One exercise", order=2)
        row = next(item for item in progress_for(self.consumer) if item["id"] == capped.id)
        self.assertEqual(row["progress"], {"current": 1, "target": 1})
        self.assertFalse(row["earned"])

    def test_streak_days_follow_the_user_settings_timezone(self):
        UserSettings.objects.create(user=self.consumer.user, timezone="Pacific/Auckland")
        # 14:00 UTC on 1 Jan is 2 Jan in Auckland. 10:00 UTC is still 1 Jan there.
        _run(
            self.consumer,
            self.exercise,
            completed_at=datetime(2026, 1, 1, 14, 0, tzinfo=dt_timezone.utc),
        )
        _run(
            self.consumer,
            self.exercise,
            completed_at=datetime(2026, 1, 1, 10, 0, tzinfo=dt_timezone.utc),
        )
        self.assertEqual(longest_exercise_streak_days(self.consumer), 2)

        other = _consumer()
        _run(
            other,
            self.exercise,
            completed_at=datetime(2026, 1, 1, 14, 0, tzinfo=dt_timezone.utc),
        )
        _run(
            other,
            self.exercise,
            completed_at=datetime(2026, 1, 1, 10, 0, tzinfo=dt_timezone.utc),
        )
        self.assertEqual(longest_exercise_streak_days(other), 1)

    def test_an_award_stays_after_the_streak_breaks(self):
        badge = _badge(Constants.BADGE_RULE_EXERCISE_STREAK_DAYS, 2, title="Two days")
        first = _run(self.consumer, self.exercise, completed_at=self.now)
        second = _run(self.consumer, self.exercise, completed_at=self._days_ago(1))
        self.assertEqual(
            evaluate_badges(self.consumer, Constants.BADGE_RULE_EXERCISE_STREAK_DAYS),
            1,
        )

        first.completed_at = self._days_ago(10)
        second.completed_at = self._days_ago(9)
        first.save(update_fields=["completed_at", "updated_at"])
        second.save(update_fields=["completed_at", "updated_at"])
        self.assertEqual(count_exercise_streak_days(self.consumer), 0)
        self.assertEqual(
            evaluate_badges(self.consumer, Constants.BADGE_RULE_EXERCISE_STREAK_DAYS),
            0,
        )
        self.assertEqual(BadgeAward.objects.filter(badge=badge).count(), 1)

        row = progress_for(self.consumer)[0]
        self.assertTrue(row["earned"])
        self.assertEqual(row["progress"], {"current": 2, "target": 2})

    def test_progress_uses_the_current_streak_until_the_badge_is_earned(self):
        _badge(Constants.BADGE_RULE_EXERCISE_STREAK_DAYS, 2, title="Two days")
        _run(self.consumer, self.exercise, completed_at=self.now)
        _run(self.consumer, self.exercise, completed_at=self._days_ago(1))
        _run(self.consumer, self.exercise, completed_at=self._days_ago(2))
        row = progress_for(self.consumer)[0]
        self.assertFalse(row["earned"])
        self.assertEqual(row["progress"], {"current": 2, "target": 2})

        _badge(Constants.BADGE_RULE_CHECK_IN_DAYS, 3, title="Three check-ins", order=2)
        for day in (1, 3, 8):
            ScaleSubmission.objects.create(
                consumer=self.consumer,
                scale_type=Constants.SCALE_TYPE_ANXIETY,
                total_score=1,
                submitted_on=date(2026, 10, day),
            )
        check_in = progress_for(self.consumer)[1]
        self.assertEqual(check_in["progress"], {"current": 3, "target": 3})
        self.assertFalse(check_in["earned"])


class BadgeAwardTests(TestCase):
    def setUp(self):
        self.consumer = _consumer()
        self.exercise = _exercise(1)

    def test_award_is_idempotent_and_drafts_are_never_awarded(self):
        published = _badge(Constants.BADGE_RULE_EXERCISE_RUNS, 2, title="Two runs")
        draft = _badge(
            Constants.BADGE_RULE_EXERCISE_RUNS,
            1,
            status=Constants.BADGE_STATUS_DRAFT,
            order=2,
            title="Draft",
        )
        _run(self.consumer, self.exercise)

        self.assertEqual(evaluate_badges(self.consumer, Constants.BADGE_RULE_EXERCISE_RUNS), 0)
        self.assertFalse(BadgeAward.objects.exists())

        _run(self.consumer, self.exercise)
        self.assertEqual(evaluate_badges(self.consumer, Constants.BADGE_RULE_EXERCISE_RUNS), 1)
        self.assertEqual(evaluate_badges(self.consumer, Constants.BADGE_RULE_EXERCISE_RUNS), 0)
        award = BadgeAward.objects.get(consumer=self.consumer, badge=published)
        self.assertIsNone(award.seen_at)
        self.assertFalse(BadgeAward.objects.filter(badge=draft).exists())

        draft.status = Constants.BADGE_STATUS_PUBLISHED
        draft.save(update_fields=["status", "updated_at"])
        self.assertEqual(evaluate_badges(self.consumer, Constants.BADGE_RULE_EXERCISE_RUNS), 1)
        self.assertEqual(BadgeAward.objects.filter(consumer=self.consumer).count(), 2)

    def test_progress_is_ordered_capped_and_only_this_consumer(self):
        image = Image.objects.create(
            created_by=self.consumer.user,
            original="https://cdn.example/badge.png",
            name="badge.png",
            width=8,
            height=8,
            uploaded=True,
        )
        near = _badge(
            Constants.BADGE_RULE_EXERCISE_RUNS,
            2,
            order=1,
            title="Near",
            image=image,
        )
        _badge(Constants.BADGE_RULE_EXERCISE_RUNS, 5, order=2, title="Far")
        _badge(
            Constants.BADGE_RULE_EXERCISE_RUNS,
            1,
            status=Constants.BADGE_STATUS_DRAFT,
            order=0,
            title="Hidden",
        )
        for _ in range(3):
            _run(self.consumer, self.exercise)
        other = _consumer()

        rows = progress_for(self.consumer)
        self.assertEqual([row["title"] for row in rows], ["Near", "Far"])
        self.assertEqual(rows[0]["image"], ImageListSerializer().get_original(image))
        self.assertEqual(rows[0]["progress"], {"current": 2, "target": 2})
        self.assertEqual(rows[1]["progress"], {"current": 3, "target": 5})
        self.assertFalse(rows[0]["earned"])
        self.assertIsNone(rows[0]["awardedAt"])
        self.assertFalse(rows[0]["seen"])

        evaluate_badges(self.consumer, Constants.BADGE_RULE_EXERCISE_RUNS)
        earned = progress_for(self.consumer)[0]
        self.assertTrue(earned["earned"])
        self.assertIsNotNone(earned["awardedAt"])
        self.assertFalse(earned["seen"])
        self.assertEqual(earned["id"], near.id)

        other_rows = progress_for(other)
        self.assertFalse(other_rows[0]["earned"])
        self.assertIsNone(other_rows[0]["awardedAt"])
        self.assertEqual(other_rows[0]["progress"]["current"], 0)

    def test_not_earnable_badge_is_skipped_even_when_the_count_is_met(self):
        soon = _badge(Constants.BADGE_RULE_EXERCISE_RUNS, 1, title="Soon", order=1)
        soon.earnable = False
        soon.cta_label = "Go practice"
        soon.cta_destination = Constants.BADGE_DESTINATION_PRACTICE
        soon.save()
        Badge.objects.create(
            title="No rule",
            description="",
            rule=None,
            threshold=1,
            earnable=False,
            status=Constants.BADGE_STATUS_PUBLISHED,
            order=2,
            group=_practice_group(),
        )
        ready = _badge(Constants.BADGE_RULE_EXERCISE_RUNS, 1, title="Ready", order=3)
        _run(self.consumer, self.exercise)

        self.assertEqual(evaluate_badges(self.consumer, Constants.BADGE_RULE_EXERCISE_RUNS), 1)
        self.assertFalse(BadgeAward.objects.filter(badge=soon).exists())
        self.assertEqual(BadgeAward.objects.filter(consumer=self.consumer).count(), 1)
        self.assertEqual(BadgeAward.objects.get(consumer=self.consumer).badge_id, ready.id)

        rows = {row["id"]: row for row in progress_for(self.consumer)}
        self.assertFalse(rows[soon.id]["earnable"])
        self.assertFalse(rows[soon.id]["earned"])
        self.assertEqual(rows[soon.id]["progress"], {"current": 0, "target": 1})
        self.assertIsNone(rows[soon.id]["cta"])
        self.assertTrue(rows[ready.id]["earnable"])
        self.assertTrue(rows[ready.id]["earned"])
        self.assertEqual(rows[ready.id]["progress"], {"current": 1, "target": 1})


class BadgeHookTests(TestCase):
    def setUp(self):
        self.consumer = _consumer()
        self.exercise = _exercise(1)

    def test_mark_completed_awards_exercise_runs_and_a_crash_does_not_undo_it(self):
        _badge(Constants.BADGE_RULE_EXERCISE_RUNS, 1)
        session = Session.objects.create(
            consumer=self.consumer,
            exercise=self.exercise,
            completed=False,
        )
        with _quiet_close(), self.captureOnCommitCallbacks(execute=True):
            session.mark_completed()
        session.refresh_from_db()
        self.assertTrue(session.completed)
        self.assertEqual(BadgeAward.objects.filter(consumer=self.consumer).count(), 1)
        self.assertIsNone(BadgeAward.objects.get(consumer=self.consumer).seen_at)

        authoring = Session.objects.create(
            consumer=self.consumer,
            exercise=self.exercise,
            completed=False,
            authoring_test=True,
        )
        with self.captureOnCommitCallbacks(execute=True):
            authoring.mark_completed()
        authoring.refresh_from_db()
        self.assertFalse(authoring.completed)
        self.assertEqual(BadgeAward.objects.filter(consumer=self.consumer).count(), 1)

        broken = Session.objects.create(
            consumer=self.consumer,
            exercise=self.exercise,
            completed=False,
        )
        with (
            patch("api.badge.services.evaluate_badges", side_effect=RuntimeError("badge boom")),
            _quiet_close(),
            self.captureOnCommitCallbacks(execute=True),
        ):
            broken.mark_completed()
        broken.refresh_from_db()
        self.assertTrue(broken.completed)
        self.assertIsNotNone(broken.completed_at)

    def test_close_awards_chat_badges_and_a_crash_leaves_the_session_closed(self):
        _badge(Constants.BADGE_RULE_CHAT_SESSIONS, 1)

        def open_chat(text="hello"):
            session = Session.objects.create(consumer=self.consumer, exercise=None)
            if text is not None:
                _speak(session, text)
            return session

        counted = open_chat()
        with _quiet_close(), self.captureOnCommitCallbacks(execute=True):
            close_session(counted, "client")
        counted.refresh_from_db()
        self.assertEqual(counted.close_reason, "client")
        self.assertEqual(BadgeAward.objects.count(), 1)

        empty = open_chat(text=None)
        with self.captureOnCommitCallbacks(execute=True):
            close_session(empty, "inactivity")
        self.assertEqual(BadgeAward.objects.count(), 1)

        risky = open_chat()
        with _quiet_close(), self.captureOnCommitCallbacks(execute=True):
            close_session(risky, "high_risk")
        risky.refresh_from_db()
        self.assertEqual(risky.close_reason, "high_risk")
        self.assertEqual(BadgeAward.objects.count(), 1)

        crashed = open_chat("still here")
        with (
            patch("api.badge.services.evaluate_badges", side_effect=RuntimeError("badge boom")),
            _quiet_close(),
            self.captureOnCommitCallbacks(execute=True),
        ):
            close_session(crashed, "client")
        crashed.refresh_from_db()
        self.assertIsNotNone(crashed.closed_at)
        self.assertEqual(crashed.close_reason, "client")

    def test_submit_check_in_awards_and_a_crash_still_saves_the_scales(self):
        _badge(Constants.BADGE_RULE_CHECK_INS, 1)
        with self.captureOnCommitCallbacks(execute=True):
            payload = submit_check_in(self.consumer, [1, 1, 1, 1, 1], [1, 0, 1, 0, 1])
        self.assertTrue(payload["submitted_today"])
        self.assertEqual(BadgeAward.objects.count(), 1)
        self.assertEqual(count_check_ins(self.consumer), 1)

        other = _consumer()
        _badge(Constants.BADGE_RULE_CHECK_INS, 1, order=2, title="Again")
        with (
            patch("api.badge.services.evaluate_badges", side_effect=RuntimeError("badge boom")),
            self.captureOnCommitCallbacks(execute=True),
        ):
            crashed = submit_check_in(other, [1, 1, 1, 1, 1], [1, 1, 1, 1, 1])
        self.assertEqual(crashed["submitted_on"], payload["submitted_on"])
        self.assertEqual(ScaleSubmission.objects.filter(consumer=other).count(), 2)
        self.assertFalse(BadgeAward.objects.filter(consumer=other).exists())

    def test_mark_completed_awards_an_exercise_streak(self):
        _badge(Constants.BADGE_RULE_EXERCISE_STREAK_DAYS, 1)
        session = Session.objects.create(
            consumer=self.consumer,
            exercise=self.exercise,
            completed=False,
        )
        with _quiet_close(), self.captureOnCommitCallbacks(execute=True):
            session.mark_completed()
        self.assertEqual(
            BadgeAward.objects.filter(badge__rule=Constants.BADGE_RULE_EXERCISE_STREAK_DAYS).count(),
            1,
        )

    def test_submit_check_in_awards_check_in_days(self):
        _badge(Constants.BADGE_RULE_CHECK_IN_DAYS, 1)
        with self.captureOnCommitCallbacks(execute=True):
            submit_check_in(self.consumer, [1, 1, 1, 1, 1], [1, 0, 1, 0, 1])
        self.assertEqual(
            BadgeAward.objects.filter(badge__rule=Constants.BADGE_RULE_CHECK_IN_DAYS).count(),
            1,
        )

    def test_mark_completed_awards_distinct_exercises(self):
        _badge(Constants.BADGE_RULE_DISTINCT_EXERCISES, 1)
        session = Session.objects.create(
            consumer=self.consumer,
            exercise=self.exercise,
            completed=False,
        )
        with _quiet_close(), self.captureOnCommitCallbacks(execute=True):
            session.mark_completed()
        self.assertEqual(
            BadgeAward.objects.filter(badge__rule=Constants.BADGE_RULE_DISTINCT_EXERCISES).count(),
            1,
        )

    def test_mark_completed_awards_a_suggested_run(self):
        _badge(Constants.BADGE_RULE_SUGGESTED_EXERCISE_RUNS, 1)
        chat = Session.objects.create(consumer=self.consumer, exercise=None)
        plain = Session.objects.create(
            consumer=self.consumer,
            exercise=self.exercise,
            completed=False,
        )
        with _quiet_close(), self.captureOnCommitCallbacks(execute=True):
            plain.mark_completed()
        self.assertEqual(
            BadgeAward.objects.filter(badge__rule=Constants.BADGE_RULE_SUGGESTED_EXERCISE_RUNS).count(),
            0,
        )
        linked = Session.objects.create(
            consumer=self.consumer,
            exercise=self.exercise,
            completed=False,
            suggested_by_session=chat,
        )
        with _quiet_close(), self.captureOnCommitCallbacks(execute=True):
            linked.mark_completed()
        self.assertEqual(
            BadgeAward.objects.filter(badge__rule=Constants.BADGE_RULE_SUGGESTED_EXERCISE_RUNS).count(),
            1,
        )


class BadgeBackfillTests(TestCase):
    def setUp(self):
        self.consumer = _consumer()
        self.exercise = _exercise(1)

    def _run_command(self, *args):
        out = StringIO()
        call_command("backfill_badges", *args, stdout=out)
        return out.getvalue()

    def test_dry_run_writes_nothing_and_apply_is_idempotent_and_silent(self):
        badge = _badge(Constants.BADGE_RULE_EXERCISE_RUNS, 1)
        _badge(
            Constants.BADGE_RULE_EXERCISE_RUNS,
            1,
            status=Constants.BADGE_STATUS_DRAFT,
            order=2,
            title="Draft",
        )
        _run(self.consumer, self.exercise)
        already = _consumer()
        _run(already, self.exercise)
        evaluate_badges(already, Constants.BADGE_RULE_EXERCISE_RUNS)
        live = BadgeAward.objects.get(consumer=already)
        self.assertIsNone(live.seen_at)

        dry = self._run_command()
        self.assertIn("candidates 1", dry)
        self.assertIn("awarded 0", dry)
        self.assertNotIn(self.consumer.user.email, dry)
        self.assertNotIn(str(self.consumer.pk), dry)
        self.assertFalse(BadgeAward.objects.filter(consumer=self.consumer).exists())

        applied = self._run_command("--apply")
        award = BadgeAward.objects.get(consumer=self.consumer, badge=badge)
        self.assertEqual(award.seen_at, award.awarded_at)
        self.assertIsNone(BadgeAward.objects.get(consumer=already).seen_at)
        self.assertEqual(BadgeAward.objects.count(), 2)
        self.assertIn("candidates 1", applied)
        self.assertIn("awarded 1", applied)
        self.assertNotIn(self.consumer.user.email, applied)

        second = self._run_command("--apply")
        self.assertIn("candidates 0", second)
        self.assertIn("awarded 0", second)
        self.assertEqual(BadgeAward.objects.count(), 2)
        award.refresh_from_db()
        self.assertEqual(award.seen_at, award.awarded_at)

    def test_backfill_skips_a_not_earnable_badge(self):
        soon = _badge(Constants.BADGE_RULE_EXERCISE_RUNS, 1, title="Soon")
        soon.earnable = False
        soon.save(update_fields=["earnable", "updated_at"])
        Badge.objects.create(
            title="No rule",
            description="",
            rule=None,
            threshold=1,
            earnable=False,
            status=Constants.BADGE_STATUS_PUBLISHED,
            order=2,
            group=_practice_group(),
        )
        _run(self.consumer, self.exercise)

        dry = self._run_command()
        self.assertIn("candidates 0", dry)
        self.assertIn("awarded 0", dry)
        applied = self._run_command("--apply")
        self.assertIn("candidates 0", applied)
        self.assertIn("awarded 0", applied)
        self.assertFalse(BadgeAward.objects.filter(badge=soon).exists())
        self.assertEqual(BadgeAward.objects.count(), 0)

    def test_backfill_uses_the_longest_streak(self):
        badge = _badge(Constants.BADGE_RULE_EXERCISE_STREAK_DAYS, 3, title="Three days")
        now = timezone.now()
        for days_ago in (8, 7, 6):
            _run(self.consumer, self.exercise, completed_at=now - timedelta(days=days_ago))
        _run(self.consumer, self.exercise, completed_at=now)
        self.assertEqual(count_exercise_streak_days(self.consumer), 1)
        self.assertEqual(longest_exercise_streak_days(self.consumer), 3)

        dry = self._run_command()
        self.assertIn("candidates 1", dry)
        self.assertIn("awarded 0", dry)
        self.assertFalse(BadgeAward.objects.filter(badge=badge).exists())

        applied = self._run_command("--apply")
        self.assertIn("candidates 1", applied)
        self.assertIn("awarded 1", applied)
        self.assertEqual(BadgeAward.objects.filter(badge=badge).count(), 1)

        second = self._run_command("--apply")
        self.assertIn("candidates 0", second)
        self.assertIn("awarded 0", second)

    def test_backfill_counts_historic_distinct_exercises(self):
        badge = _badge(Constants.BADGE_RULE_DISTINCT_EXERCISES, 2, title="Two exercises")
        _run(self.consumer, self.exercise)
        _run(self.consumer, self.exercise)
        _run(self.consumer, _exercise(1))

        dry = self._run_command()
        self.assertIn("candidates 1", dry)
        self.assertIn("awarded 0", dry)
        self.assertFalse(BadgeAward.objects.filter(badge=badge).exists())

        applied = self._run_command("--apply")
        self.assertIn("candidates 1", applied)
        self.assertIn("awarded 1", applied)
        self.assertEqual(BadgeAward.objects.filter(badge=badge).count(), 1)

    def test_backfill_awards_a_recorded_milestone(self):
        badge = _badge(
            Constants.BADGE_RULE_MILESTONE,
            1,
            title="Finished the tour",
            milestone_key=Constants.BADGE_MILESTONE_TOUR_FINISHED,
        )
        other_key = _badge(
            Constants.BADGE_RULE_MILESTONE,
            1,
            title="Opened insights",
            order=2,
            milestone_key=Constants.BADGE_MILESTONE_INSIGHTS_OPENED,
        )
        coming = _badge(
            Constants.BADGE_RULE_MILESTONE,
            1,
            title="Coming soon",
            order=3,
            earnable=False,
            milestone_key=Constants.BADGE_MILESTONE_PUSH_ENABLED,
        )
        draft = _badge(
            Constants.BADGE_RULE_MILESTONE,
            1,
            title="Draft tour",
            order=4,
            status=Constants.BADGE_STATUS_DRAFT,
            milestone_key=Constants.BADGE_MILESTONE_TOUR_FINISHED,
        )
        without_row = _consumer()

        empty = self._run_command()
        self.assertIn("candidates 0", empty)
        self.assertIn("awarded 0", empty)

        ConsumerMilestone.objects.create(
            consumer=self.consumer,
            key=Constants.BADGE_MILESTONE_TOUR_FINISHED,
            achieved_at=timezone.now(),
        )
        ConsumerMilestone.objects.create(
            consumer=self.consumer,
            key=Constants.BADGE_MILESTONE_PUSH_ENABLED,
            achieved_at=timezone.now(),
        )

        dry = self._run_command()
        self.assertIn("candidates 1", dry)
        self.assertIn("awarded 0", dry)
        self.assertFalse(BadgeAward.objects.filter(badge=badge).exists())

        applied = self._run_command("--apply")
        self.assertIn("candidates 1", applied)
        self.assertIn("awarded 1", applied)
        self.assertEqual(BadgeAward.objects.filter(badge=badge).count(), 1)
        self.assertFalse(BadgeAward.objects.filter(badge=other_key).exists())
        self.assertFalse(BadgeAward.objects.filter(badge=coming).exists())
        self.assertFalse(BadgeAward.objects.filter(badge=draft).exists())
        self.assertFalse(BadgeAward.objects.filter(consumer=without_row).exists())

        second = self._run_command("--apply")
        self.assertIn("candidates 0", second)
        self.assertIn("awarded 0", second)

    def test_backfill_counts_historic_suggested_runs(self):
        badge = _badge(Constants.BADGE_RULE_SUGGESTED_EXERCISE_RUNS, 1, title="Tried a suggestion")
        chat = Session.objects.create(consumer=self.consumer, exercise=None)
        _run(self.consumer, self.exercise, suggested_by_session=chat)
        _run(self.consumer, self.exercise)

        dry = self._run_command()
        self.assertIn("candidates 1", dry)
        self.assertIn("awarded 0", dry)
        self.assertFalse(BadgeAward.objects.filter(badge=badge).exists())

        applied = self._run_command("--apply")
        self.assertIn("candidates 1", applied)
        self.assertIn("awarded 1", applied)
        self.assertEqual(BadgeAward.objects.filter(badge=badge).count(), 1)


class BadgeSuggestedRunTests(TestCase):
    def setUp(self):
        self.consumer = _consumer()
        self.exercise = _exercise(1)

    def test_suggested_runs_count_linked_completions_and_cap_progress(self):
        chat = Session.objects.create(consumer=self.consumer, exercise=None)
        _run(self.consumer, self.exercise, suggested_by_session=chat)
        _run(self.consumer, self.exercise, suggested_by_session=chat)
        _run(self.consumer, self.exercise)
        _run(self.consumer, self.exercise, suggested_by_session=chat, abandoned=True)
        _run(self.consumer, self.exercise, suggested_by_session=chat, authoring_test=True)
        self.assertEqual(count_suggested_exercise_runs(self.consumer), 2)

        badge = _badge(Constants.BADGE_RULE_SUGGESTED_EXERCISE_RUNS, 1, title="Tried a suggestion")
        row = progress_for(self.consumer)[0]
        self.assertEqual(row["progress"], {"current": 1, "target": 1})
        self.assertFalse(row["earned"])
        self.assertEqual(
            evaluate_badges(self.consumer, Constants.BADGE_RULE_SUGGESTED_EXERCISE_RUNS),
            1,
        )
        self.assertEqual(
            evaluate_badges(self.consumer, Constants.BADGE_RULE_SUGGESTED_EXERCISE_RUNS),
            0,
        )
        self.assertEqual(BadgeAward.objects.filter(badge=badge).count(), 1)
        earned = progress_for(self.consumer)[0]
        self.assertTrue(earned["earned"])
        self.assertEqual(earned["progress"], {"current": 1, "target": 1})


class BadgeMilestoneTests(TestCase):
    def setUp(self):
        self.consumer = _consumer()

    def test_a_milestone_counts_only_for_its_own_key(self):
        tour = _badge(
            Constants.BADGE_RULE_MILESTONE,
            1,
            title="Finished the tour",
            milestone_key=Constants.BADGE_MILESTONE_TOUR_FINISHED,
        )
        insights = _badge(
            Constants.BADGE_RULE_MILESTONE,
            1,
            title="Opened insights",
            order=2,
            milestone_key=Constants.BADGE_MILESTONE_INSIGHTS_OPENED,
        )
        coming = _badge(
            Constants.BADGE_RULE_MILESTONE,
            1,
            title="Coming soon",
            order=3,
            earnable=False,
            milestone_key=Constants.BADGE_MILESTONE_PUSH_ENABLED,
        )
        self.assertEqual(count_milestone(self.consumer, Constants.BADGE_MILESTONE_TOUR_FINISHED), 0)
        before = {row["id"]: row for row in progress_for(self.consumer)}
        self.assertEqual(before[tour.id]["progress"], {"current": 0, "target": 1})
        self.assertFalse(before[tour.id]["earned"])
        self.assertEqual(before[coming.id]["progress"], {"current": 0, "target": 1})
        self.assertFalse(before[coming.id]["earned"])

        ConsumerMilestone.objects.create(
            consumer=self.consumer,
            key=Constants.BADGE_MILESTONE_TOUR_FINISHED,
            achieved_at=timezone.now(),
        )
        ConsumerMilestone.objects.create(
            consumer=self.consumer,
            key=Constants.BADGE_MILESTONE_PUSH_ENABLED,
            achieved_at=timezone.now(),
        )
        self.assertEqual(count_milestone(self.consumer, Constants.BADGE_MILESTONE_TOUR_FINISHED), 1)
        self.assertEqual(count_milestone(self.consumer, Constants.BADGE_MILESTONE_INSIGHTS_OPENED), 0)

        self.assertEqual(evaluate_badges(self.consumer, Constants.BADGE_RULE_MILESTONE), 1)
        self.assertEqual(evaluate_badges(self.consumer, Constants.BADGE_RULE_MILESTONE), 0)
        self.assertEqual(BadgeAward.objects.filter(badge=tour).count(), 1)
        self.assertFalse(BadgeAward.objects.filter(badge=insights).exists())
        self.assertFalse(BadgeAward.objects.filter(badge=coming).exists())

        after = {row["id"]: row for row in progress_for(self.consumer)}
        self.assertTrue(after[tour.id]["earned"])
        self.assertEqual(after[tour.id]["progress"], {"current": 1, "target": 1})
        self.assertFalse(after[insights.id]["earned"])
        self.assertEqual(after[insights.id]["progress"], {"current": 0, "target": 1})
        self.assertFalse(after[coming.id]["earned"])
        self.assertEqual(after[coming.id]["progress"], {"current": 0, "target": 1})


class BadgeGroupSeedTests(TestCase):
    def test_seed_groups_fills_an_empty_table(self):
        import importlib

        from django.apps import apps

        Badge.all_objects.all().hard_delete()
        BadgeGroup.all_objects.all().hard_delete()
        migration = importlib.import_module("api.migrations.0097_badge_groups")
        migration.seed_groups(apps, None)
        seeded = list(BadgeGroup.objects.order_by("order", "id").values_list("title", "order"))
        self.assertEqual(
            seeded,
            [
                ("Getting started", 1),
                ("Practice", 2),
                ("Reflection", 3),
                ("Chatting with Toni", 4),
            ],
        )


class BadgeApiTests(BaseTest):
    def setUp(self):
        super().setUp()
        self.group = _practice_group()

    def endpoint(self):
        return "badges"

    def _post_badge(self, data, token=None):
        return ApiTestCase._post(
            "/badges",
            data,
            access_token=token or self.admin_one_access_token,
        )

    def _body(self, **overrides):
        data = {
            "title": "First finish",
            "description": "",
            "rule": Constants.BADGE_RULE_EXERCISE_RUNS,
            "threshold": 1,
            "group": self.group.id,
        }
        data.update(overrides)
        return data

    def test_writes_are_admin_only_and_use_the_exercises_permission(self):
        denied = self._post_badge(self._body(), token=self.consumer_one_access_token)
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN, denied.json)

        invalid_rule = self._post_badge(self._body(rule="steps"))
        self.assertEqual(invalid_rule.status_code, status.HTTP_400_BAD_REQUEST, invalid_rule.json)
        self.assertIn("rule", invalid_rule.json)

        invalid_threshold = self._post_badge(self._body(threshold=0))
        self.assertEqual(invalid_threshold.status_code, status.HTTP_400_BAD_REQUEST, invalid_threshold.json)
        self.assertIn("threshold", invalid_threshold.json)

        created = self._post_badge(self._body(description="Shown on the shelf"))
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.json)
        self.assertTrue(created.json["id"].startswith("bdg_"))
        self.assertEqual(created.json["status"], Constants.BADGE_STATUS_DRAFT)
        self.assertEqual(created.json["description"], "Shown on the shelf")

        role = Role.objects.create(name="Badge viewer")
        Permissions.objects.create(role=role, exercises=["view"])
        limited = Auth.create_admin(email="badge-viewer@example.com")
        limited.role = role
        limited.save()
        token = Auth.get_access_token(limited.user)
        listed = ApiTestCase._get(
            "/badges",
            query_params_dict={"paginated": "false"},
            access_token=token,
        )
        self.assertEqual(listed.status_code, status.HTTP_200_OK, listed.json)
        blocked = self._post_badge(self._body(title="Nope"), token=token)
        self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN, blocked.json)

        patched = ApiTestCase._patch(
            f"/badges/{created.json['id']}",
            {"status": Constants.BADGE_STATUS_PUBLISHED},
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK, patched.json)
        self.assertEqual(patched.json["status"], Constants.BADGE_STATUS_PUBLISHED)

        consumer_detail = ApiTestCase._get(
            f"/badges/{created.json['id']}",
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(consumer_detail.status_code, status.HTTP_200_OK, consumer_detail.json)
        self.assertNotIn("status", consumer_detail.json)

        draft = self._post_badge(self._body(title="Still drafting"))
        consumer_list = ApiTestCase._get(
            "/badges",
            query_params_dict={"paginated": "false"},
            access_token=self.consumer_one_access_token,
        )
        titles = [row["title"] for row in consumer_list.json]
        self.assertIn("First finish", titles)
        self.assertNotIn("Still drafting", titles)
        hidden = ApiTestCase._get(
            f"/badges/{draft.json['id']}",
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(hidden.status_code, status.HTTP_404_NOT_FOUND)

        consumer_delete = ApiTestCase._delete(
            f"/badges/{draft.json['id']}",
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(consumer_delete.status_code, status.HTTP_403_FORBIDDEN)
        removed = ApiTestCase._delete(
            f"/badges/{draft.json['id']}",
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(removed.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Badge.objects.filter(id=draft.json["id"]).exists())

    def test_display_fields_round_trip_and_cta_is_a_pair(self):
        created = self._post_badge(
            self._body(
                icon="heart",
                cta_label="Turn on reminders",
                cta_destination=Constants.BADGE_DESTINATION_SETTINGS_NOTIFICATIONS,
                status=Constants.BADGE_STATUS_PUBLISHED,
            )
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.json)
        self.assertEqual(created.json["group"], self.group.id)
        self.assertEqual(created.json["icon"], "heart")
        self.assertEqual(created.json["cta_label"], "Turn on reminders")
        self.assertEqual(
            created.json["cta_destination"],
            Constants.BADGE_DESTINATION_SETTINGS_NOTIFICATIONS,
        )

        listed = ApiTestCase._get(
            "/badges",
            query_params_dict={"paginated": "false"},
            access_token=self.admin_one_access_token,
        )
        row = next(item for item in listed.json if item["id"] == created.json["id"])
        self.assertEqual(row["group"], self.group.id)
        self.assertEqual(row["icon"], "heart")

        updated = ApiTestCase._patch(
            f"/badges/{created.json['id']}",
            {
                "icon": "bell",
                "cta_label": "Open chat",
                "cta_destination": Constants.BADGE_DESTINATION_CHAT,
            },
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK, updated.json)
        self.assertEqual(updated.json["group"], self.group.id)
        self.assertEqual(updated.json["icon"], "bell")
        self.assertEqual(updated.json["cta_label"], "Open chat")
        self.assertEqual(updated.json["cta_destination"], Constants.BADGE_DESTINATION_CHAT)

        label_only = self._post_badge(self._body(title="Label only", cta_label="Go"))
        self.assertEqual(label_only.status_code, status.HTTP_400_BAD_REQUEST, label_only.json)
        self.assertIn("both", str(label_only.json["cta_label"]))

        destination_only = self._post_badge(
            self._body(title="Destination only", cta_destination=Constants.BADGE_DESTINATION_CHAT)
        )
        self.assertEqual(destination_only.status_code, status.HTTP_400_BAD_REQUEST, destination_only.json)
        self.assertIn("both", str(destination_only.json["cta_destination"]))

        cleared = ApiTestCase._patch(
            f"/badges/{created.json['id']}",
            {"cta_label": ""},
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(cleared.status_code, status.HTTP_400_BAD_REQUEST, cleared.json)
        self.assertIn("both", str(cleared.json["cta_label"]))

        bad_destination = self._post_badge(
            self._body(
                title="Bad destination",
                cta_label="Go",
                cta_destination="not_a_place",
            )
        )
        self.assertEqual(bad_destination.status_code, status.HTTP_400_BAD_REQUEST, bad_destination.json)
        self.assertIn("cta_destination", bad_destination.json)

        progress = ApiTestCase._get(
            "/progress/badges",
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(progress.status_code, status.HTTP_200_OK, progress.json)
        shown = next(item for item in progress.json if item["id"] == created.json["id"])
        self.assertEqual(
            shown["group"],
            {"id": self.group.id, "title": self.group.title, "order": self.group.order},
        )
        self.assertNotIn("category", shown)
        self.assertEqual(shown["icon"], "bell")
        self.assertEqual(
            shown["cta"],
            {"label": "Open chat", "destination": Constants.BADGE_DESTINATION_CHAT},
        )
        self.assertFalse(shown["earned"])
        for key in ("id", "title", "description", "image", "rule", "threshold", "awardedAt", "seen", "progress"):
            self.assertIn(key, shown)

        exercise = _exercise(1)
        _run(self.consumer_one, exercise)
        evaluate_badges(self.consumer_one, Constants.BADGE_RULE_EXERCISE_RUNS)
        earned = ApiTestCase._get(
            "/progress/badges",
            access_token=self.consumer_one_access_token,
        )
        earned_row = next(item for item in earned.json if item["id"] == created.json["id"])
        self.assertTrue(earned_row["earned"])
        self.assertIsNone(earned_row["cta"])
        self.assertEqual(
            earned_row["group"],
            {"id": self.group.id, "title": self.group.title, "order": self.group.order},
        )
        self.assertEqual(earned_row["icon"], "bell")

    def test_coming_soon_badge_can_omit_its_rule(self):
        body = self._body(
            title="Coming soon",
            earnable=False,
            status=Constants.BADGE_STATUS_PUBLISHED,
            cta_label="Go practice",
            cta_destination=Constants.BADGE_DESTINATION_PRACTICE,
        )
        del body["rule"]
        created = self._post_badge(body)
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.json)
        self.assertFalse(created.json["earnable"])
        self.assertIsNone(created.json["rule"])
        self.assertEqual(created.json["threshold"], 1)

        missing = self._body(title="Needs a rule", earnable=True)
        del missing["rule"]
        rejected = self._post_badge(missing)
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST, rejected.json)
        self.assertIn("rule", str(rejected.json["rule"]).lower())

        listed = ApiTestCase._get(
            "/badges",
            query_params_dict={"paginated": "false"},
            access_token=self.admin_one_access_token,
        )
        row = next(item for item in listed.json if item["id"] == created.json["id"])
        self.assertFalse(row["earnable"])
        self.assertIsNone(row["rule"])

        progress = ApiTestCase._get(
            "/progress/badges",
            access_token=self.consumer_one_access_token,
        )
        shown = next(item for item in progress.json if item["id"] == created.json["id"])
        self.assertFalse(shown["earnable"])
        self.assertFalse(shown["earned"])
        self.assertEqual(shown["progress"], {"current": 0, "target": 1})
        self.assertIsNone(shown["cta"])
        for key in ("id", "title", "description", "image", "rule", "threshold", "awardedAt", "seen"):
            self.assertIn(key, shown)

        exercise = _exercise(1)
        _run(self.consumer_one, exercise)
        self.assertEqual(evaluate_badges(self.consumer_one, Constants.BADGE_RULE_EXERCISE_RUNS), 0)
        self.assertFalse(BadgeAward.objects.filter(badge_id=created.json["id"]).exists())

        still = ApiTestCase._get(
            "/progress/badges",
            access_token=self.consumer_one_access_token,
        )
        still_row = next(item for item in still.json if item["id"] == created.json["id"])
        self.assertFalse(still_row["earned"])
        self.assertEqual(still_row["progress"], {"current": 0, "target": 1})
        self.assertIsNone(still_row["cta"])

        flipped = ApiTestCase._patch(
            f"/badges/{created.json['id']}",
            {"earnable": True},
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(flipped.status_code, status.HTTP_400_BAD_REQUEST, flipped.json)
        self.assertIn("rule", str(flipped.json["rule"]).lower())

    def test_badge_groups(self):
        denied = ApiTestCase._post(
            "/badge-groups",
            {"title": "Sleep", "order": 5},
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN, denied.json)

        created = ApiTestCase._post(
            "/badge-groups",
            {"title": "Sleep", "order": 5},
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.json)
        self.assertTrue(created.json["id"].startswith("bgrp_"))
        self.assertEqual(created.json["title"], "Sleep")
        self.assertEqual(created.json["order"], 5)

        updated = ApiTestCase._patch(
            f"/badge-groups/{created.json['id']}",
            {"title": "Rest", "order": 6},
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK, updated.json)
        self.assertEqual(updated.json["title"], "Rest")
        self.assertEqual(updated.json["order"], 6)

        listed = ApiTestCase._get(
            "/badge-groups",
            query_params_dict={"paginated": "false"},
            access_token=self.admin_one_access_token,
        )
        row = next(item for item in listed.json if item["id"] == created.json["id"])
        self.assertEqual(row["title"], "Rest")
        self.assertEqual(row["order"], 6)

        removed = ApiTestCase._delete(
            f"/badge-groups/{created.json['id']}",
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(removed.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(BadgeGroup.objects.filter(id=created.json["id"]).exists())

        missing = self._body(title="No group")
        del missing["group"]
        rejected = self._post_badge(missing)
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST, rejected.json)
        self.assertIn("group", rejected.json)
        self.assertIn("group", str(rejected.json["group"]).lower())

        unknown = self._post_badge(self._body(title="Unknown group", group="bgrp_missing"))
        self.assertEqual(unknown.status_code, status.HTTP_400_BAD_REQUEST, unknown.json)
        self.assertIn("group", unknown.json)
        self.assertIn("exist", str(unknown.json["group"]).lower())

        shelf = ApiTestCase._post(
            "/badge-groups",
            {"title": "Focus", "order": 8},
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(shelf.status_code, status.HTTP_201_CREATED, shelf.json)
        badge = self._post_badge(
            self._body(
                title="In a group",
                group=shelf.json["id"],
                status=Constants.BADGE_STATUS_PUBLISHED,
            )
        )
        self.assertEqual(badge.status_code, status.HTTP_201_CREATED, badge.json)
        self.assertEqual(badge.json["group"], shelf.json["id"])

        moved = ApiTestCase._patch(
            f"/badges/{badge.json['id']}",
            {"group": self.group.id},
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(moved.status_code, status.HTTP_200_OK, moved.json)
        self.assertEqual(moved.json["group"], self.group.id)
        moved_back = ApiTestCase._patch(
            f"/badges/{badge.json['id']}",
            {"group": shelf.json["id"]},
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(moved_back.status_code, status.HTTP_200_OK, moved_back.json)
        self.assertEqual(moved_back.json["group"], shelf.json["id"])

        progress = ApiTestCase._get(
            "/progress/badges",
            access_token=self.consumer_one_access_token,
        )
        shown = next(item for item in progress.json if item["id"] == badge.json["id"])
        self.assertEqual(
            shown["group"],
            {"id": shelf.json["id"], "title": "Focus", "order": 8},
        )
        self.assertNotIn("category", shown)

        refused = ApiTestCase._delete(
            f"/badge-groups/{shelf.json['id']}",
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(refused.status_code, status.HTTP_400_BAD_REQUEST, refused.json)
        self.assertIn("badge", str(refused.json).lower())
        self.assertTrue(BadgeGroup.objects.filter(id=shelf.json["id"]).exists())
        self.assertTrue(Badge.objects.filter(id=badge.json["id"]).exists())

    def test_progress_and_seen_are_the_signed_in_consumer_only(self):
        image = Image.objects.create(
            created_by=self.admin_one.user,
            original="https://cdn.example/badge.png",
            name="badge.png",
            width=8,
            height=8,
            uploaded=True,
        )
        badge = _badge(
            Constants.BADGE_RULE_EXERCISE_RUNS,
            2,
            title="Two finishes",
            image=image,
        )
        exercise = _exercise(1)
        _run(self.consumer_one, exercise)
        _run(self.consumer_one, exercise)
        _run(self.consumer_one, exercise)
        evaluate_badges(self.consumer_one, Constants.BADGE_RULE_EXERCISE_RUNS)

        admin = ApiTestCase._get("/progress/badges", access_token=self.admin_one_access_token)
        self.assertEqual(admin.status_code, status.HTTP_403_FORBIDDEN)

        own = ApiTestCase._get(
            "/progress/badges",
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(own.status_code, status.HTTP_200_OK, own.json)
        self.assertEqual(len(own.json), 1)
        row = own.json[0]
        self.assertEqual(row["id"], badge.id)
        self.assertEqual(row["image"], ImageListSerializer().get_original(image))
        self.assertTrue(row["earned"])
        self.assertFalse(row["seen"])
        self.assertIsNotNone(row["awardedAt"])
        self.assertEqual(row["progress"], {"current": 2, "target": 2})

        other = Auth.create_consumer()
        other_token = Auth.get_access_token(other.user)
        theirs = ApiTestCase._get("/progress/badges", access_token=other_token)
        self.assertFalse(theirs.json[0]["earned"])
        self.assertIsNone(theirs.json[0]["awardedAt"])
        self.assertEqual(theirs.json[0]["progress"]["current"], 0)

        sneaky = ApiTestCase._post(
            "/progress/badges/seen",
            {"ids": [badge.id]},
            access_token=other_token,
        )
        self.assertEqual(sneaky.status_code, status.HTTP_200_OK, sneaky.json)
        self.assertEqual(sneaky.json["ids"], [])
        self.assertIsNone(BadgeAward.objects.get(consumer=self.consumer_one).seen_at)

        seen = ApiTestCase._post(
            "/progress/badges/seen",
            {"ids": [badge.id, "bdg_missing"]},
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(seen.status_code, status.HTTP_200_OK, seen.json)
        self.assertEqual(seen.json["ids"], [badge.id])
        award = BadgeAward.objects.get(consumer=self.consumer_one)
        first_seen = award.seen_at
        self.assertIsNotNone(first_seen)
        again = ApiTestCase._post(
            "/progress/badges/seen",
            {"ids": [badge.id]},
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(again.json["ids"], [])
        award.refresh_from_db()
        self.assertEqual(award.seen_at, first_seen)

        bad = ApiTestCase._post(
            "/progress/badges/seen",
            {"ids": "bdg_nope"},
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST, bad.json)

    def test_day_rules_are_accepted_and_reflection_finish_awards_a_streak(self):
        created = self._post_badge(self._body(rule=Constants.BADGE_RULE_REFLECTION_STREAK_DAYS, threshold=1))
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.json)
        self.assertEqual(created.json["rule"], Constants.BADGE_RULE_REFLECTION_STREAK_DAYS)

        distinct = self._post_badge(
            self._body(title="Different exercises", rule=Constants.BADGE_RULE_DISTINCT_EXERCISES, threshold=2)
        )
        self.assertEqual(distinct.status_code, status.HTTP_201_CREATED, distinct.json)
        self.assertEqual(distinct.json["rule"], Constants.BADGE_RULE_DISTINCT_EXERCISES)

        suggested = self._post_badge(
            self._body(
                title="Tried a suggestion",
                rule=Constants.BADGE_RULE_SUGGESTED_EXERCISE_RUNS,
                threshold=1,
            )
        )
        self.assertEqual(suggested.status_code, status.HTTP_201_CREATED, suggested.json)
        self.assertEqual(suggested.json["rule"], Constants.BADGE_RULE_SUGGESTED_EXERCISE_RUNS)

        unknown = self._post_badge(self._body(title="Unknown rule", rule="calendar_days"))
        self.assertEqual(unknown.status_code, status.HTTP_400_BAD_REQUEST, unknown.json)
        self.assertIn("rule", unknown.json)

        exercise = _exercise(1)
        exercise.status = Constants.EXERCISE_STATUS_PUBLISHED
        exercise.save(update_fields=["status", "updated_at"])
        run = _run(self.consumer_one, exercise)
        published = ApiTestCase._patch(
            f"/badges/{created.json['id']}",
            {"status": Constants.BADGE_STATUS_PUBLISHED},
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(published.status_code, status.HTTP_200_OK, published.json)
        finished = ApiTestCase._post(
            f"/runs/{run.id}/reflection/finish",
            {},
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(finished.status_code, status.HTTP_200_OK, finished.json)
        self.assertEqual(
            BadgeAward.objects.filter(
                consumer=self.consumer_one,
                badge__rule=Constants.BADGE_RULE_REFLECTION_STREAK_DAYS,
            ).count(),
            1,
        )

    def test_finish_check_in_and_talk_through_award_and_survive_a_badge_crash(self):
        _badge(Constants.BADGE_RULE_REFLECTED_RUNS, 1, title="Reflected", order=1)
        _badge(Constants.BADGE_RULE_CHECK_INS, 1, title="Checked in", order=2)
        exercise = _exercise(1)
        exercise.status = Constants.EXERCISE_STATUS_PUBLISHED
        exercise.save(update_fields=["status", "updated_at"])
        run = _run(self.consumer_one, exercise)

        finished = ApiTestCase._post(
            f"/runs/{run.id}/reflection/finish",
            {},
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(finished.status_code, status.HTTP_200_OK, finished.json)
        run.refresh_from_db()
        self.assertIsNotNone(run.reflected_at)
        self.assertEqual(
            BadgeAward.objects.filter(
                consumer=self.consumer_one,
                badge__rule=Constants.BADGE_RULE_REFLECTED_RUNS,
            ).count(),
            1,
        )

        checked = ApiTestCase._post(
            "/progress/check-ins",
            {"anxiety": [1, 1, 1, 1, 1], "positive_emotion": [1, 1, 1, 1, 1]},
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(checked.status_code, status.HTTP_201_CREATED, checked.json)
        self.assertTrue(
            BadgeAward.objects.filter(
                consumer=self.consumer_one,
                badge__rule=Constants.BADGE_RULE_CHECK_INS,
            ).exists()
        )

        other = Auth.create_consumer()
        token = Auth.get_access_token(other.user)
        other_run = _run(other, exercise)
        with patch("api.badge.services.evaluate_badges", side_effect=RuntimeError("badge boom")):
            crashed_finish = ApiTestCase._post(
                f"/runs/{other_run.id}/reflection/finish",
                {},
                access_token=token,
            )
            crashed_check = ApiTestCase._post(
                "/progress/check-ins",
                {"anxiety": [1, 1, 1, 1, 1], "positive_emotion": [1, 1, 1, 1, 1]},
                access_token=token,
            )
            crashed_chat = ApiTestCase._post(
                "/sessions",
                {"runId": other_run.id},
                access_token=token,
            )
        self.assertEqual(crashed_finish.status_code, status.HTTP_200_OK, crashed_finish.json)
        self.assertEqual(crashed_check.status_code, status.HTTP_201_CREATED, crashed_check.json)
        self.assertEqual(crashed_chat.status_code, status.HTTP_201_CREATED, crashed_chat.json)
        other_run.refresh_from_db()
        self.assertIsNotNone(other_run.reflected_at)
        self.assertEqual(ScaleSubmission.objects.filter(consumer=other).count(), 2)
        self.assertFalse(BadgeAward.objects.filter(consumer=other).exists())

        second = _badge(
            Constants.BADGE_RULE_REFLECTED_RUNS,
            2,
            title="Two reflections",
            order=3,
        )
        talk = _run(self.consumer_one, exercise)
        opened = ApiTestCase._post(
            "/sessions",
            {"runId": talk.id},
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(opened.status_code, status.HTTP_201_CREATED, opened.json)
        talk.refresh_from_db()
        self.assertIsNotNone(talk.reflected_at)
        self.assertTrue(
            BadgeAward.objects.filter(consumer=self.consumer_one, badge=second).exists()
        )

    def test_recording_a_milestone_awards_only_the_signed_in_consumer(self):
        created = self._post_badge(
            self._body(
                title="Finished the tour",
                rule=Constants.BADGE_RULE_MILESTONE,
                threshold=1,
                milestone_key=Constants.BADGE_MILESTONE_TOUR_FINISHED,
                status=Constants.BADGE_STATUS_PUBLISHED,
            )
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.json)
        self.assertEqual(created.json["rule"], Constants.BADGE_RULE_MILESTONE)
        self.assertEqual(created.json["milestone_key"], Constants.BADGE_MILESTONE_TOUR_FINISHED)

        missing = self._post_badge(
            self._body(title="No event", rule=Constants.BADGE_RULE_MILESTONE, threshold=1)
        )
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST, missing.json)
        self.assertIn("milestone", str(missing.json["milestone_key"]).lower())

        extra = self._post_badge(
            self._body(
                title="Not a milestone",
                rule=Constants.BADGE_RULE_EXERCISE_RUNS,
                milestone_key=Constants.BADGE_MILESTONE_TOUR_FINISHED,
            )
        )
        self.assertEqual(extra.status_code, status.HTTP_400_BAD_REQUEST, extra.json)
        self.assertIn("milestone", str(extra.json["milestone_key"]).lower())

        unknown_key = self._post_badge(
            self._body(
                title="Bad event",
                rule=Constants.BADGE_RULE_MILESTONE,
                milestone_key="opened_the_app",
            )
        )
        self.assertEqual(unknown_key.status_code, status.HTTP_400_BAD_REQUEST, unknown_key.json)
        self.assertIn("milestone_key", unknown_key.json)

        anonymous = ApiTestCase._post(
            "/progress/milestones",
            {"key": Constants.BADGE_MILESTONE_TOUR_FINISHED},
        )
        self.assertEqual(anonymous.status_code, status.HTTP_401_UNAUTHORIZED)
        admin = ApiTestCase._post(
            "/progress/milestones",
            {"key": Constants.BADGE_MILESTONE_TOUR_FINISHED},
            access_token=self.admin_one_access_token,
        )
        self.assertEqual(admin.status_code, status.HTTP_403_FORBIDDEN)

        rejected = ApiTestCase._post(
            "/progress/milestones",
            {"key": "opened_the_app"},
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST, rejected.json)
        self.assertFalse(ConsumerMilestone.objects.filter(consumer=self.consumer_one).exists())

        other = Auth.create_consumer()
        recorded = ApiTestCase._post(
            "/progress/milestones",
            {
                "key": Constants.BADGE_MILESTONE_TOUR_FINISHED,
                "consumer": other.pk,
            },
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(recorded.status_code, status.HTTP_200_OK, recorded.json)
        self.assertEqual(recorded.json["key"], Constants.BADGE_MILESTONE_TOUR_FINISHED)
        self.assertTrue(recorded.json["achieved_at"])
        own = ConsumerMilestone.objects.get(consumer=self.consumer_one)
        self.assertEqual(own.key, Constants.BADGE_MILESTONE_TOUR_FINISHED)
        self.assertFalse(ConsumerMilestone.objects.filter(consumer=other).exists())
        self.assertEqual(
            BadgeAward.objects.filter(
                consumer=self.consumer_one,
                badge_id=created.json["id"],
            ).count(),
            1,
        )
        self.assertFalse(BadgeAward.objects.filter(consumer=other).exists())

        again = ApiTestCase._post(
            "/progress/milestones",
            {"key": Constants.BADGE_MILESTONE_TOUR_FINISHED},
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(again.status_code, status.HTTP_200_OK, again.json)
        self.assertEqual(again.json["achieved_at"], recorded.json["achieved_at"])
        self.assertEqual(ConsumerMilestone.objects.filter(consumer=self.consumer_one).count(), 1)
        self.assertEqual(BadgeAward.objects.filter(consumer=self.consumer_one).count(), 1)

        progress = ApiTestCase._get(
            "/progress/badges",
            access_token=self.consumer_one_access_token,
        )
        shown = next(item for item in progress.json if item["id"] == created.json["id"])
        self.assertEqual(shown["progress"], {"current": 1, "target": 1})
        self.assertTrue(shown["earned"])

        with patch("api.badge.services.evaluate_badges", side_effect=RuntimeError("badge boom")):
            crashed = ApiTestCase._post(
                "/progress/milestones",
                {"key": Constants.BADGE_MILESTONE_INSIGHTS_OPENED},
                access_token=self.consumer_one_access_token,
            )
        self.assertEqual(crashed.status_code, status.HTTP_200_OK, crashed.json)
        self.assertTrue(
            ConsumerMilestone.objects.filter(
                consumer=self.consumer_one,
                key=Constants.BADGE_MILESTONE_INSIGHTS_OPENED,
            ).exists()
        )

    def test_repeat_post_awards_an_existing_milestone_once(self):
        created = self._post_badge(
            self._body(
                title="Finished the tour",
                rule=Constants.BADGE_RULE_MILESTONE,
                threshold=1,
                milestone_key=Constants.BADGE_MILESTONE_TOUR_FINISHED,
                status=Constants.BADGE_STATUS_PUBLISHED,
            )
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.json)
        ConsumerMilestone.objects.create(
            consumer=self.consumer_one,
            key=Constants.BADGE_MILESTONE_TOUR_FINISHED,
            achieved_at=timezone.now(),
        )
        self.assertFalse(
            BadgeAward.objects.filter(consumer=self.consumer_one, badge_id=created.json["id"]).exists()
        )

        first = ApiTestCase._post(
            "/progress/milestones",
            {"key": Constants.BADGE_MILESTONE_TOUR_FINISHED},
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(first.status_code, status.HTTP_200_OK, first.json)
        self.assertEqual(first.json["key"], Constants.BADGE_MILESTONE_TOUR_FINISHED)
        self.assertEqual(
            BadgeAward.objects.filter(consumer=self.consumer_one, badge_id=created.json["id"]).count(),
            1,
        )

        second = ApiTestCase._post(
            "/progress/milestones",
            {"key": Constants.BADGE_MILESTONE_TOUR_FINISHED},
            access_token=self.consumer_one_access_token,
        )
        self.assertEqual(second.status_code, status.HTTP_200_OK, second.json)
        self.assertEqual(second.json["achieved_at"], first.json["achieved_at"])
        self.assertEqual(
            BadgeAward.objects.filter(consumer=self.consumer_one, badge_id=created.json["id"]).count(),
            1,
        )
