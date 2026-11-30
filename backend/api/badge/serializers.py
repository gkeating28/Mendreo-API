from rest_framework import serializers

from .models import Badge

from ..image.serializers import ImageDetailSerializer
from ..utils import Constants
from ..utils.Serializers import (
    CreateModelSerializer,
    EditModelSerializer,
    ListModelSerializer,
)


class BadgeCreateSerializer(CreateModelSerializer):
    rule = serializers.ChoiceField(choices=Constants.BADGE_RULES)
    status = serializers.ChoiceField(
        choices=Constants.BADGE_STATUSES,
        required=False,
        default=Constants.BADGE_STATUS_DRAFT,
    )
    threshold = serializers.IntegerField(min_value=1)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    title = serializers.CharField(max_length=255)

    class Meta:
        model = Badge
        fields = [
            "title",
            "description",
            "image",
            "rule",
            "threshold",
            "status",
            "order",
        ]
        extra_kwargs = {
            "image": {"required": False, "allow_null": True},
            "order": {"required": False},
        }

    def validate(self, attrs):
        if "order" not in attrs:
            last = Badge.objects.order_by("-order").first()
            attrs["order"] = last.order + 1 if last else 1
        attrs["description"] = attrs.get("description") or ""
        return attrs


class BadgeEditSerializer(EditModelSerializer):
    rule = serializers.ChoiceField(choices=Constants.BADGE_RULES, required=False)
    status = serializers.ChoiceField(choices=Constants.BADGE_STATUSES, required=False)
    threshold = serializers.IntegerField(min_value=1, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    title = serializers.CharField(max_length=255, required=False)

    class Meta:
        model = Badge
        fields = [
            "title",
            "description",
            "image",
            "rule",
            "threshold",
            "status",
            "order",
        ]
        extra_kwargs = {
            "image": {"required": False, "allow_null": True},
        }


class BadgeListSerializer(ListModelSerializer):
    image = ImageDetailSerializer(allow_null=True)

    class Meta:
        model = Badge
        fields = [
            "id",
            "title",
            "description",
            "image",
            "rule",
            "threshold",
            "order",
            "created_at",
            "updated_at",
        ]

    @classmethod
    def get_select_related_fields(cls):
        return ["image"]


class BadgeDetailSerializer(BadgeListSerializer):
    pass


class BadgeAdminListSerializer(BadgeListSerializer):
    class Meta(BadgeListSerializer.Meta):
        fields = BadgeListSerializer.Meta.fields + ["status"]


class BadgeAdminDetailSerializer(BadgeAdminListSerializer):
    pass
