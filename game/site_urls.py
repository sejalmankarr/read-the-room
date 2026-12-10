from django.urls import path

from . import site_views

urlpatterns = [
    path("dashboard/", site_views.dashboard, name="dashboard"),
    path("leaderboard/", site_views.leaderboard_page, name="leaderboard"),
    path("achievements/", site_views.achievements_page, name="achievements"),
]
