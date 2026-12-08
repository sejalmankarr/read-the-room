from django.contrib import admin

from .models import GuestPlayer


@admin.register(GuestPlayer)
class GuestPlayerAdmin(admin.ModelAdmin):
    list_display = ("name", "total_xp", "games_played", "highest_score", "created_at", "last_seen_at")
    search_fields = ("name",)
    ordering = ("-total_xp",)
    readonly_fields = ("public_id", "created_at", "last_seen_at")
    exclude = ("token_hash",)  # never show the token hash in admin
