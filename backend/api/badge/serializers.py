from rest_framework import serializers

from .models import Badge

from ..image.serializers import ImageDetailSerializer
from ..utils import Constants
from ..utils.Serializers import (
    CreateModelSerializer,
    EditModelSerializer,
    ListModelSerializer,
)


_CTA_PAIR_MESSAGE = "Set both the button label and destination, or leave both empty."


def _cta_is_blank(value) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    return False


def validate_cta_pair(serializer, attrs):
    """Label and destination are a pair. One without the other is rejected."""
    if "cta_label" not in attrs and "cta_destination" not in attrs:
        return attrs
    instance = getattr(serializer, "instance", None)
    if "cta_label" in attrs:
        label = attrs.get("cta_label")
    else:
        label = getattr(instance, "cta_label", "") if instance is not None else ""
    if "cta_destination" in attrs:
        destination = attrs.get("cta_destination") or None
        attrs["cta_destination"] = destination
    else:
        destination = getattr(instance, "cta_destination", None) if instance is not None else None
    has_label = not _cta_is_blank(label)
    has_destination = not _cta_is_blank(destination)
    if has_label != has_destination:
        raise serializers.ValidationError(
            {
                "cta_label": _CTA_PAIR_MESSAGE,
                "cta_destination": _CTA_PAIR_MESSAGE,
            }
        )
    return attrs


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
    category = serializers.ChoiceField(
        choices=Constants.BADGE_CATEGORIES,
        required=False,
        default=Constants.BADGE_CATEGORY_PRACTICE,
    )
    icon = serializers.CharField(required=False, allow_blank=True, default="", max_length=64)
    cta_label = serializers.CharField(required=False, allow_blank=True, default="", max_length=64)
    cta_destination = serializers.ChoiceField(
        choices=Constants.BADGE_DESTINATIONS,
        required=False,
        allow_null=True,
        default=None,
    )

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
            "category",
            "icon",
            "cta_label",
            "cta_destination",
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
        return validate_cta_pair(self, attrs)


class BadgeEditSerializer(EditModelSerializer):
    rule = serializers.ChoiceField(choices=Constants.BADGE_RULES, required=False)
    status = serializers.ChoiceField(choices=Constants.BADGE_STATUSES, required=False)
    threshold = serializers.IntegerField(min_value=1, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    title = serializers.CharField(max_length=255, required=False)
    category = serializers.ChoiceField(choices=Constants.BADGE_CATEGORIES, required=False)
    icon = serializers.CharField(required=False, allow_blank=True, max_length=64)
    cta_label = serializers.CharField(required=False, allow_blank=True, max_length=64)
    cta_destination = serializers.ChoiceField(
        choices=Constants.BADGE_DESTINATIONS,
        required=False,
        allow_null=True,
    )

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
            "category",
            "icon",
            "cta_label",
            "cta_destination",
        ]
        extra_kwargs = {
            "image": {"required": False, "allow_null": True},
        }

    def validate(self, attrs):
        return validate_cta_pair(self, attrs)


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
        fields = BadgeListSerializer.Meta.fields + [
            "status",
            "category",
            "icon",
            "cta_label",
            "cta_destination",
        ]


class BadgeAdminDetailSerializer(BadgeAdminListSerializer):
    pass
