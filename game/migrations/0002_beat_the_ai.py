import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("game", "0001_initial"),
        ("players", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="gamesession",
            name="mode",
            field=models.CharField(choices=[("vibe", "Guess the Vibe"), ("beat_ai", "Beat the AI")], default="vibe", max_length=10),
        ),
        migrations.AlterField(
            model_name="xptransaction",
            name="reason",
            field=models.CharField(choices=[("vibe_session", "Guess the Vibe game"), ("beat_ai_session", "Beat the AI match")], max_length=30),
        ),
        migrations.CreateModel(
            name="Attempt",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("order", models.PositiveSmallIntegerField()),
                ("text", models.CharField(max_length=200)),
                ("text_key", models.CharField(max_length=200)),
                ("intended_label", models.CharField(choices=[("positive", "Positive"), ("neutral", "Neutral"), ("negative", "Negative")], max_length=10)),
                ("ai_label", models.CharField(max_length=10)),
                ("ai_confidence", models.FloatField()),
                ("ai_probs", models.JSONField(blank=True, null=True)),
                ("outcome", models.CharField(choices=[("agreed", "Agreed"), ("confused", "Confused"), ("fooled", "Fooled")], max_length=10)),
                ("points", models.PositiveSmallIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("player", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attempts", to="players.guestplayer")),
                ("session", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attempts", to="game.gamesession")),
            ],
            options={
                "ordering": ["order"],
                "constraints": [
                    models.UniqueConstraint(fields=("session", "order"), name="game_attempt_unique_order"),
                    models.UniqueConstraint(fields=("player", "text_key"), name="game_attempt_unique_text_per_player"),
                ],
            },
        ),
    ]
