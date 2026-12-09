"""Scoring rules for Guess the Vibe. Pure Python (no Django) so it is easy to test.

Per question:   correct = 10 points
                correct AND the AI got it wrong = +5 bonus ("you out-read the AI")
Per game:       XP = score + 10 completion bonus   (max 10*15 + 10 = 160 XP)
"""
LABELS = ("positive", "neutral", "negative")

LABEL_META = {
    "positive": {"emoji": "😊", "name": "Positive"},
    "neutral": {"emoji": "😐", "name": "Neutral"},
    "negative": {"emoji": "😠", "name": "Negative"},
}

POINTS_CORRECT = 10
BONUS_BEAT_AI = 5
COMPLETION_XP = 10


def meta(label):
    info = LABEL_META.get(label, {"emoji": "", "name": (label or "").title()})
    return {"value": label, **info}


def round_points(is_correct, ai_correct):
    if not is_correct:
        return 0
    return POINTS_CORRECT + (0 if ai_correct else BONUS_BEAT_AI)


def xp_for_session(score):
    return score + COMPLETION_XP


def next_streak(last_played, today, current):
    """Day streak: playing on consecutive days keeps it going."""
    if last_played == today:
        return max(current, 1)
    if last_played is not None and (today - last_played).days == 1:
        return current + 1
    return 1


def explain(truth, guess, ai_label, ai_conf):
    you_ok = guess == truth
    ai_ok = ai_label == truth
    if you_ok and ai_ok:
        return f"You and the AI both read it right: {truth}."
    if you_ok:
        return f"You out-read the AI! It said {ai_label} ({ai_conf:.0f}% sure), but the vibe is {truth}."
    if ai_ok:
        return f"The AI got this one. The vibe is {truth}, and you picked {guess}."
    return f"Tricky one, you both missed. The vibe is {truth}. You said {guess} and the AI said {ai_label}."


# ------------------------------------------------------------------ Beat the AI
# The player's "intended vibe" is SELF-REPORTED, we can't verify it. So we never say
# "the AI was wrong", only that it DISAGREED with what the player intended, and we
# limit how much XP this mode can give per day.
BEAT_ATTEMPTS = 5                 # sentences per match
FOOL_CONFIDENCE = 60.0            # AI disagrees AND is at least this sure -> "fooled"
BEAT_POINTS = {"fooled": 20, "confused": 10, "agreed": 0}
BEAT_COMPLETION_XP = 5
BEAT_DAILY_XP_CAP = 120


def beat_outcome(intended, ai_label, ai_conf):
    if ai_label == intended:
        return "agreed"
    return "fooled" if ai_conf >= FOOL_CONFIDENCE else "confused"


def beat_points(outcome):
    return BEAT_POINTS[outcome]


def beat_raw_xp(score):
    return score + BEAT_COMPLETION_XP


def beat_explain(intended, ai_label, ai_conf, outcome):
    if outcome == "fooled":
        return f"Fooled! You meant {intended}, but the AI said {ai_label} with {ai_conf:.0f}% confidence."
    if outcome == "confused":
        return f"The AI wobbled. It said {ai_label} but was only {ai_conf:.0f}% sure, and you meant {intended}."
    return f"The AI read it right: {intended} ({ai_conf:.0f}% sure)."
