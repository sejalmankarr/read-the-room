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
