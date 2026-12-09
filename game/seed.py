import json
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "data" / "questions.json"


def seed_questions(using="default"):
    """Create or update every question from data/questions.json. Idempotent."""
    from .models import Question

    items = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    for item in items:
        Question.objects.using(using).update_or_create(
            text=item["text"],
            defaults={
                "correct_label": item["correct_label"],
                "category": item["category"],
                "difficulty": item["difficulty"],
                "note": item["note"],
                "is_active": True,
            },
        )
    return len(items)
