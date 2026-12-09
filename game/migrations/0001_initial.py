import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("players", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Question",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("text", models.CharField(max_length=300, unique=True)),
                ("correct_label", models.CharField(choices=[("positive", "Positive"), ("neutral", "Neutral"), ("negative", "Negative")], max_length=10)),
                ("category", models.CharField(choices=[("clear", "Clear"), ("neutral", "Neutral"), ("mixed", "Mixed"), ("sarcasm", "Sarcasm"), ("slang", "Slang")], max_length=10)),
                ("difficulty", models.PositiveSmallIntegerField(default=1)),
                ("note", models.CharField(max_length=300)),
                ("is_active", models.BooleanField(default=True)),
            ],
        ),
        migrations.CreateModel(
            name="GameSession",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("mode", models.CharField(choices=[("vibe", "Guess the Vibe")], default="vibe", max_length=10)),
                ("status", models.CharField(choices=[("active", "Active"), ("finished", "Finished"), ("abandoned", "Abandoned")], default="active", max_length=10)),
                ("total_rounds", models.PositiveSmallIntegerField(default=10)),
                ("score", models.PositiveIntegerField(default=0)),
                ("correct_count", models.PositiveSmallIntegerField(default=0)),
                ("ai_correct_count", models.PositiveSmallIntegerField(default=0)),
                ("xp_awarded", models.PositiveIntegerField(default=0)),
                ("level_before", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("level_after", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("started_at", models.DateTimeField(auto_now_add=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("player", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="game_sessions", to="players.guestplayer")),
            ],
            options={
                "indexes": [models.Index(fields=["player", "status"], name="game_sess_player_status_idx")],
            },
        ),
        migrations.CreateModel(
            name="Round",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("order", models.PositiveSmallIntegerField()),
                ("guess", models.CharField(blank=True, max_length=10, null=True)),
                ("is_correct", models.BooleanField(blank=True, null=True)),
                ("ai_label", models.CharField(blank=True, max_length=10)),
                ("ai_confidence", models.FloatField(blank=True, null=True)),
                ("ai_probs", models.JSONField(blank=True, null=True)),
                ("ai_correct", models.BooleanField(blank=True, null=True)),
                ("points", models.PositiveSmallIntegerField(default=0)),
                ("answered_at", models.DateTimeField(blank=True, null=True)),
                ("question", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="rounds", to="game.question")),
                ("session", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="rounds", to="game.gamesession")),
            ],
            options={
                "ordering": ["order"],
                "constraints": [
                    models.UniqueConstraint(fields=("session", "order"), name="game_round_unique_order"),
                    models.UniqueConstraint(fields=("session", "question"), name="game_round_unique_question"),
                ],
            },
        ),
        migrations.CreateModel(
            name="XPTransaction",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("amount", models.PositiveIntegerField()),
                ("reason", models.CharField(choices=[("vibe_session", "Guess the Vibe game")], max_length=30)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("player", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="xp_transactions", to="players.guestplayer")),
                ("session", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="xp_transactions", to="game.gamesession")),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=("session", "reason"), name="game_xp_one_award_per_session_reason"),
                ],
            },
        ),
    ]
