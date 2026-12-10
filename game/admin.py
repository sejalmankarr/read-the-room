from django.contrib import admin

from .models import Attempt, GameSession, PlayerAchievement, Question, Round, XPTransaction


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("short_text", "correct_label", "category", "difficulty", "is_active")
    list_filter = ("correct_label", "category", "difficulty", "is_active")
    search_fields = ("text",)

    @admin.display(description="Text")
    def short_text(self, obj):
        return obj.text[:70]


class RoundInline(admin.TabularInline):
    model = Round
    extra = 0
    can_delete = False
    readonly_fields = ("order", "question", "guess", "is_correct", "ai_label", "ai_confidence", "ai_correct", "points")


class AttemptInline(admin.TabularInline):
    model = Attempt
    extra = 0
    can_delete = False
    readonly_fields = ("order", "text", "intended_label", "ai_label", "ai_confidence", "outcome", "points")


@admin.register(GameSession)
class GameSessionAdmin(admin.ModelAdmin):
    list_display = ("player", "mode", "status", "score", "correct_count", "ai_correct_count", "xp_awarded", "started_at")
    list_filter = ("mode", "status")
    inlines = [RoundInline, AttemptInline]


@admin.register(XPTransaction)
class XPTransactionAdmin(admin.ModelAdmin):
    list_display = ("player", "amount", "reason", "created_at")
    list_filter = ("reason",)


@admin.register(PlayerAchievement)
class PlayerAchievementAdmin(admin.ModelAdmin):
    list_display = ("player", "code", "xp_awarded", "unlocked_at")
    list_filter = ("code",)
