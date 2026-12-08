from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from .models import Analysis

FAKE_RESULT = {"label": "positive", "score": 99.0}


class IndexViewTests(TestCase):
    def test_get_page_loads(self):
        response = self.client.get(reverse("index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Read The Room")

    @patch("analyzer.views.analyze_text", return_value=FAKE_RESULT)
    def test_post_saves_analysis_and_shows_result(self, mock_analyze):
        response = self.client.post(reverse("index"), {"text": "I love this!"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Positive")
        self.assertEqual(Analysis.objects.count(), 1)
        self.assertEqual(Analysis.objects.first().label, "positive")

    @patch("analyzer.views.analyze_text", return_value=FAKE_RESULT)
    def test_empty_text_is_not_saved(self, mock_analyze):
        self.client.post(reverse("index"), {"text": "   "})
        self.assertEqual(Analysis.objects.count(), 0)
        mock_analyze.assert_not_called()

    @patch("analyzer.views.analyze_text", return_value=FAKE_RESULT)
    def test_too_long_text_is_rejected(self, mock_analyze):
        response = self.client.post(reverse("index"), {"text": "a" * 1001})
        self.assertContains(response, "too long")
        self.assertEqual(Analysis.objects.count(), 0)
        mock_analyze.assert_not_called()

    @patch("analyzer.views.analyze_text", side_effect=RuntimeError("boom"))
    def test_model_failure_shows_friendly_error(self, mock_analyze):
        response = self.client.post(reverse("index"), {"text": "hello"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "couldn&#x27;t run")  
        self.assertEqual(Analysis.objects.count(), 0)


class HistoryViewTests(TestCase):
    def test_history_lists_analyses(self):
        Analysis.objects.create(text="nice day", label="positive", score=90.0)
        response = self.client.get(reverse("history"))
        self.assertContains(response, "nice day")

    def test_history_empty_state(self):
        response = self.client.get(reverse("history"))
        self.assertContains(response, "No analyses yet")    