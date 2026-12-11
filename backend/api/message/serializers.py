from rest_framework import serializers

from ..asset.serializers import AssetDetailSerializer

from ..exercise.serializers import ExerciseListSerializer

from ..consumer.models import Consumer
from ..message.models import Message
from ..participant.models import Participant
from ..participant.serializers import ParticipantListSerializer

from ..utils import Constants
from ..utils.ExerciseOffer import exercise_session_payload_for_message
from ..utils.Serializers import CreateModelSerializer, ListModelSerializer


class MessageCreateSerializer(CreateModelSerializer):
    
    consumer = serializers.PrimaryKeyRelatedField(queryset=Consumer.objects.all())
    
    class Meta:
        model = Message
        fields = [
            "text",
            "session",
            "consumer"
        ]
    
    def validate(self, attrs):
        session = attrs.get('session')
        consumer = attrs.pop('consumer')
            
        participant = Participant.objects.filter(session=session, consumer=consumer).first()

        if not participant:
            self.raise_validation_error(
                key="consumer",
                error="You are not a participant in this session."
            )

        attrs['sender'] = participant

        if session.close_reason == Constants.CLOSE_REASON_HIGH_RISK:
            raise serializers.ValidationError(
                {
                    "code": Constants.HIGH_RISK_CLOSED_CODE,
                    "session": "This chat is closed.",
                }
            )

        if session.completed:
            self.raise_validation_error(
                key="session",
                error="Not allowed to send messages for past sessions."
            )
            
        return attrs

    def handle_create(self, validated_data):
        # AI response is triggered from the view AFTER the surrounding
        # transaction commits. Calling the Railway worker here (inside
        # @transaction.atomic) means the worker's DB connection cannot see
        # this row yet → get_object_or_404 → 404 → client JSON parse errors.
        return super(MessageCreateSerializer, self).handle_create(validated_data=validated_data)


class MessageListSerializer(ListModelSerializer):
    
    sender = ParticipantListSerializer()
    asset = AssetDetailSerializer()
    exercise = ExerciseListSerializer()

    class Meta:
        model = Message
        fields = [
            "id",
            "session",
            "sender",
            "text",
            "reasoning",
            "suggested_responses",
            "suggested_responses_kind",
            "question_kind",
            "probe_count",
            "resources",
            "completion_label",
            "asset",
            "exercise",
            "exercise_session",
            "usage",
            "step_no",
            "created_at",
            "updated_at",
        ]

    step_no = serializers.IntegerField(read_only=True, allow_null=True)

    exercise_session = serializers.SerializerMethodField()

    def get_exercise_session(self, message):
        return exercise_session_payload_for_message(self, message)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        usage = data.get("usage")
        if isinstance(usage, dict) and "on_step_hold" in usage:
            data["usage"] = {
                key: value for key, value in usage.items() if key != "on_step_hold"
            }
        return data
    
    @classmethod
    def get_select_related_fields(cls):
        return [
            "exercise",
            "session",
            "sender__agent__avatar",
            "sender__consumer__user",
            "asset__file",
            "asset__image",
            "asset__post__file",
            "asset__post__banner",
            "asset__post__thumbnail",
        ]

class MessageDetailSerializer(MessageListSerializer):
    pass
