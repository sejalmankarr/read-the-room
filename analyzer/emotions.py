"""Emotion classification with a SECOND pretrained model.

j-hartmann/emotion-english-distilroberta-base: English, 7 labels (anger, disgust, fear,
joy, neutral, sadness, surprise). It was NOT trained on sarcasm or slang, so treat it as
experimental. It does not replace the sentiment model (analyzer/sentiment.py).
"""
from .display import EMOTION_META

MODEL_NAME = "j-hartmann/emotion-english-distilroberta-base"
_pipe = None


def get_emotion_classifier():
    # Loaded once, on first use (the first run downloads ~330 MB).
    global _pipe
    if _pipe is None:
        from transformers import pipeline

        _pipe = pipeline("text-classification", model=MODEL_NAME)
    return _pipe


def analyze_emotions(text):
    """{"label": "joy", "score": 78.4, "probs": {"joy": 78.4, "neutral": 9.1, ...}}"""
    results = get_emotion_classifier()(text, truncation=True, max_length=512, top_k=None)
    if results and isinstance(results[0], list):  # some versions wrap the list
        results = results[0]
    probs = {r["label"].lower(): round(r["score"] * 100, 1) for r in results}
    top = max(results, key=lambda r: r["score"])
    return {"label": top["label"].lower(), "score": round(top["score"] * 100, 1), "probs": probs}


def emotion_name(label):
    return EMOTION_META.get(label, ("", label.title()))
