from django.db import models


class Question(models.Model):
    """One message to guess. The correct label is a human judgement and is
    NEVER sent to the browser before the player answers."""

    class Label(models.TextChoices):
        POSITIVE = "positive", "Positive"
        NEUTRAL = "neutral", "Neutral"
        NEGATIVE = "negative", "Negative"

    class Category(models.TextChoices):
        CLEAR = "clear", "Clear"
        NEUTRAL = "neutral", "Neutral"
        MIXED = "mixed", "Mixed"
        SARCASM = "sarcasm", "Sarcasm"
        SLANG = "slang", "Slang"

    text = models.CharField(max_length=300, unique=True)
    correct_label = models.CharField(max_length=10, choices=Label.choices)
    category = models.CharField(max_length=10, choices=Category.choices)
    difficulty = models.PositiveSmallIntegerField(default=1)
    note = models.CharField(max_length=300)  # the "why", shown after answering
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"[{self.category}] {self.text[:50]}"


class GameSession(models.Model):
    class Mode(models.TextChoices):
        VIBE = "vibe", "Guess the Vibe"
        BEAT_AI = "beat_ai", "Beat the AI"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        FINISHED = "finished", "Finished"
        ABANDONED = "abandoned", "Abandoned"

    player = models.ForeignKey("players.GuestPlayer", on_delete=models.CASCADE, related_name="game_sessions")
    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.VIBE)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    total_rounds = models.PositiveSmallIntegerField(default=10)
    score = models.PositiveIntegerField(default=0)
    correct_count = models.PositiveSmallIntegerField(default=0)
    ai_correct_count = models.PositiveSmallIntegerField(default=0)
    xp_awarded = models.PositiveIntegerField(default=0)
    level_before = models.PositiveSmallIntegerField(null=True, blank=True)
    level_after = models.PositiveSmallIntegerField(null=True, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["player", "status"], name="game_sess_player_status_idx")]

    def __str__(self):
        return f"{self.player.name} · {self.get_mode_display()} · {self.status} · {self.score}"

    @property
    def leveled_up(self):
        return bool(self.level_before and self.level_after and self.level_after > self.level_before)


class Round(models.Model):
    session = models.ForeignKey(GameSession, on_delete=models.CASCADE, related_name="rounds")
    question = models.ForeignKey(Question, on_delete=models.PROTECT, related_name="rounds")
    order = models.PositiveSmallIntegerField()

    guess = models.CharField(max_length=10, null=True, blank=True)  # NULL = not answered yet
    is_correct = models.BooleanField(null=True, blank=True)
    ai_label = models.CharField(max_length=10, blank=True)
    ai_confidence = models.FloatField(null=True, blank=True)
    ai_probs = models.JSONField(null=True, blank=True)
    ai_correct = models.BooleanField(null=True, blank=True)
    points = models.PositiveSmallIntegerField(default=0)
    answered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["order"]
        constraints = [
            models.UniqueConstraint(fields=["session", "order"], name="game_round_unique_order"),
            models.UniqueConstraint(fields=["session", "question"], name="game_round_unique_question"),
        ]

    def __str__(self):
        return f"Round {self.order} of session {self.session_id}"

    @property
    def answered(self):
        return self.guess is not None


class Attempt(models.Model):
    """One sentence a player wrote in Beat the AI.

    intended_label is SELF-REPORTED (not verified truth). The database blocks the
    same sentence (ignoring case/punctuation) from being used twice by one player.
    """

    class Outcome(models.TextChoices):
        AGREED = "agreed", "Agreed"
        CONFUSED = "confused", "Confused"
        FOOLED = "fooled", "Fooled"

    session = models.ForeignKey(GameSession, on_delete=models.CASCADE, related_name="attempts")
    player = models.ForeignKey("players.GuestPlayer", on_delete=models.CASCADE, related_name="attempts")
    order = models.PositiveSmallIntegerField()
    text = models.CharField(max_length=200)
    text_key = models.CharField(max_length=200)
    intended_label = models.CharField(max_length=10, choices=Question.Label.choices)
    ai_label = models.CharField(max_length=10)
    ai_confidence = models.FloatField()
    ai_probs = models.JSONField(null=True, blank=True)
    outcome = models.CharField(max_length=10, choices=Outcome.choices)
    points = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order"]
        constraints = [
            models.UniqueConstraint(fields=["session", "order"], name="game_attempt_unique_order"),
            models.UniqueConstraint(fields=["player", "text_key"], name="game_attempt_unique_text_per_player"),
        ]

    def __str__(self):
        return f"Attempt {self.order} ({self.outcome}) of session {self.session_id}"


class XPTransaction(models.Model):
    """XP ledger. One award per (session, reason): the database itself blocks
    duplicate reward claims."""

    class Reason(models.TextChoices):
        VIBE_SESSION = "vibe_session", "Guess the Vibe game"
        BEAT_AI_SESSION = "beat_ai_session", "Beat the AI match"
        ACHIEVEMENT = "achievement", "Achievement"

    player = models.ForeignKey("players.GuestPlayer", on_delete=models.CASCADE, related_name="xp_transactions")
    session = models.ForeignKey(GameSession, null=True, blank=True, on_delete=models.CASCADE, related_name="xp_transactions")
    amount = models.PositiveIntegerField()
    reason = models.CharField(max_length=30, choices=Reason.choices)
    detail = models.CharField(max_length=40, blank=True, default="")  # e.g. the achievement code
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["session", "reason"], name="game_xp_one_award_per_session_reason"),
        ]

    def __str__(self):
        return f"{self.player.name} +{self.amount} XP ({self.reason})"


class PlayerAchievement(models.Model):
    """Records that a player unlocked an achievement (definitions: game/achievements.py).
    The unique constraint means an achievement can never be claimed or paid twice."""

    player = models.ForeignKey("players.GuestPlayer", on_delete=models.CASCADE, related_name="achievements")
    code = models.CharField(max_length=40)
    session = models.ForeignKey(
        GameSession, null=True, blank=True, on_delete=models.SET_NULL, related_name="unlocked"
    )  # the game that unlocked it
    xp_awarded = models.PositiveSmallIntegerField(default=0)
    unlocked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-unlocked_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["player", "code"], name="game_player_achievement_unique"),
        ]

    def __str__(self):
        return f"{self.player.name}: {self.code}"
