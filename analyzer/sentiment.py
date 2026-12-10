_classifier = None


def get_classifier():
    # Load the model only once, the first time it's needed.
    # The heavy transformers import lives here so Django commands
    # like migrate/runserver start fast.
    global _classifier
    if _classifier is None:
        from transformers import pipeline

        _classifier = pipeline(
            "sentiment-analysis",
            model="cardiffnlp/twitter-roberta-base-sentiment-latest",
        )
    return _classifier


def analyze_text(text):
    result = get_classifier()(text, truncation=True, max_length=512)[0]
    return {
        "label": result["label"].lower(),
        "score": round(result["score"] * 100, 1),
    }


def analyze_text_full(text):
    """Like analyze_text, but also returns the probability of ALL classes.

    {"label": "positive", "score": 91.2,
     "probs": {"positive": 91.2, "neutral": 6.1, "negative": 2.7}}

    "score" is the model's confidence in its top label. It is NOT how strong the
    emotion is. Used by the games to show the full probability distribution.
    """
    results = get_classifier()(text, truncation=True, max_length=512, top_k=None)
    if results and isinstance(results[0], list):  # older transformers wrap the list
        results = results[0]
    probs = {r["label"].lower(): round(r["score"] * 100, 1) for r in results}
    top = max(results, key=lambda r: r["score"])
    return {
        "label": top["label"].lower(),
        "score": round(top["score"] * 100, 1),
        "probs": probs,
    }


def target_prob_fn(label):
    """Build predict(texts) -> [probability of `label` for each text].

    Used by analyzer/explain.py: all variants go through the model in one batch."""

    def predict(texts):
        results = get_classifier()(texts, truncation=True, max_length=512, top_k=None, batch_size=16)
        probs = []
        for r in results:
            items = r if isinstance(r, list) else [r]
            probs.append(next((i["score"] for i in items if i["label"].lower() == label), 0.0))
        return probs

    return predict
