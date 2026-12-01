"""Progress & Insights services (Slice E)."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Optional

from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Coalesce
from django.db.utils import IntegrityError
from django.utils import timezone
from rest_framework import serializers

from ..knowledge.models import KnowledgeEntry, KnowledgeField, KnowledgeQuestion
from ..session.models import Session
from ..setting.models import Setting
from ..utils import Constants, DateUtils
from .models import ScaleSubmission, UserObservation


class CheckInAlreadySubmitted(Exception):
    """Consumer already has a scale submission for today."""


def parse_date_range(request) -> tuple[date, date]:
    """
    Parse ?from=&to= ISO dates. Default = current calendar week (Mon–Sun)
    in Ireland (Europe/Dublin). Reject inverted ranges and spans > ~12 months.
    """
    from_param = request.query_params.get("from") or request.query_params.get("from_date")
    to_param = request.query_params.get("to") or request.query_params.get("to_date")

    today = DateUtils.progress_calendar_date()
    if from_param or to_param:
        if not from_param or not to_param:
            raise serializers.ValidationError(
                {"detail": "Both 'from' and 'to' query params are required together."}
            )
        try:
            start = DateUtils.parse_date(from_param)
            end = DateUtils.parse_date(to_param)
        except Exception:
            raise serializers.ValidationError(
                {"detail": "Invalid date format. Use YYYY-MM-DD."}
            )
    else:
        # Monday of current week → Sunday
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=6)

    if end < start:
        raise serializers.ValidationError({"detail": "'to' must be on or after 'from'."})

    if (end - start).days > Constants.PROGRESS_MAX_RANGE_DAYS:
        raise serializers.ValidationError(
            {"detail": f"Date range cannot exceed {Constants.PROGRESS_MAX_RANGE_DAYS} days."}
        )

    return start, end


def _daterange(start: date, end: date):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def _range_bounds(start: date, end: date):
    return DateUtils.progress_day_bounds(start, end)


def _mood_slider_questions():
    sliders = list(
        KnowledgeQuestion.objects.filter(
            active=True,
            response_type=Constants.KNOWLEDGE_RESPONSE_TYPE_SLIDER,
        )
        .filter(
            Q(flows__contains=[Constants.KNOWLEDGE_FLOW_RETURN])
            | Q(flows__contains=[Constants.KNOWLEDGE_FLOW_INITIAL])
        )
        .select_related("target_field")
    )
    sliders.sort(
        key=lambda question: (
            question.order_for_flow(Constants.KNOWLEDGE_FLOW_RETURN),
            question.created_at,
        )
    )
    return sliders


def _looks_like_mood_question(question) -> bool:
    field = question.target_field
    key = (getattr(field, "key", None) or "").lower()
    if key == Constants.PROGRESS_MOOD_FIELD_KEY or "mood" in key:
        return True
    prompt = (question.prompt or "").lower()
    return "mood" in prompt or "feeling" in prompt or "how are you" in prompt


def _mood_field():
    sliders = _mood_slider_questions()
    named = KnowledgeField.objects.filter(key=Constants.PROGRESS_MOOD_FIELD_KEY).first()
    if named and any(question.target_field_id == named.id for question in sliders):
        return named
    for question in sliders:
        if _looks_like_mood_question(question) and question.target_field_id:
            return question.target_field
    # Return-flow mood is often the second knowledge question when both are sliders.
    if len(sliders) >= 2 and sliders[1].target_field_id:
        return sliders[1].target_field
    slider = sliders[0] if sliders else None
    return slider.target_field if slider else None


def _stress_field():
    return KnowledgeField.objects.filter(key=Constants.PROGRESS_STRESS_FIELD_KEY).first()


def _parse_slider_value(raw):
    try:
        value = int(raw)
    except (TypeError, ValueError):
        try:
            value = int(float(raw))
        except (TypeError, ValueError):
            return None
    if value < Constants.SLIDER_MIN or value > Constants.SLIDER_MAX:
        return None
    return value


def _slider_value_labels(field) -> list[str]:
    if not field:
        return []
    question = (
        KnowledgeQuestion.objects.filter(
            target_field=field,
            active=True,
            response_type=Constants.KNOWLEDGE_RESPONSE_TYPE_SLIDER,
        )
        .order_by("order", "created_at")
        .first()
    )
    if question and question.value_labels:
        return list(question.value_labels)
    return []


def get_mood_progress(consumer, start: date, end: date) -> dict:
    field = _mood_field()
    labels = _slider_value_labels(field)
    points = []

    if field:
        range_start, range_end = _range_bounds(start, end)
        entries = (
            KnowledgeEntry.objects.filter(
                consumer=consumer,
                field=field,
                created_at__gte=range_start,
                created_at__lt=range_end,
            )
            .order_by("created_at")
        )
        by_day = {}
        for entry in entries:
            day = DateUtils.progress_calendar_date(entry.created_at)
            value = _parse_slider_value(entry.value)
            if value is None:
                continue
            label = ""
            if 0 <= value < len(labels):
                label = labels[value] or ""
            existing = by_day.get(day)
            # A later empty/zero write (wrong field, default slider) must not
            # wipe a real Toni check-in from the same calendar day.
            if existing and value == 0 and existing["value"] > 0:
                continue
            by_day[day] = {
                "date": day.isoformat(),
                "value": value,
                "value_scaled": value * 10,
                "label": label,
            }
        points = [by_day[d] for d in sorted(by_day.keys())]

    check_in_days = sorted(_check_in_days(consumer, start, end))
    check_in_count = len(check_in_days)
    sparse = check_in_count < 2
    empty = check_in_count == 0

    summary = None
    if check_in_count > 0:
        average = None
        delta = None
        if points:
            values = [p["value"] for p in points]
            average = round(sum(values) / len(values), 2)
            period_days = (end - start).days + 1
            prev_end = start - timedelta(days=1)
            prev_start = prev_end - timedelta(days=period_days - 1)
            prev_points = _mood_points_only(consumer, field, prev_start, prev_end, labels)
            if prev_points:
                prev_avg = sum(p["value"] for p in prev_points) / len(prev_points)
                delta = round(average - prev_avg, 2)
        summary = {
            "average": average,
            "delta": delta,
            "check_in_count": check_in_count,
        }

    return {
        "from": start.isoformat(),
        "to": end.isoformat(),
        "points": points,
        "summary": summary,
        "check_in_dates": [day.isoformat() for day in check_in_days],
        "empty": empty,
        "sparse": sparse,
        "return_onboarding_cta": sparse,
    }


def _mood_points_only(consumer, field, start, end, labels):
    if not field:
        return []
    range_start, range_end = _range_bounds(start, end)
    entries = (
        KnowledgeEntry.objects.filter(
            consumer=consumer,
            field=field,
            created_at__gte=range_start,
            created_at__lt=range_end,
        )
        .order_by("created_at")
    )
    by_day = {}
    for entry in entries:
        day = DateUtils.progress_calendar_date(entry.created_at)
        value = _parse_slider_value(entry.value)
        if value is None:
            continue
        label = ""
        if 0 <= value < len(labels):
            label = labels[value] or ""
        by_day[day] = {"date": day.isoformat(), "value": value, "label": label}
    return [by_day[d] for d in sorted(by_day.keys())]


def _minutes_from_stamps(stamps, *, created_at, completed_at, updated_at) -> int:
    """
    Minutes the person was actively in the exercise.

    Count gaps between the user's own messages only. Agent replies and
    idle pauses longer than PROGRESS_ACTIVITY_IDLE_GAP_MINUTES do not
    count. Never use exercise.average_duration.
    """
    max_idle = Constants.PROGRESS_ACTIVITY_IDLE_GAP_MINUTES * 60
    total = 0.0
    prev = None
    for ts in stamps:
        if prev is not None:
            gap = (ts - prev).total_seconds()
            if 0 < gap <= max_idle:
                total += gap
        prev = ts

    if total <= 0:
        start = created_at
        end = completed_at or updated_at
        if start and end:
            seconds = (end - start).total_seconds()
            if 0 < seconds <= max_idle:
                total = seconds
        if total <= 0:
            return 1

    actual = max(1, round(total / 60))
    return min(actual, Constants.PROGRESS_ACTIVITY_MAX_MINUTES)


def _activity_in_range(range_start, range_end):
    """Same rows as Coalesce(completed_at, updated_at, created_at) in range.

    The completed_at branch can use (consumer, completed, completed_at).
    """
    return (
        Q(completed_at__gte=range_start, completed_at__lt=range_end)
        | Q(
            completed_at__isnull=True,
            updated_at__gte=range_start,
            updated_at__lt=range_end,
        )
        | Q(
            completed_at__isnull=True,
            updated_at__isnull=True,
            created_at__gte=range_start,
            created_at__lt=range_end,
        )
    )


def _user_stamps_by_session(session_ids) -> dict:
    """User-message timestamps only. Does not load message bodies or senders."""
    from ..message.models import Message

    grouped = defaultdict(list)
    if not session_ids:
        return grouped
    rows = (
        Message.objects.filter(
            session_id__in=session_ids,
            sender__consumer_id__isnull=False,
        )
        .order_by("created_at")
        .values_list("session_id", "created_at")
    )
    for session_id, created_at in rows:
        if created_at:
            grouped[session_id].append(created_at)
    return grouped


def get_exercises_progress(consumer, start: date, end: date) -> dict:
    range_start, range_end = _range_bounds(start, end)
    sessions = list(
        Session.objects.filter(
            consumer=consumer,
            completed=True,
            exercise__isnull=False,
            authoring_test=False,
        )
        .filter(_activity_in_range(range_start, range_end))
        .annotate(
            activity_at=Coalesce("completed_at", "updated_at", "created_at"),
        )
        .select_related("exercise")
        .order_by("activity_at")
    )
    stamps_by_session = _user_stamps_by_session([session.id for session in sessions])

    completed_days = set()
    minutes_by_day: dict[date, int] = {}
    by_exercise = {}
    total = 0
    for session in sessions:
        total += 1
        when = session.activity_at
        day = DateUtils.progress_calendar_date(when)
        completed_days.add(day)
        minutes_by_day[day] = minutes_by_day.get(day, 0) + _minutes_from_stamps(
            stamps_by_session.get(session.id, []),
            created_at=session.created_at,
            completed_at=session.completed_at,
            updated_at=session.updated_at,
        )
        exercise = session.exercise
        row = by_exercise.get(exercise.id)
        if not row:
            row = {
                "exercise_id": exercise.id,
                "title": exercise.title,
                "icon": exercise.icon,
                "icon_svg": exercise.icon_svg,
                "icon_background_color": exercise.icon_background_color,
                "completions": 0,
                "last_completed_at": when,
            }
            by_exercise[exercise.id] = row
        row["completions"] += 1
        if when > row["last_completed_at"]:
            row["last_completed_at"] = when

    breakdown = sorted(
        by_exercise.values(),
        key=lambda r: (-r["completions"], r["title"]),
    )
    for row in breakdown:
        row["last_completed_at"] = row["last_completed_at"].isoformat()

    heatmap = [
        {
            "date": d.isoformat(),
            "completed": d in completed_days,
            "minutes": minutes_by_day.get(d, 0),
        }
        for d in _daterange(start, end)
    ]

    return {
        "from": start.isoformat(),
        "to": end.isoformat(),
        "total_completions": total,
        "heatmap": heatmap,
        "breakdown": breakdown,
        "empty": total == 0,
    }


def get_patterns_progress(consumer, start: date, end: date) -> dict:
    enabled = Setting.get_observations_enabled()
    observation = None
    if enabled:
        latest = UserObservation.latest_for(consumer)
        if latest:
            observation = {
                "id": latest.id,
                "text": latest.text,
                "topic_tag": latest.topic_tag,
                "generated_at": latest.generated_at.isoformat(),
                "dismissed_at": latest.dismissed_at.isoformat() if latest.dismissed_at else None,
                "chat_seed": f"I'd like to talk about this: {latest.text}",
            }

    stress_points = _aggregate_stress_points(consumer, start, end)
    return {
        "from": start.isoformat(),
        "to": end.isoformat(),
        "observations_enabled": enabled,
        "observation": observation,
        "stress_points": stress_points,
    }


def _aggregate_stress_points(consumer, start: date, end: date) -> list[dict]:
    field = _stress_field()
    if not field:
        return []

    range_start, range_end = _range_bounds(start, end)
    entries = KnowledgeEntry.objects.filter(
        consumer=consumer,
        field=field,
        created_at__gte=range_start,
        created_at__lt=range_end,
    ).order_by("-created_at")

    counts = defaultdict(int)
    recent_dates = defaultdict(list)
    for entry in entries:
        day = DateUtils.progress_calendar_date(entry.created_at).isoformat()
        for part in [p.strip() for p in (entry.value or "").split(",") if p.strip()]:
            counts[part] += 1
            if day not in recent_dates[part]:
                recent_dates[part].append(day)

    rows = [
        {
            "category": category,
            "count": count,
            "recent_dates": recent_dates[category][:5],
        }
        for category, count in counts.items()
        if count > 0
    ]
    rows.sort(key=lambda r: (-r["count"], r["category"]))
    return rows


def get_streaks(consumer) -> dict:
    return {
        "check_in": _streak_stats(_check_in_days(consumer)),
        "exercise": _streak_stats(_activity_days_exercise(consumer)),
        "copy": Constants.PROGRESS_STREAK_COPY,
    }


def _check_in_days(consumer, start: Optional[date] = None, end: Optional[date] = None) -> set[date]:
    """Days the consumer completed a Toni/onboarding check-in (any knowledge answer)."""
    qs = KnowledgeEntry.objects.filter(consumer=consumer).exclude(
        source__in=[
            Constants.KNOWLEDGE_ENTRY_SOURCE_ADMIN,
            Constants.KNOWLEDGE_ENTRY_SOURCE_AI,
        ]
    )
    if start is not None and end is not None:
        range_start, range_end = _range_bounds(start, end)
        qs = qs.filter(created_at__gte=range_start, created_at__lt=range_end)
    days = set()
    for created_at in qs.values_list("created_at", flat=True):
        days.add(DateUtils.progress_calendar_date(created_at))
    return days


def _activity_days_mood(consumer) -> set[date]:
    return _check_in_days(consumer)


def _activity_days_exercise(consumer) -> set[date]:
    days = set()
    for completed_at, updated_at, created_at in Session.objects.filter(
        consumer=consumer,
        completed=True,
        exercise__isnull=False,
        authoring_test=False,
    ).values_list("completed_at", "updated_at", "created_at"):
        days.add(DateUtils.progress_calendar_date(completed_at or updated_at or created_at))
    return days


def _streak_stats(days: set[date]) -> dict:
    if not days:
        return {"current": 0, "best": 0}

    sorted_days = sorted(days)
    best = 1
    run = 1
    for i in range(1, len(sorted_days)):
        if sorted_days[i] == sorted_days[i - 1] + timedelta(days=1):
            run += 1
            best = max(best, run)
        else:
            run = 1

    today = DateUtils.progress_calendar_date()
    current = 0
    cursor = today
    # Allow streak to still count if last activity was yesterday (day not over)
    # Spec: breaks at midnight if no activity that day — current streak ends
    # if today has no activity yet? Spec says consecutive days with activity.
    # Current = count back from today if today active, else from yesterday.
    if today not in days:
        cursor = today - timedelta(days=1)
    while cursor in days:
        current += 1
        cursor -= timedelta(days=1)

    return {"current": current, "best": max(best, current)}


# --- Observation generation ---


class ObservationResult:
    def __init__(self, text: str, topic_tag: str):
        self.text = text
        self.topic_tag = topic_tag


def should_generate_observation(consumer) -> bool:
    if not Setting.get_observations_enabled():
        return False
    latest = UserObservation.latest_for(consumer)
    if not latest:
        return True
    return timezone.now() - latest.generated_at >= timedelta(hours=24)


def generate_observation_for_consumer(consumer) -> Optional[UserObservation]:
    """
    Generate at most one observation per 24h. On failure, retain prior row.
    """
    if not should_generate_observation(consumer):
        return UserObservation.latest_for(consumer)

    try:
        result = _run_observation_ai(consumer)
        if not result or not (result.text or "").strip():
            return UserObservation.latest_for(consumer)

        max_words = Setting.get_observations_max_length()
        text = _trim_words(result.text.strip(), max_words)
        return UserObservation.objects.create(
            consumer=consumer,
            text=text,
            topic_tag=(result.topic_tag or "").strip()[:255],
            generated_at=timezone.now(),
        )
    except Exception:
        return UserObservation.latest_for(consumer)


def _trim_words(text: str, max_words: int) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text
    return " ".join(words[:max_words])


def _run_observation_ai(consumer) -> ObservationResult:
    from pydantic import BaseModel, Field
    from ..utils.AI import AI
    from ..knowledge.services import get_current_knowledge_summary

    from ..utils.prompt_blocks import ensure_prompt_versions

    knowledge = get_current_knowledge_summary(consumer, include_sensitive=True)
    transcript = _recent_transcript_excerpt(consumer, days=7)
    prompts = ensure_prompt_versions()
    instruction = prompts[Constants.PROMPT_KEY_OBSERVATIONS_INSTRUCTION].body
    tone = prompts[Constants.PROMPT_KEY_OBSERVATIONS_TONE_GUIDE].body
    max_words = Setting.get_observations_max_length()

    class Schema(BaseModel):
        text: str = Field(description="Second-person observation paragraph")
        topic_tag: str = Field(description="Short topic tag, e.g. work anxiety")

    from ..utils.user_grounding import USER_FACT_RULE, keep_grounded_prose

    prompt = (
        f"{instruction}\n\n"
        f"{USER_FACT_RULE}\n\n"
        f"Tone guide: {tone}\n"
        f"Max length: about {max_words} words.\n\n"
        f"<KNOWLEDGE>\n{knowledge}\n</KNOWLEDGE>\n\n"
        f"<RECENT_TRANSCRIPTS>\n{transcript}\n</RECENT_TRANSCRIPTS>\n"
    )
    data = AI.ask(prompt, Schema, temperature=0.4)
    text = keep_grounded_prose(data.get("text", ""), _recent_user_text(consumer))
    return ObservationResult(
        text=text,
        topic_tag=data.get("topic_tag", "") if text else "",
    )


def _recent_user_text(consumer, days: int = 7) -> str:
    from ..message.models import Message

    start = timezone.now() - timedelta(days=days)
    texts = (
        Message.objects.filter(
            session__consumer=consumer,
            session__authoring_test=False,
            sender__consumer__isnull=False,
            created_at__gte=start,
        )
        .order_by("created_at")
        .values_list("text", flat=True)[:200]
    )
    return "\n".join(text for text in texts if text)


def _recent_transcript_excerpt(consumer, days: int = 7) -> str:
    from ..message.models import Message

    start = timezone.now() - timedelta(days=days)
    messages = (
        Message.objects.filter(
            session__consumer=consumer,
            session__authoring_test=False,
            created_at__gte=start,
        )
        .select_related("sender", "session")
        .order_by("created_at")[:200]
    )
    lines = []
    for message in messages:
        who = "User" if message.sender and message.sender.consumer_id else "Assistant"
        text = (message.text or "")[:280]
        lines.append(f"{who}: {text}")
    return "\n".join(lines) if lines else "(no recent messages)"


# --- Psychological scale check-ins ---


def _today_scale_types(consumer, day: date) -> set[str]:
    return set(
        ScaleSubmission.objects.filter(consumer=consumer, submitted_on=day).values_list(
            "scale_type", flat=True
        )
    )


def has_submitted_check_in_today(consumer, day: Optional[date] = None) -> bool:
    day = day or DateUtils.progress_calendar_date()
    types = _today_scale_types(consumer, day)
    return (
        Constants.SCALE_TYPE_ANXIETY in types
        and Constants.SCALE_TYPE_POSITIVE_EMOTION in types
    )


def get_check_in_progress(consumer, start: date, end: date) -> dict:
    rows = ScaleSubmission.objects.filter(
        consumer=consumer,
        submitted_on__gte=start,
        submitted_on__lte=end,
    ).order_by("submitted_on", "scale_type")

    anxiety = []
    positive_emotion = []
    for row in rows:
        point = {"date": row.submitted_on.isoformat(), "score": row.total_score}
        if row.scale_type == Constants.SCALE_TYPE_ANXIETY:
            anxiety.append(point)
        elif row.scale_type == Constants.SCALE_TYPE_POSITIVE_EMOTION:
            positive_emotion.append(point)

    return {
        "from": start.isoformat(),
        "to": end.isoformat(),
        "submitted_today": has_submitted_check_in_today(consumer),
        "anxiety": anxiety,
        "positive_emotion": positive_emotion,
    }


def _submission_payload(row: ScaleSubmission) -> dict:
    return {"id": row.id, "score": row.total_score}


def submit_check_in(consumer, anxiety_answers, positive_emotion_answers) -> dict:
    """
    Persist both scales for Ireland-today. Raises CheckInAlreadySubmitted if
    either scale already exists for this consumer today.
    """
    today = DateUtils.progress_calendar_date()
    anxiety_score = sum(anxiety_answers)
    positive_score = sum(positive_emotion_answers)

    if _today_scale_types(consumer, today):
        raise CheckInAlreadySubmitted()

    try:
        with transaction.atomic():
            anxiety = ScaleSubmission.objects.create(
                consumer=consumer,
                scale_type=Constants.SCALE_TYPE_ANXIETY,
                total_score=anxiety_score,
                submitted_on=today,
            )
            positive = ScaleSubmission.objects.create(
                consumer=consumer,
                scale_type=Constants.SCALE_TYPE_POSITIVE_EMOTION,
                total_score=positive_score,
                submitted_on=today,
            )
    except IntegrityError as exc:
        raise CheckInAlreadySubmitted() from exc

    from ..badge.services import schedule_badge_evaluation
    from ..utils.Constants import BADGE_RULE_CHECK_INS, BADGE_RULE_CHECK_IN_DAYS

    schedule_badge_evaluation(consumer, BADGE_RULE_CHECK_INS)
    schedule_badge_evaluation(consumer, BADGE_RULE_CHECK_IN_DAYS)

    return {
        "submitted_on": today.isoformat(),
        "submitted_today": True,
        "anxiety": _submission_payload(anxiety),
        "positive_emotion": _submission_payload(positive),
    }
