"""Labels, emojis and ordering for sentiment + emotion results. Pure Python."""

SENTIMENT_ORDER = ("positive", "neutral", "negative")
SENTIMENT_META = {
    "positive": ("😊", "Positive"),
    "neutral": ("😐", "Neutral"),
    "negative": ("😠", "Negative"),
}

# The six emotions we advertise, plus "neutral" (the model has that label too).
EMOTION_META = {
    "joy": ("😄", "Joy"),
    "surprise": ("😲", "Surprise"),
    "sadness": ("😢", "Sadness"),
    "anger": ("😡", "Anger"),
    "fear": ("😨", "Fear"),
    "disgust": ("🤢", "Disgust"),
    "neutral": ("😐", "Neutral"),
}


def distribution(probs, meta, top_label, order=None):
    """Rows for a bar chart: [{label, emoji, name, pct, is_top}].

    order=None sorts by probability (biggest first); otherwise uses a fixed order.
    Unknown labels from the model are kept (never silently dropped)."""
    labels = list(order) if order else list(meta)
    labels += [l for l in probs if l not in labels]
    rows = []
    for label in labels:
        emoji, name = meta.get(label, ("", label.title()))
        rows.append({"label": label, "emoji": emoji, "name": name,
                     "pct": probs.get(label, 0.0), "is_top": label == top_label})
    if not order:
        rows.sort(key=lambda r: -r["pct"])
    return rows
