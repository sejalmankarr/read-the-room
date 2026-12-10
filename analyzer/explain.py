"""Word-level explanation by OCCLUSION ("leave one word out"). Pure Python.

For every word we remove it, ask the model again, and see how much the model's
confidence in its ORIGINAL answer changes:

    effect = confidence(full text) - confidence(text without that word)

    effect > 0  -> the word backs up the answer (without it, the model is less sure)
    effect < 0  -> the word pulls against it (without it, the model is MORE sure)

This measures how the MODEL reacts to deleting a word. It does not prove why the model
decided, and it can miss words that only matter in combination (e.g. "not" + "good").
"""

MIN_WORDS = 2
MAX_WORDS = 60            # each word = one extra model run, so we cap it
LEVEL_STEPS = ((0.25, 3), (0.10, 2), (0.03, 1))   # |effect| thresholds (probability units)
TOP_N = 3


class ExplainError(ValueError):
    """Message is safe to show to the player."""


def level_for(effect):
    """0 = not highlighted. 1..3 = ever stronger (changes confidence by 3 / 10 / 25+ points)."""
    size = abs(effect)
    for threshold, level in LEVEL_STEPS:
        if size >= threshold:
            return level
    return 0


def explain_words(text, predict_fn):
    """predict_fn(list_of_texts) -> list of probabilities (0..1) of the ORIGINAL label.

    All texts are sent in ONE call, so the model can batch them."""
    words = text.split()
    if len(words) < MIN_WORDS:
        raise ExplainError(f"Word highlighting needs at least {MIN_WORDS} words.")
    if len(words) > MAX_WORDS:
        raise ExplainError(f"Word highlighting works on up to {MAX_WORDS} words (yours has {len(words)}).")

    variants = [" ".join(words)] + [" ".join(words[:i] + words[i + 1:]) for i in range(len(words))]
    probs = predict_fn(variants)
    if len(probs) != len(variants):
        raise ExplainError("The model returned an unexpected result.")

    base = probs[0]
    items = []
    for word, p in zip(words, probs[1:]):
        effect = base - p
        level = level_for(effect)
        items.append({
            "word": word,
            "level": level,
            "direction": "none" if level == 0 else ("supports" if effect > 0 else "opposes"),
            "points": round(abs(effect) * 100, 1),
        })

    supports = sorted((i for i in items if i["direction"] == "supports"), key=lambda i: -i["points"])[:TOP_N]
    opposes = sorted((i for i in items if i["direction"] == "opposes"), key=lambda i: -i["points"])[:TOP_N]
    return {"words": items, "base_pct": round(base * 100, 1), "supports": supports, "opposes": opposes}
