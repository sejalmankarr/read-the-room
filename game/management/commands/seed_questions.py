from django.core.management.base import BaseCommand

from game.seed import seed_questions


class Command(BaseCommand):
    help = "Load or refresh the Guess the Vibe question bank from game/data/questions.json"

    def handle(self, *args, **options):
        count = seed_questions()
        self.stdout.write(self.style.SUCCESS(f"Question bank ready: {count} questions."))
