from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("users/<int:pk>/edit/", views.user_edit, name="user_edit"),
]
