from __future__ import unicode_literals

from django.conf import settings
from django.db.models import Count
from django.db.models.functions import TruncDate

from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.response import Response

from .models import Session
from .serializers import SessionDetailSerializer, SessionListSerializer

from ..exercise_summary.models import Exercise, ExerciseSummary

from ..utils import Constants, DateUtils, QueryParams
from ..utils.Permissions import (
    IsConsumerPermission,
    IsAdminPermission,
)
from ..utils.Views import SmartDetailAPIView, SmartAPIView, SmartPaginationAPIView


class List(SmartPaginationAPIView):

    model = Session
    list_serializer = SessionListSerializer
    detail_serializer = SessionDetailSerializer

    permission_classes = [IsAdminPermission | IsConsumerPermission]
    role_permission = True  

    def add_filters(self, queryset, request):
        # Internal AI-state blobs (100s of KB per session) — never serialized
        # for lists, so skip pulling them from the remote database entirely.
        queryset = queryset.defer("cached_prompt").filter(authoring_test=False)

        exercise_id = QueryParams.get_str(request, "exercise_id")
        consumer_id = QueryParams.get_str(request, "consumer_id")
        risk_level = QueryParams.get_str(request, "risk_level")
        min_rating = QueryParams.get_float(request, "min_rating")
        max_rating = QueryParams.get_float(request, "max_rating")
        general = QueryParams.get_bool(request, "general")

        if self.is_consumer_request():
            consumer_id = self.get_consumer_from_request().user_id

        if consumer_id:
            queryset = queryset.filter(consumer_id=consumer_id)

        if exercise_id:
            queryset = queryset.filter(exercise_id=exercise_id)

        if general:
            queryset = queryset.filter(exercise__isnull=True)
            self.paginator.ordering = ["-updated_at", "-id"]
            queryset = queryset.order_by("-updated_at", "-id")
        elif general is False:
            # Library resume dialog: active exercise runs only, most recently updated first.
            queryset = queryset.filter(exercise__isnull=False, abandoned=False).exclude(
                completed=True
            ).exclude(close_reason=Constants.CLOSE_REASON_HIGH_RISK)
            self.paginator.ordering = ["-updated_at", "-id"]
            queryset = queryset.order_by("-updated_at", "-id")

        if risk_level:
            queryset = queryset.filter(risk_level=risk_level)

        live_risk_level = QueryParams.get_str(request, "live_risk_level")
        if live_risk_level:
            queryset = queryset.filter(live_risk_level=live_risk_level)

        if min_rating is not None:
            queryset = queryset.filter(rating__gte=min_rating)

        if max_rating is not None:
            queryset = queryset.filter(rating__lte=max_rating)
        
        return queryset

    def post(self, request):
        if not self.has_permission(request, "POST"):
            return self.get_permission_denied_response(request, "POST")

        consumer = self.get_consumer_from_request()
        run_id = ""
        if isinstance(request.data, dict):
            run_id = str(request.data.get("runId") or "").strip()
        source_run = None
        if run_id:
            from ..run.services import completed_runs_queryset

            source_run = completed_runs_queryset(consumer).filter(id=run_id).first()
            if source_run is None:
                return Response(
                    {"detail": "Not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

        defer_first_message = (
            isinstance(request.data, dict) and request.data.get("defer_first_message") is True
        )
        session = Session.create_general(
            consumer,
            assign_opener=source_run is None,
            defer_first_message=defer_first_message,
        )
        if source_run is not None:
            session.source_run = source_run
            session.save(update_fields=["source_run", "updated_at"])
            from ..run.services import mark_reflected

            mark_reflected(source_run)
            from ..badge.services import schedule_badge_evaluation
            from ..utils.Constants import BADGE_RULE_REFLECTED_RUNS, BADGE_RULE_REFLECTION_STREAK_DAYS

            schedule_badge_evaluation(source_run.consumer_id, BADGE_RULE_REFLECTED_RUNS)
            schedule_badge_evaluation(source_run.consumer_id, BADGE_RULE_REFLECTION_STREAK_DAYS)
        session = SessionDetailSerializer.optimise(
            Session.objects.filter(id=session.id)
        ).first()
        data = SessionDetailSerializer(session).data
        return Response(data, status=status.HTTP_201_CREATED)

    def has_permission(self, request, method):
        if method == "POST":
            return self.is_consumer_request()
        return True


class FirstMessage(SmartAPIView):
    """POST /sessions/<id>/first-message. One saved Toni opener, no model call."""

    permission_classes = [IsConsumerPermission]

    def post(self, request, id):
        from django.db import transaction

        from ..message.serializers import MessageDetailSerializer
        from .models import insert_deferred_first_message

        consumer = self.get_consumer_from_request()
        with transaction.atomic():
            session = (
                Session.objects.select_for_update()
                .filter(id=id, consumer=consumer)
                .first()
            )
            if session is None:
                return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
            message, created = insert_deferred_first_message(session)
        if message is None:
            return Response({}, status=status.HTTP_200_OK)
        data = MessageDetailSerializer(message).data
        code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(data, status=code)

    def has_permission(self, request, method):
        return method == "POST"


class Today(SmartAPIView):

    permission_classes = [IsConsumerPermission]
    
    def get(self, request):
        start, end = DateUtils.day_bounds()
        consumer = self.get_consumer_from_request()
        queryset = Session.objects.filter(
            created_at__gte=start,
            created_at__lt=end,
            consumer=consumer,
            exercise__isnull=True,
            authoring_test=False,
        ).exclude(close_reason=Constants.CLOSE_REASON_HIGH_RISK)
        queryset = SessionDetailSerializer.optimise(queryset)
        session = queryset.first()

        if not session:
            session = Session.get_or_create(consumer=consumer)
            # Re-fetch with optimised joins for the response payload.
            session = SessionDetailSerializer.optimise(
                Session.objects.filter(id=session.id)
            ).first()

        data = SessionDetailSerializer(session).data
        return Response(data=data, status=status.HTTP_200_OK)
    
    def has_permission(self, request, method):
        return method == "GET"


def _accepted_suggestion_session(consumer, session_id, exercise_id):
    """The consumer's own chat, when it accepted an offer for this exercise.

    Anything else returns None. The start still proceeds.
    """
    try:
        if not session_id or not exercise_id:
            return None
        chat = Session.objects.filter(
            id=session_id,
            consumer=consumer,
            exercise__isnull=True,
        ).first()
        if chat is None:
            return None
        offers = (chat.cached_prompt_meta or {}).get("exercise_offers") or []
        if not isinstance(offers, list):
            return None
        for row in offers:
            if (
                isinstance(row, dict)
                and row.get("exercise_id") == exercise_id
                and row.get("outcome") == "accepted"
            ):
                return chat
    except Exception:
        return None
    return None


class Start(SmartAPIView):

    permission_classes = [IsConsumerPermission]

    def get(self, request):
        exercise_id = QueryParams.get_str(request, "exercise_id")
        exercise = None
        if exercise_id:
            exercise = Exercise.objects.get(id=exercise_id)

        consumer = self.get_consumer_from_request()
        force_new = bool(QueryParams.get_bool(request, "restart", False))
        # A bad or unmatched suggestion id never blocks the start.
        # Restart creates a new run, so it can record the suggestion too.
        # get_or_create ignores it when it resumes a run already in progress.
        suggestion = None
        if exercise is not None:
            suggestion = _accepted_suggestion_session(
                consumer,
                QueryParams.get_str(request, "suggestion_session_id"),
                exercise.id,
            )

        session = Session.get_or_create(
            consumer=consumer,
            exercise=exercise,
            force_new=force_new,
            suggested_by_session=suggestion,
        )
        session = SessionDetailSerializer.optimise(
            Session.objects.filter(id=session.id)
        ).first()

        data = SessionDetailSerializer(session).data
        return Response(data=data, status=status.HTTP_200_OK)

    def has_permission(self, request, method):
        if method == "GET":
            return True
        return False


class Detail(SmartDetailAPIView):

    model = Session
    detail_serializer = SessionDetailSerializer

    permission_classes = [IsAdminPermission | IsConsumerPermission]
    role_permission = True 

    def add_filters(self, queryset, request):
        
        if self.is_consumer_request():
            queryset = queryset.filter(consumer=self.get_consumer_from_request())
            
        return queryset


class CompletePreExercise(SmartAPIView):
    """Handoff: complete check-in and enter Step 1 (explicit Start exercise action)."""

    permission_classes = [IsConsumerPermission]
    model = Session

    def post(self, request, id):
        consumer = self.get_consumer_from_request()
        session = get_object_or_404(Session, id=id, consumer=consumer)

        if not session.in_pre_exercise_phase():
            return Response(
                {"detail": "Session is not in the pre-exercise check-in phase"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        summary = request.data.get("summary") if isinstance(request.data, dict) else None
        return _complete_check_in(session, summary)

    def has_permission(self, request, method):
        return method == "POST"


class StartExercise(CompletePreExercise):
    """POST /sessions/<id>/start. Alias of complete-pre-exercise."""


class Ready(SmartAPIView):
    permission_classes = [IsConsumerPermission]

    def post(self, request, id):
        from ..utils import Constants
        from ..utils.SessionStateMachine import confirm_ready

        consumer = self.get_consumer_from_request()
        session = get_object_or_404(Session, id=id, consumer=consumer)
        confirm = bool(request.data.get("confirm")) if isinstance(request.data, dict) else False
        try:
            outcome = confirm_ready(session, confirm)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        if not confirm:
            return _chat_reply_response(outcome)
        return _transition_response(session, outcome, Constants.CHIP_READY_YES)

    def has_permission(self, request, method):
        return method == "POST"


class DismissResume(SmartAPIView):
    """POST /sessions/<id>/dismiss-resume. Hide the resume card only.

    The run stays in progress. updated_at is left alone so library order,
    which sorts on that column, does not change.
    """

    permission_classes = [IsConsumerPermission]

    def post(self, request, id):
        consumer = self.get_consumer_from_request()
        session = get_object_or_404(Session, id=id, consumer=consumer)
        if session.exercise_id is None or session.completed or session.abandoned:
            return Response(
                {"detail": "Resume can only be dismissed for an exercise in progress."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        Session.objects.filter(pk=session.pk).update(resume_dismissed_at=timezone.now())
        session = SessionDetailSerializer.optimise(
            Session.objects.filter(id=session.id)
        ).first()
        return Response(SessionDetailSerializer(session).data, status=status.HTTP_200_OK)

    def has_permission(self, request, method):
        return method == "POST"


class CloseSession(SmartAPIView):
    permission_classes = [IsConsumerPermission]

    def post(self, request, id):
        from ..utils.session_close import close_session

        consumer = self.get_consumer_from_request()
        session = get_object_or_404(Session, id=id, consumer=consumer)
        close_session(session, "client")
        session.refresh_from_db()
        return Response(
            {
                "session_id": session.id,
                "closed_at": session.closed_at,
                "close_reason": session.close_reason,
            }
        )

    def has_permission(self, request, method):
        return method == "POST"


class FormAnswers(SmartAPIView):
    """POST /sessions/<id>/form-answers. Body: { "key", "value" }."""

    permission_classes = [IsConsumerPermission]

    def post(self, request, id):
        from ..question.models import Question
        from ..utils.form_answers import save_form_answer

        consumer = self.get_consumer_from_request()
        session = get_object_or_404(Session, id=id, consumer=consumer)
        body = request.data if isinstance(request.data, dict) else {}
        key = body.get("key")
        value = body.get("value")
        if not isinstance(key, str) or not key.strip():
            return Response({"key": "This field is required."}, status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(value, str):
            return Response({"value": "This field is required."}, status=status.HTTP_400_BAD_REQUEST)
        key = key.strip()
        question = Question.objects.filter(session=session, key=key).first()
        if question is None:
            return Response(
                {"key": "No question with this key on the session."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        save_form_answer(session, key, value)
        session = SessionDetailSerializer.optimise(Session.objects.filter(id=session.id)).first()
        return Response(SessionDetailSerializer(session).data, status=status.HTTP_200_OK)

    def has_permission(self, request, method):
        return method == "POST"


class Finish(SmartAPIView):
    permission_classes = [IsConsumerPermission]

    def post(self, request, id):
        from ..utils import Constants
        from ..utils.SessionStateMachine import finish_exercise

        consumer = self.get_consumer_from_request()
        session = get_object_or_404(Session, id=id, consumer=consumer)
        try:
            outcome = finish_exercise(session)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return _transition_response(session, outcome, Constants.CHIP_FINISH)

    def has_permission(self, request, method):
        return method == "POST"


def _complete_check_in(session, summary):
    from ..exercise.pre_exercise import complete_pre_exercise_checkin
    from ..utils.SessionStateMachine import start_check_in

    try:
        greeting = start_check_in(session, summary=summary)
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    session.refresh_from_db()
    session = SessionDetailSerializer.optimise(
        Session.objects.filter(id=session.id)
    ).first()
    payload = SessionDetailSerializer(session).data
    messages = [greeting] if greeting is not None else []
    payload["messages"] = _message_payloads(messages)
    return Response(payload, status=status.HTTP_200_OK)


def _chat_reply_response(outcome):
    """Same body as POST /messages when the chat model still has to answer."""
    from ..message.serializers import MessageDetailSerializer

    data = dict(MessageDetailSerializer(outcome.message).data)
    data["session_state"] = outcome.session_state
    if outcome.ai_pending:
        data["ai_pending"] = True
    return Response(data, status=status.HTTP_201_CREATED)


def _transition_response(session, outcome, user_text):
    from ..message.models import Message

    session.refresh_from_db()
    user_message = (
        Message.objects.filter(session=session, text=user_text, sender__consumer__isnull=False)
        .order_by("-created_at")
        .first()
    )
    messages = []
    if user_message is not None:
        messages.append(user_message)
    extra = outcome.message
    if extra is not None and (user_message is None or extra.id != user_message.id):
        messages.append(extra)
    return Response(
        {"session_state": outcome.session_state, "messages": _message_payloads(messages)},
        status=status.HTTP_200_OK,
    )


def _message_payloads(messages):
    from ..message.serializers import MessageDetailSerializer

    return MessageDetailSerializer(messages, many=True).data


class Summary(SmartAPIView):
    model = Session
    detail_serializer = SessionDetailSerializer

    permission_classes = [IsConsumerPermission]

    def get(self, request, id):
        consumer = self.get_consumer_from_request()

        session = get_object_or_404(Session, id=id, consumer=consumer, completed=True, exercise__isnull=False)

        exercise_summary = ExerciseSummary.get_or_create(consumer, session.exercise)
        # exercise_summary.update(date=session.created_at)

        time_taken = session.last_message.created_at - session.created_at

        time_taken_in_seconds = time_taken.total_seconds()

        data = {
            "usage": get_usage(session, consumer),
            "observations": exercise_summary.observations,
            "time_taken_in_seconds": time_taken_in_seconds,
            "average_time_taken_in_seconds": session.exercise.average_duration,
            "run_summary": session.run_summary if isinstance(session.run_summary, dict) else None,
        }

        return Response(data=data, status=status.HTTP_200_OK)


def get_usage(session, consumer):
    today = timezone.localdate()

    start_date = today - timedelta(days=9)  # 10 days including today
    range_start, _ = DateUtils.day_bounds(start_date)
    _, range_end = DateUtils.day_bounds(today)

    # Aggregate counts per day (timezone-aware); avoid created_at__date so
    # the (consumer, exercise, created_at) index can be used.
    counts_per_day = (
        Session.objects
        .filter(
            created_at__gte=range_start,
            created_at__lt=range_end,
            consumer=consumer,
            exercise=session.exercise
        )
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(count=Count('id'))
        .order_by('day')
    )

    counts_map = {row['day']: row['count'] for row in counts_per_day}
    days = [start_date + timedelta(days=i) for i in range(10)]
    return [{'date': d.isoformat(), 'count': counts_map.get(d, 0)} for d in days]
