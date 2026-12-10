"""Achievement definitions. Pure Python (no Django) so the rules are easy to test.

Every achievement is "stat >= target". The stats are computed on the SERVER from
the database (game/services.py: collect_stats), never sent by the browser.
Definitions live in code, the database only records WHO unlocked WHAT and WHEN.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Achievement:
    code: str
    name: str
    description: str
    icon: str
    xp: int          # one-time XP reward
    stat: str        # which stat is tested
    target: int


ACHIEVEMENTS = (
    Achievement("first_game", "First Guess", "Finish your first game in any mode.", "🎯", 10, "games_played", 1),
    Achievement("emotion_expert", "Emotion Expert", "Get 10 answers right in Guess the Vibe.", "🧠", 25, "correct_answers", 10),
    Achievement("perfect_read", "Perfect Read", "Get every question right in one Guess the Vibe game.", "💯", 40, "perfect_reads", 1),
    Achievement("human_wins", "Human Wins", "Finish a Guess the Vibe game with more right answers than the AI.", "🏅", 30, "ai_beats", 1),
    Achievement(
        "ai_breaker", "AI Breaker",
        "Fool the AI on 10 different sentences in Beat the AI: it must pick a different vibe than you "
        "intended while being 60%+ sure. (The vibe you pick is self-reported.)",
        "🔨", 40, "fooled", 10,
    ),
    Achievement("streak_master", "Streak Master", "Play on 7 days in a row.", "🔥", 50, "daily_streak", 7),
    Achievement("sarcasm_detector", "Sarcasm Detector", "Get 5 sarcastic messages right in Guess the Vibe.", "🕵️", 30, "sarcasm_correct", 5),
    Achievement("slang_fluent", "Gen Z Fluent", "Get 5 slang messages right in Guess the Vibe.", "🗣️", 30, "slang_correct", 5),
    Achievement("regular", "Regular", "Finish 10 games.", "🎮", 30, "games_played", 10),
    Achievement("level_3", "Level Up!", "Reach level 3.", "⭐", 20, "level", 3),
)

BY_CODE = {a.code: a for a in ACHIEVEMENTS}


def newly_earned(stats, owned_codes):
    """Achievements whose target is met and that the player doesn't own yet."""
    return [a for a in ACHIEVEMENTS if a.code not in owned_codes and stats.get(a.stat, 0) >= a.target]


def progress(achievement, stats):
    """(current, target, percent), current is capped at the target."""
    current = min(stats.get(achievement.stat, 0), achievement.target)
    return current, achievement.target, round(100 * current / achievement.target)
