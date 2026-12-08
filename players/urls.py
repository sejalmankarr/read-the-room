from django.urls import path

from . import views

urlpatterns = [
    path("", views.welcome, name="welcome"),
    path("profile/", views.profile, name="profile"),
    path("profile/rename/", views.rename, name="rename"),
    path("profile/reset/", views.reset_progress, name="reset_progress"),
]
