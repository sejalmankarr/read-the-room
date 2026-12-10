import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("game", "0002_beat_the_ai"),
        ("players", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="xptransaction",
            name="detail",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AlterField(
            model_name="xptransaction",
            name="reason",
            field=models.CharField(
                choices=[("vibe_session", "Guess the Vibe game"), ("beat_ai_session", "Beat the AI match"), ("achievement", "Achievement")],
                max_length=30,
            ),
        ),
        migrations.CreateModel(
            name="PlayerAchievement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(max_length=40)),
                ("xp_awarded", models.PositiveSmallIntegerField(default=0)),
                ("unlocked_at", models.DateTimeField(auto_now_add=True)),
                ("player", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="achievements", to="players.guestplayer")),
                ("session", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="unlocked", to="game.gamesession")),
            ],
            options={
                "ordering": ["-unlocked_at", "-id"],
                "constraints": [
                    models.UniqueConstraint(fields=("player", "code"), name="game_player_achievement_unique"),
                ],
            },
        ),
    ]
