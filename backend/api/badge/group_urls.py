from django.urls import path

from .views import GroupDetail, GroupListCreate

urlpatterns = [
    path("", GroupListCreate.as_view()),
    path("/<str:id>", GroupDetail.as_view()),
]
