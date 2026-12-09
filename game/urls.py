from django.urls import path

from . import views

urlpatterns = [
    path("", views.hub, name="play_hub"),
    path("vibe/start/", views.vibe_start, name="vibe_start"),
    path("vibe/<int:session_id>/", views.vibe_session, name="vibe_session"),
    path("vibe/<int:session_id>/round/<int:order>/", views.vibe_round, name="vibe_round"),
    path("vibe/<int:session_id>/round/<int:order>/answer/", views.vibe_answer, name="vibe_answer"),
    path("vibe/<int:session_id>/results/", views.vibe_results, name="vibe_results"),
    path("beat/start/", views.beat_start, name="beat_start"),
    path("beat/<int:session_id>/", views.beat_session, name="beat_session"),
    path("beat/<int:session_id>/attempt/<int:order>/", views.beat_attempt, name="beat_attempt"),
    path("beat/<int:session_id>/attempt/<int:order>/submit/", views.beat_submit, name="beat_submit"),
    path("beat/<int:session_id>/results/", views.beat_results, name="beat_results"),
]
