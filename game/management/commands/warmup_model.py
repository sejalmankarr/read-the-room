from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Download/load the AI models once so the first answer isn't slow."

    def handle(self, *args, **options):
        from analyzer.emotions import analyze_emotions
        from analyzer.sentiment import analyze_text_full

        self.stdout.write("Loading the sentiment model (first run downloads it)...")
        result = analyze_text_full("This is a warm up sentence.")
        self.stdout.write(self.style.SUCCESS(f"Sentiment model ready: {result['label']} ({result['score']}%)"))

        self.stdout.write("Loading the emotion model (first run downloads ~330 MB)...")
        emo = analyze_emotions("This is a warm up sentence.")
        self.stdout.write(self.style.SUCCESS(f"Emotion model ready: {emo['label']} ({emo['score']}%)"))
