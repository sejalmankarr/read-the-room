import logging

from django.shortcuts import render

from .models import Analysis
from .sentiment import analyze_text

logger = logging.getLogger(__name__)

MAX_TEXT_LENGTH = 1000


def index(request):
    context = {}
    if request.method == "POST":
        text = request.POST.get("text", "").strip()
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
                Analysis.objects.create(
                    text=text, label=result["label"], score=result["score"]
                )
                context["text"] = text
                context["result"] = result
    return render(request, "analyzer/index.html", context)


def history(request):
    analyses = Analysis.objects.order_by("-created_at")[:50]
    return render(request, "analyzer/history.html", {"analyses": analyses})
