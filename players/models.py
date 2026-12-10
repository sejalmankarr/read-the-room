import uuid

from django.db import models, transaction
from django.utils import timezone

from . import levels


class GuestPlayer(models.Model):
    """A guest player. No login: identified by a private token kept in the
    Django session. Only a hash of that token is stored here.

    public_id is the ONLY id that may appear in URLs / leaderboards.
    """

    public_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    name = models.CharField(max_length=20)

    total_xp = models.PositiveIntegerField(default=0)
    games_played = models.PositiveIntegerField(default=0)
    answers_given = models.PositiveIntegerField(default=0)
    correct_answers = models.PositiveIntegerField(default=0)
    highest_score = models.PositiveIntegerField(default=0)
    daily_streak = models.PositiveIntegerField(default=0)
    last_played_on = models.DateField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=["-total_xp"], name="player_xp_idx")]

    def __str__(self):
        return f"{self.name} (Lv {self.level}, {self.total_xp} XP)"

    # --- derived values (never stored, so they can't get out of sync) ---
    @property
    def level(self):
        return levels.level_for_xp(self.total_xp)

    @property
    def xp_into_level(self):
        return levels.level_progress(self.total_xp)[1]

    @property
    def xp_for_next_level(self):
        return levels.level_progress(self.total_xp)[2]

    @property
    def level_progress_pct(self):
        return levels.level_progress(self.total_xp)[3]

    @property
    def accuracy_pct(self):
        if not self.answers_given:
            return None
        return round(100 * self.correct_answers / self.answers_given)

    @property
    def current_streak(self):
        """The streak as it stands NOW: it only counts if the player last played
        today or yesterday (otherwise the stored daily_streak is stale)."""
        if self.last_played_on is None:
            return 0
        if (timezone.localdate() - self.last_played_on).days <= 1:
            return self.daily_streak
        return 0

    def reset_progress(self):
        """Wipe ALL progress (stats, game history, XP ledger) but keep the player
        and their name. Later steps (achievements...) will clear their data here too."""
        with transaction.atomic():
            self.achievements.all().delete()
            self.game_sessions.all().delete()  # also deletes rounds + their XP entries
            self.xp_transactions.all().delete()
            self.total_xp = 0
            self.games_played = 0
            self.answers_given = 0
            self.correct_answers = 0
            self.highest_score = 0
            self.daily_streak = 0
            self.last_played_on = None
            self.save()
