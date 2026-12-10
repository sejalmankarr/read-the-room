from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("play/", include("game.urls")),
    path("analyzer/", include("analyzer.urls")),  # old app, moved from "/" (URL names unchanged)
    path("", include("game.site_urls")),
    path("", include("players.urls")),
]
