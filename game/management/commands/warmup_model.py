from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Download/load the RoBERTa model once so the first game answer isn't slow."

    def handle(self, *args, **options):
        from analyzer.sentiment import analyze_text_full

        self.stdout.write("Loading the model (first run downloads it, this can take a while)...")
        result = analyze_text_full("This is a warm up sentence.")
        self.stdout.write(self.style.SUCCESS(f"Model ready. Test result: {result['label']} ({result['score']}%)"))
