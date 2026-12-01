from __future__ import unicode_literals

from rest_framework import status
from rest_framework.response import Response

from .models import Badge, BadgeGroup
from .serializers import (
    BadgeAdminDetailSerializer,
    BadgeAdminListSerializer,
    BadgeCreateSerializer,
    BadgeDetailSerializer,
    BadgeEditSerializer,
    BadgeGroupCreateSerializer,
    BadgeGroupDetailSerializer,
    BadgeGroupEditSerializer,
    BadgeGroupListSerializer,
    BadgeListSerializer,
)
from .services import mark_badges_seen, progress_for, record_milestone, schedule_badge_evaluation

from ..utils import Constants
from ..utils.Permissions import IsAdminPermission, IsConsumerPermission
from ..utils.Views import SmartAPIView, SmartDetailAPIView, SmartPaginationAPIView


class ListCreate(SmartPaginationAPIView):
    model = Badge
    list_serializer = BadgeListSerializer
    detail_serializer = BadgeDetailSerializer
    create_serializer = BadgeCreateSerializer

    admin_list_serializer = BadgeAdminListSerializer
    admin_detail_serializer = BadgeAdminDetailSerializer

    permission_classes = [IsAdminPermission | IsConsumerPermission]
    role_permission = True
    allow_disable_pagination = True

    def add_filters(self, query, request):
        query = query.select_related("image")
        if self.is_consumer_request():
            query = query.filter(status=Constants.BADGE_STATUS_PUBLISHED)
        self.paginator.ordering = ["order", "id"]
        return query.order_by("order", "id")

    def has_permission(self, request, method):
        if method == "GET":
            return True
        return self.is_admin_request()


class Detail(SmartDetailAPIView):
    permission_classes = [IsAdminPermission | IsConsumerPermission]
    role_permission = True

    model = Badge
    edit_serializer = BadgeEditSerializer
    detail_serializer = BadgeDetailSerializer

    admin_detail_serializer = BadgeAdminDetailSerializer

    deletable = True

    def add_filters(self, queryset, request):
        queryset = queryset.select_related("image")
        if self.is_consumer_request():
            return queryset.filter(status=Constants.BADGE_STATUS_PUBLISHED)
        return queryset

    def has_permission(self, request, method):
        if method == "GET":
            return True
        return self.is_admin_request()


class GroupListCreate(SmartPaginationAPIView):
    model = BadgeGroup
    list_serializer = BadgeGroupListSerializer
    detail_serializer = BadgeGroupDetailSerializer
    create_serializer = BadgeGroupCreateSerializer

    permission_classes = [IsAdminPermission | IsConsumerPermission]
    role_permission = True
    allow_disable_pagination = True

    def add_filters(self, query, request):
        self.paginator.ordering = ["order", "id"]
        return query.order_by("order", "id")

    def has_permission(self, request, method):
        if method == "GET":
            return True
        return self.is_admin_request()


class GroupDetail(SmartDetailAPIView):
    permission_classes = [IsAdminPermission | IsConsumerPermission]
    role_permission = True

    model = BadgeGroup
    edit_serializer = BadgeGroupEditSerializer
    detail_serializer = BadgeGroupDetailSerializer

    deletable = True

    def has_permission(self, request, method):
        if method == "GET":
            return True
        return self.is_admin_request()

    def handle_delete(self, instance):
        if instance.badges.exists():
            return Response(
                {"detail": "This group still has badges. Move or delete those badges first."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return instance.delete()


class ProgressBadges(SmartAPIView):
    """GET /progress/badges. Published badges and the signed-in consumer's progress."""

    permission_classes = [IsConsumerPermission]

    def has_permission(self, request, method):
        return method == "GET"

    def get(self, request):
        consumer = self.get_consumer_from_request()
        return Response(progress_for(consumer), status=status.HTTP_200_OK)


class ProgressBadgesSeen(SmartAPIView):
    """POST /progress/badges/seen. Body: {"ids": ["bdg_..."]}."""

    permission_classes = [IsConsumerPermission]

    def has_permission(self, request, method):
        return method == "POST"

    def post(self, request):
        raw = None
        if isinstance(request.data, list):
            raw = request.data
        elif isinstance(request.data, dict):
            raw = request.data.get("ids")
        if not isinstance(raw, list) or not all(isinstance(item, str) and item.strip() for item in raw):
            return Response(
                {"ids": "A list of badge ids is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        consumer = self.get_consumer_from_request()
        ids = mark_badges_seen(consumer, [item.strip() for item in raw])
        return Response({"ids": ids}, status=status.HTTP_200_OK)


class ProgressMilestones(SmartAPIView):
    """POST /progress/milestones. Body: {"key": "tour_finished"}.

    Records the milestone for the signed-in consumer. The body cannot name another consumer.
    """

    permission_classes = [IsConsumerPermission]

    def has_permission(self, request, method):
        return method == "POST"

    def post(self, request):
        key = request.data.get("key") if isinstance(request.data, dict) else None
        if key not in Constants.BADGE_MILESTONES:
            return Response(
                {"key": "Unknown milestone."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        consumer = self.get_consumer_from_request()
        milestone, created = record_milestone(consumer, key)
        if created:
            schedule_badge_evaluation(consumer, Constants.BADGE_RULE_MILESTONE)
        return Response(
            {"key": milestone.key, "achieved_at": milestone.achieved_at.isoformat()},
            status=status.HTTP_200_OK,
        )
