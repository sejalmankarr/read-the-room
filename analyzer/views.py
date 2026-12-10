import logging

from django.shortcuts import render

from . import display
from .emotions import analyze_emotions
from .explain import ExplainError, explain_words
from .models import Analysis
from .sentiment import analyze_text, analyze_text_full, target_prob_fn

logger = logging.getLogger(__name__)

MAX_TEXT_LENGTH = 1000


def _deep_analysis(text, result):
    """Extra insight: probability bars, emotions and word highlighting.

    Each part is separate and optional: if one fails, the plain sentiment result
    (already computed) still shows. This function never raises."""
    extra = {}

    try:  # 1) sentiment probability distribution
        full = analyze_text_full(text)
        extra["sentiment_dist"] = display.distribution(
            full["probs"], display.SENTIMENT_META, result["label"], order=display.SENTIMENT_ORDER
        )
    except Exception:
        logger.exception("Sentiment probabilities failed")

    try:  # 2) emotions (second model)
        emo = analyze_emotions(text)
        emoji, name = display.EMOTION_META.get(emo["label"], ("", emo["label"].title()))
        extra["emotions"] = display.distribution(emo["probs"], display.EMOTION_META, emo["label"])
        extra["top_emotion"] = {"label": emo["label"], "emoji": emoji, "name": name, "score": emo["score"]}
    except Exception:
        logger.exception("Emotion analysis failed")
        extra["emotion_error"] = "The emotion model couldn't run (the first run downloads it). The sentiment result above is still good."

    try:  # 3) which words moved the sentiment model's confidence
        extra["explanation"] = explain_words(text, target_prob_fn(result["label"]))
    except ExplainError as exc:
        extra["explain_note"] = str(exc)
    except Exception:
        logger.exception("Word highlighting failed")
        extra["explain_note"] = "Word highlighting couldn't run right now."
    return extra


def index(request):
    context = {"deep": True}  # the "Deep analysis" box is ticked by default
    if request.method == "POST":
        text = request.POST.get("text", "").strip()
        deep = request.POST.get("deep") == "on"
        context["deep"] = deep
        if not text:
            pass  # nothing to analyze, just re-show the form
        elif len(text) > MAX_TEXT_LENGTH:
            context["text"] = text
            context["error"] = (
                f"That's too long! Keep it under {MAX_TEXT_LENGTH} characters "
                f"(yours is {len(text)})."
            )
        else:
            try:
                result = analyze_text(text)
            except Exception:
                logger.exception("Sentiment analysis failed")
                context["text"] = text
                context["error"] = (
                    "The AI model couldn't run right now. "
                    "Check your internet (first run downloads the model) and try again."
                )
            else:
                if deep:
                    context.update(_deep_analysis(text, result))
                Analysis.objects.create(
                    text=text,
                    label=result["label"],
                    score=result["score"],
                    emotion=context.get("top_emotion", {}).get("label", ""),
                )
                context["text"] = text
                context["result"] = result
    return render(request, "analyzer/index.html", context)


def history(request):
    analyses = Analysis.objects.order_by("-created_at")[:50]
    return render(request, "analyzer/history.html", {"analyses": analyses})
