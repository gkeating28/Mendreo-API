from django.urls import path

from .views import (
    RunDetail,
    RunList,
    RunReflection,
    RunReflectionFinish,
    RunReflectionStart,
)

urlpatterns = [
    path("", RunList.as_view()),
    path("/<str:id>/reflection/start", RunReflectionStart.as_view()),
    path("/<str:id>/reflection/finish", RunReflectionFinish.as_view()),
    path("/<str:id>/reflections/<str:step_id>", RunReflection.as_view()),
    path("/<str:id>", RunDetail.as_view()),
]
