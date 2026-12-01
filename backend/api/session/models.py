from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models

from ..asset.models import Asset
from ..step.models import Step
from ..consumer.models import Consumer
from ..message.models import Message
from ..exercise.models import Exercise

from ..utils import Constants, DateUtils
from ..utils.Fields import CharIDField, EnumField
from ..utils.Models import SmartModel


class Session(SmartModel):
    id = CharIDField(primary_key=True, prefix="ssn_")
    
    consumer = models.ForeignKey(Consumer, related_name='sessions', on_delete=models.CASCADE)
    last_asset = models.ForeignKey(Asset, related_name='sessions_as_last_asset', null=True, on_delete=models.SET_NULL)
    last_message = models.ForeignKey(Message, related_name='sessions_as_last_message', null=True, on_delete=models.SET_NULL)
    exercise = models.ForeignKey(Exercise, related_name='sessions', null=True, on_delete=models.SET_NULL)

    messages_no = models.PositiveIntegerField(default=0)
    consumer_messages_no = models.PositiveIntegerField(default=0)
    agent_messages_no = models.PositiveIntegerField(default=0)

    subject = models.CharField(max_length=255, null=True)

    rating = models.DecimalField(max_digits=3, decimal_places=2, null=True, validators=[MinValueValidator(0), MaxValueValidator(10)])

    rating_reason = models.TextField(null=True)

    risk_level = EnumField(options=Constants.RISK_LEVEL_CHOICES, null=True)

    total_steps_no = models.PositiveIntegerField(null=True)

    completed = models.BooleanField(null=True, default=False)

    # Paused exercise run the user left to start a different attempt.
    # Keep the row and its answers; do not surface it as in_progress.
    abandoned = models.BooleanField(default=False)

    # Admin who started this preview. The session's consumer is the person
    # being tested against, which is a different account.
    authoring_admin = models.ForeignKey(
        "api.Admin",
        related_name="authoring_test_runs",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )

    current_step_no = models.PositiveIntegerField(null=True)

    cached_prompt = models.TextField(null=True)

    usage = models.JSONField(null=True)

    # Pre-Exercise Prompt check-in (V2). During check-in, current_step_no is 0.
    pre_exercise_prompt_summary = models.TextField(null=True, blank=True)
    pre_exercise_completed_at = models.DateTimeField(null=True, blank=True)
    # When the exercise run itself finished (heatmap / Progress activity day).
    completed_at = models.DateTimeField(null=True, blank=True, db_index=True)
    # Set once when the person opens the reflection. Never cleared.
    reflection_started_at = models.DateTimeField(null=True, blank=True)
    # Set once when they finish the reflection or talk it through. Never cleared.
    reflected_at = models.DateTimeField(null=True, blank=True)

    # Stored for the later state machine. Chat flow does not read these yet.
    state = EnumField(options=Constants.SESSION_STATES, default=Constants.SESSION_STATE_GENERAL)
    closed_at = models.DateTimeField(null=True, blank=True)
    form_answers = models.JSONField(default=dict, blank=True)
    prompt_version = models.ForeignKey(
        "api.PromptVersion",
        related_name="sessions",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    live_risk_level = EnumField(
        options=Constants.LIVE_RISK_LEVELS,
        default=Constants.LIVE_RISK_LEVEL_NONE,
    )
    cached_prompt_meta = models.JSONField(null=True, blank=True)
    history_summary = models.TextField(null=True, blank=True)
    pending_knowledge_question = models.ForeignKey(
        "api.KnowledgeQuestion",
        related_name="sessions",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    close_reason = models.CharField(max_length=64, null=True, blank=True)

    # One line plus bullets, written once when a completed exercise run closes.
    run_summary = models.JSONField(null=True, blank=True)

    # Display line for an empty general chat. Not stored as a message.
    opener = models.TextField(null=True, blank=True)

    # General chat opened from a finished exercise. Not an exercise run.
    source_run = models.ForeignKey(
        "self",
        related_name="reflection_chats",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )

    # Exercise run opened from an accepted offer in a general chat.
    # Null for library starts, resumes, and restarts.
    suggested_by_session = models.ForeignKey(
        "self",
        related_name="suggested_runs",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )

    # The shared database already has this NOT NULL column. Session inserts
    # that omit it are rejected, which is what fails POST /sessions.
    authoring_test = models.BooleanField(default=False, db_default=False)

    # Set when the person hides the "pick up where you left off" card.
    # The run stays in progress. A new message clears it.
    # Nullable with a database default so older code can insert a session
    # without naming the column.
    resume_dismissed_at = models.DateTimeField(
        null=True, blank=True, default=None, db_default=None
    )

    class Meta:
        indexes = [
            models.Index(
                fields=["consumer", "created_at"],
                name="session_consumer_created_idx",
            ),
            models.Index(
                fields=["consumer", "exercise", "created_at"],
                name="session_cons_ex_created_idx",
            ),
            models.Index(
                fields=["consumer", "completed", "completed_at"],
                name="session_cons_completed_at_idx",
            ),
        ]

    def __str__(self):
        """Return a human-readable representation of the model instance."""
        return "Session: {}".format(self.id)

    def get_permission_key(self):
        """Return the permission key for role-based access control"""
        return "sessions"

    def in_pre_exercise_phase(self) -> bool:
        """True while the session is in the pre-exercise check-in (before Step 1)."""
        return bool(self.exercise_id) and self.current_step_no == 0

    def had_pre_exercise_checkin(self) -> bool:
        """True if a pre-exercise check-in completed for this session."""
        return self.pre_exercise_completed_at is not None

    def mark_completed(self, when=None):
        """Mark the exercise run finished and stamp completed_at once."""
        from django.utils import timezone

        self.completed = True
        if self.completed_at is None:
            self.completed_at = when or timezone.now()
        # A test run is finished once the session is marked. close_session
        # rates, extracts, and writes the exercise summary.
        if getattr(self, "authoring_test", False):
            return self
        from ..utils.session_close import close_session

        close_session(self, "completed")
        from ..badge.services import schedule_badge_evaluation
        from ..utils.Constants import (
            BADGE_RULE_DISTINCT_EXERCISES,
            BADGE_RULE_EXERCISE_RUNS,
            BADGE_RULE_EXERCISE_STREAK_DAYS,
            BADGE_RULE_SUGGESTED_EXERCISE_RUNS,
        )

        schedule_badge_evaluation(self.consumer_id, BADGE_RULE_EXERCISE_RUNS)
        schedule_badge_evaluation(self.consumer_id, BADGE_RULE_EXERCISE_STREAK_DAYS)
        schedule_badge_evaluation(self.consumer_id, BADGE_RULE_DISTINCT_EXERCISES)
        schedule_badge_evaluation(self.consumer_id, BADGE_RULE_SUGGESTED_EXERCISE_RUNS)
        return self

    @staticmethod
    def get_or_create(
        consumer,
        exercise: Exercise = None,
        force_new: bool = False,
        suggested_by_session=None,
    ):
        from ..participant.models import Participant
        from ..exercise.pre_exercise import should_run_pre_exercise_checkin

        if exercise:
            paused = Session.objects.filter(
                consumer=consumer,
                exercise=exercise,
                completed=False,
                abandoned=False,
                authoring_test=False,
            ).exclude(close_reason=Constants.CLOSE_REASON_HIGH_RISK)
            if force_new:
                paused.update(abandoned=True)
                # Restarting abandons the paused run and opens a fresh one.
                # That fresh run is not a suggestion start.
                suggested_by_session = None
            else:
                existing = paused.order_by("-updated_at", "-created_at").first()
                if existing:
                    return existing
        else:
            start, end = DateUtils.day_bounds()
            session = Session.objects.filter(
                consumer=consumer,
                exercise=None,
                created_at__gte=start,
                created_at__lt=end,
                authoring_test=False,
            ).exclude(
                close_reason=Constants.CLOSE_REASON_HIGH_RISK
            ).order_by("-created_at").first()

            if session and not session.completed:
                return session

        completed = None
        total_steps_no = None
        current_step_no = None
        run_pre_exercise = False

        if exercise:
            completed = False
            total_steps_no = exercise.steps.count() or exercise.steps_no
            run_pre_exercise = should_run_pre_exercise_checkin(consumer, exercise)
            # Cadence: every repeat (incl. same-day second runs after a completed session).
            # Resume of an incomplete paused run is handled above via get_or_create.
            current_step_no = 0 if run_pre_exercise else 1

        create_kwargs = dict(
            consumer=consumer,
            risk_level=None,
            exercise=exercise,
            completed=completed,
            total_steps_no=total_steps_no,
            current_step_no=current_step_no,
        )
        if exercise is not None and suggested_by_session is not None:
            create_kwargs["suggested_by_session"] = suggested_by_session
        from ..utils.SessionStateMachine import initial_state

        create_kwargs["state"] = initial_state(exercise, run_pre_exercise)
        session = Session.objects.create(**create_kwargs)
        from ..grounding.retrieval import stamp_retrieval_enabled

        stamp_retrieval_enabled(session)

        if exercise:
            SessionStep.create(session, exercise)

            from ..question.models import Question
            from cuid import cuid

            questions = list(exercise.questions.all())
            for question in questions:
                question.id = cuid()
                question.exercise = None
                question.session = session
            Question.objects.bulk_create(questions)

        consumer_participant, _ = Participant.create_participants(session=session)

        if exercise:
            from ..utils.AIWorkerClient import request_session_greeting
            request_session_greeting(session)
        else:
            from ..knowledge.followup import maybe_start_onboarding_followup
            maybe_start_onboarding_followup(session)

        return session

    @staticmethod
    def create_general(consumer, *, assign_opener=True, defer_first_message=False):
        """Always create a fresh general chat. Does not reuse today's session.

        ``defer_first_message`` still stores ``session.opener`` for a first
        general chat, and leaves the assistant row for a later call.
        """
        from django.db import transaction

        from ..participant.models import Participant

        with transaction.atomic():
            session = Session.objects.create(
                consumer=consumer,
                risk_level=None,
                exercise=None,
                completed=None,
            )
            from ..grounding.retrieval import stamp_retrieval_enabled

            stamp_retrieval_enabled(session)
            Participant.create_participants(session=session)
            from ..knowledge.followup import maybe_start_onboarding_followup
            maybe_start_onboarding_followup(session)
            if assign_opener:
                _assign_chat_opener(
                    session,
                    consumer,
                    defer_first_message=defer_first_message,
                )
            return session

    @staticmethod
    def get_with_messages(date, consumer, exercise):
        start, end = DateUtils.day_bounds(date)

        sessions = consumer.sessions.filter(created_at__gte=start, created_at__lt=end)

        if exercise:
            sessions = sessions.filter(exercise=exercise)

        session_ids = list(sessions.values_list("id", flat=True))

        if not session_ids:
            return []

        messages = (
            Message.objects
            .filter(session_id__in=session_ids)
            .select_related('sender')
            .order_by('created_at')
        )

        messages_by_session = {session_id: [] for session_id in session_ids}
        for message in messages:
            messages_by_session[message.session_id].append(message)

        return [
            {"session": session_id, "messages": messages_by_session[session_id]}
            for session_id in session_ids
        ]


class SessionStep(SmartModel):
    id = CharIDField(primary_key=True, prefix="ssnstp_")

    step = models.ForeignKey(Step, related_name='session_steps', on_delete=models.CASCADE)
    session = models.ForeignKey(Session, related_name='session_steps', on_delete=models.CASCADE)
    last_asset = models.ForeignKey(Asset, related_name='session_last_asset', null=True, on_delete=models.CASCADE)

    completed = models.BooleanField(default=False)

    completion_label = models.TextField(null=True)
    completion_result = models.TextField(null=True)

    order = models.PositiveIntegerField()

    result_confidence = models.FloatField(null=True, blank=True)
    goal_met_at = models.DateTimeField(null=True, blank=True)

    @staticmethod
    def create(session, exercise):
        if not exercise:
            exercise = session.exercise

        if not exercise:
            return []

        session_steps = []
        for step in exercise.steps.order_by("order"):
            session_steps.append(
                SessionStep(
                    step=step,
                    session=session,
                    order=step.order,
                    completed=False,
                )
            )
        SessionStep.objects.bulk_create(session_steps)


class SessionMetric(SmartModel):
    """Numeric form or knowledge answers for Progress charts. Written later."""

    id = CharIDField(primary_key=True, prefix="smet_")

    consumer = models.ForeignKey(Consumer, related_name="session_metrics", on_delete=models.CASCADE)
    exercise = models.ForeignKey(
        Exercise,
        related_name="session_metrics",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    session = models.ForeignKey(Session, related_name="session_metrics", on_delete=models.CASCADE)

    key = models.CharField(max_length=255)
    value = models.DecimalField(max_digits=12, decimal_places=4)
    source = EnumField(options=Constants.SESSION_METRIC_SOURCES)
    recorded_at = models.DateTimeField()

    class Meta:
        indexes = [
            models.Index(
                fields=["consumer", "key", "recorded_at"],
                name="sessionmetric_cons_key_rec_idx",
            )
        ]


# Stored on the assistant row so a later reader can tell this greeting from a model reply.
FIRST_CHAT_OPENER_REASONING = "first_chat_opener"


def _earlier_general_session(session, consumer) -> bool:
    """A general chat that already has a message counts. An empty shell does not.

    GET /sessions/today creates a general row with no opener and no messages
    just to answer "what is today's chat?". That row must not make the next
    real chat look like a second session.
    """
    return (
        Session.objects.filter(consumer=consumer, exercise__isnull=True)
        .exclude(pk=session.pk)
        .exclude(messages_no=0)
        .exists()
    )


def _assign_chat_opener(session, consumer, *, defer_first_message=False) -> None:
    """Store one rendered opener. An empty list leaves the field null."""
    import random

    from ..setting.models import Setting

    user = getattr(consumer, "user", None)
    first_name = (getattr(user, "first_name", None) or "").strip()
    first_opener = Setting.get_first_chat_opener()
    if first_opener and not _earlier_general_session(session, consumer):
        rendered = _render_chat_opener(first_opener, first_name)
        session.opener = rendered
        if defer_first_message:
            session.save(update_fields=["opener", "updated_at"])
            return
        _persist_first_chat_opener(session, rendered)
        return

    templates = []
    for item in Setting.get_chat_openers():
        if not isinstance(item, str):
            continue
        text = item.strip()
        if text:
            templates.append(text)
    if not templates:
        return

    rendered = [_render_chat_opener(template, first_name) for template in templates]
    choices = rendered
    if len(templates) > 1:
        previous = (
            Session.objects.filter(consumer=consumer)
            .exclude(pk=session.pk)
            .exclude(opener__isnull=True)
            .exclude(opener="")
            .order_by("-created_at", "-id")
            .values_list("opener", flat=True)
            .first()
        )
        if previous:
            remaining = [text for text in rendered if text != previous]
            if remaining:
                choices = remaining
    session.opener = random.choice(choices)
    session.save(update_fields=["opener", "updated_at"])


def _persist_first_chat_opener(session, text: str) -> None:
    """Save Toni's first line as a real assistant message. No model call.

    ``reasoning`` is the marker. Counters count an agent turn only.
    """
    from ..participant.models import Participant

    agent = Participant.objects.filter(session=session, agent__isnull=False).first()
    if agent is None or not (text or "").strip():
        session.save(update_fields=["opener", "updated_at"])
        return

    message = Message.objects.create(
        session=session,
        sender=agent,
        text=text,
        reasoning=FIRST_CHAT_OPENER_REASONING,
    )
    session.last_message = message
    session.messages_no = 1
    session.agent_messages_no = 1
    session.save(
        update_fields=[
            "opener",
            "last_message",
            "messages_no",
            "agent_messages_no",
            "updated_at",
        ]
    )


def insert_deferred_first_message(session):
    """Insert the first-chat assistant line once. Returns ``(message, created)``.

    ``(None, False)`` when this session should not receive one. No model call.
    The caller holds the transaction and the session row lock.
    """
    from ..setting.models import Setting

    if session.exercise_id:
        return None, False
    existing = (
        Message.objects.filter(session=session, reasoning=FIRST_CHAT_OPENER_REASONING)
        .select_related("sender")
        .first()
    )
    if existing is not None:
        return existing, False
    if Message.objects.filter(session=session).exists():
        return None, False
    template = Setting.get_first_chat_opener()
    if not template:
        return None, False
    user = getattr(session.consumer, "user", None)
    first_name = (getattr(user, "first_name", None) or "").strip()
    rendered = _render_chat_opener(template, first_name)
    if not (session.opener or "").strip():
        session.opener = rendered
    _persist_first_chat_opener(session, rendered)
    message = (
        Message.objects.filter(session=session, reasoning=FIRST_CHAT_OPENER_REASONING)
        .select_related("sender")
        .first()
    )
    if message is None:
        return None, False
    return message, True


def _render_chat_opener(template: str, first_name: str) -> str:
    import re

    if first_name:
        return template.replace("{name}", first_name)
    text = template.replace(", {name}", "").replace("{name}", "")
    text = re.sub(r"[ \t]+,", ",", text)
    text = re.sub(r"[ \t]+\.", ".", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()
