from rest_framework import serializers

from .models import Badge, BadgeGroup

from ..image.serializers import ImageDetailSerializer
from ..utils import Constants
from ..utils.Serializers import (
    CreateModelSerializer,
    EditModelSerializer,
    ListModelSerializer,
)


_CTA_PAIR_MESSAGE = "Set both the button label and destination, or leave both empty."
_RULE_REQUIRED_MESSAGE = "An earnable badge needs a rule."
_MILESTONE_REQUIRED_MESSAGE = "A milestone badge needs a milestone."
_MILESTONE_FORBIDDEN_MESSAGE = "Only a milestone badge can have a milestone."
_GROUP_REQUIRED_MESSAGE = "A badge needs a group."
_GROUP_UNKNOWN_MESSAGE = "No badge group with this id exists."
_GROUP_ERRORS = {
    "required": _GROUP_REQUIRED_MESSAGE,
    "null": _GROUP_REQUIRED_MESSAGE,
    "does_not_exist": _GROUP_UNKNOWN_MESSAGE,
    "incorrect_type": _GROUP_REQUIRED_MESSAGE,
}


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


def validate_earnable_rule(serializer, attrs):
    """An earnable badge needs a rule. A coming-soon badge may leave it empty."""
    instance = getattr(serializer, "instance", None)
    if "earnable" in attrs:
        earnable = bool(attrs.get("earnable"))
    elif instance is not None:
        earnable = bool(instance.earnable)
    else:
        earnable = True
    if "rule" in attrs:
        rule = attrs.get("rule")
        if _cta_is_blank(rule):
            rule = None
        attrs["rule"] = rule
    elif instance is not None:
        rule = instance.rule
    else:
        rule = None
    if earnable and _cta_is_blank(rule):
        raise serializers.ValidationError({"rule": _RULE_REQUIRED_MESSAGE})
    return attrs


def validate_milestone_key(serializer, attrs):
    """A milestone badge names its event. Every other rule leaves that empty."""
    instance = getattr(serializer, "instance", None)
    if "rule" in attrs:
        rule = attrs.get("rule")
    elif instance is not None:
        rule = instance.rule
    else:
        rule = None
    if "milestone_key" in attrs:
        key = attrs.get("milestone_key")
        if _cta_is_blank(key):
            key = None
        attrs["milestone_key"] = key
    elif instance is not None:
        key = instance.milestone_key
    else:
        key = None
    if rule == Constants.BADGE_RULE_MILESTONE:
        if key not in Constants.BADGE_MILESTONES:
            raise serializers.ValidationError({"milestone_key": _MILESTONE_REQUIRED_MESSAGE})
    elif key:
        raise serializers.ValidationError({"milestone_key": _MILESTONE_FORBIDDEN_MESSAGE})
    return attrs


class BadgeCreateSerializer(CreateModelSerializer):
    rule = serializers.ChoiceField(
        choices=Constants.BADGE_RULES,
        required=False,
        allow_null=True,
        allow_blank=True,
    )
    earnable = serializers.BooleanField(required=False, default=True)
    status = serializers.ChoiceField(
        choices=Constants.BADGE_STATUSES,
        required=False,
        default=Constants.BADGE_STATUS_DRAFT,
    )
    threshold = serializers.IntegerField(min_value=1)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    title = serializers.CharField(max_length=255)
    # Same path as image: the id is resolved to the related object before save.
    group = serializers.PrimaryKeyRelatedField(
        queryset=BadgeGroup.objects.all(),
        error_messages=_GROUP_ERRORS,
    )
    icon = serializers.CharField(required=False, allow_blank=True, default="", max_length=64)
    cta_label = serializers.CharField(required=False, allow_blank=True, default="", max_length=64)
    cta_destination = serializers.ChoiceField(
        choices=Constants.BADGE_DESTINATIONS,
        required=False,
        allow_null=True,
        default=None,
    )
    milestone_key = serializers.ChoiceField(
        choices=Constants.BADGE_MILESTONES,
        required=False,
        allow_null=True,
        allow_blank=True,
    )

    class Meta:
        model = Badge
        fields = [
            "title",
            "description",
            "image",
            "rule",
            "earnable",
            "threshold",
            "status",
            "order",
            "group",
            "icon",
            "cta_label",
            "cta_destination",
            "milestone_key",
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
        attrs = validate_cta_pair(self, attrs)
        attrs = validate_earnable_rule(self, attrs)
        return validate_milestone_key(self, attrs)


class BadgeEditSerializer(EditModelSerializer):
    rule = serializers.ChoiceField(
        choices=Constants.BADGE_RULES,
        required=False,
        allow_null=True,
        allow_blank=True,
    )
    earnable = serializers.BooleanField(required=False)
    status = serializers.ChoiceField(choices=Constants.BADGE_STATUSES, required=False)
    threshold = serializers.IntegerField(min_value=1, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    title = serializers.CharField(max_length=255, required=False)
    group = serializers.PrimaryKeyRelatedField(
        queryset=BadgeGroup.objects.all(),
        required=False,
        error_messages=_GROUP_ERRORS,
    )
    icon = serializers.CharField(required=False, allow_blank=True, max_length=64)
    cta_label = serializers.CharField(required=False, allow_blank=True, max_length=64)
    cta_destination = serializers.ChoiceField(
        choices=Constants.BADGE_DESTINATIONS,
        required=False,
        allow_null=True,
    )
    milestone_key = serializers.ChoiceField(
        choices=Constants.BADGE_MILESTONES,
        required=False,
        allow_null=True,
        allow_blank=True,
    )

    class Meta:
        model = Badge
        fields = [
            "title",
            "description",
            "image",
            "rule",
            "earnable",
            "threshold",
            "status",
            "order",
            "group",
            "icon",
            "cta_label",
            "cta_destination",
            "milestone_key",
        ]
        extra_kwargs = {
            "image": {"required": False, "allow_null": True},
        }

    def validate(self, attrs):
        attrs = validate_cta_pair(self, attrs)
        attrs = validate_earnable_rule(self, attrs)
        return validate_milestone_key(self, attrs)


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
            "earnable",
            "group",
            "icon",
            "cta_label",
            "cta_destination",
            "milestone_key",
        ]


class BadgeGroupCreateSerializer(CreateModelSerializer):
    title = serializers.CharField(max_length=255)
    order = serializers.IntegerField(min_value=0, required=False, default=0)

    class Meta:
        model = BadgeGroup
        fields = ["title", "order"]


class BadgeGroupEditSerializer(EditModelSerializer):
    title = serializers.CharField(max_length=255, required=False)
    order = serializers.IntegerField(min_value=0, required=False)

    class Meta:
        model = BadgeGroup
        fields = ["title", "order"]


class BadgeGroupListSerializer(ListModelSerializer):
    class Meta:
        model = BadgeGroup
        fields = ["id", "title", "order", "created_at", "updated_at"]


class BadgeGroupDetailSerializer(BadgeGroupListSerializer):
    pass


class BadgeAdminDetailSerializer(BadgeAdminListSerializer):
    pass
