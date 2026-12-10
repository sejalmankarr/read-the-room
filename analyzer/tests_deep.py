"""Tests for Deep analysis: sentiment probabilities, emotions, word highlighting.
The AI models are faked so these run fast and offline."""
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from . import display, emotions, explain, sentiment
from .models import Analysis

SENTIMENT = {"label": "positive", "score": 60.0}
FULL = {"label": "positive", "score": 60.0, "probs": {"positive": 60.0, "neutral": 25.0, "negative": 15.0}}
EMOTION = {"label": "joy", "score": 71.5, "probs": {"joy": 71.5, "neutral": 12.0, "sadness": 8.0, "anger": 3.0,
                                                   "fear": 2.0, "surprise": 2.5, "disgust": 1.0}}
TEXT = "I love this movie but hate waiting"


def fake_target_prob_fn(label):
    """Pretend model: 'love' backs up the answer (+30 points), 'hate' pulls against it (-20)."""
    def predict(texts):
        out = []
        for t in texts:
            words, p = set(t.split()), 0.5
            if "love" in words:
                p += 0.3
            if "hate" in words:
                p -= 0.2
            out.append(p)
        return out
    return predict


DEEP_PATCHES = (
    patch("analyzer.views.analyze_text", return_value=SENTIMENT),
    patch("analyzer.views.analyze_text_full", return_value=FULL),
    patch("analyzer.views.analyze_emotions", return_value=EMOTION),
    patch("analyzer.views.target_prob_fn", side_effect=fake_target_prob_fn),
)


class DeepBase(TestCase):
    def setUp(self):
        self.mocks = []
        for p in DEEP_PATCHES:
            self.mocks.append(p.start())
            self.addCleanup(p.stop)
        self.m_text, self.m_full, self.m_emotions, self.m_target = self.mocks

    def post(self, text=TEXT, deep=True):
        data = {"text": text}
        if deep:
            data["deep"] = "on"
        return self.client.post(reverse("index"), data)


class DeepAnalysisPageTests(DeepBase):
    def test_deep_box_is_ticked_by_default(self):
        page = self.client.get(reverse("index"))
        self.assertContains(page, 'name="deep" checked')

    def test_plain_analysis_does_not_touch_the_new_models(self):
        page = self.post(deep=False)
        self.assertContains(page, "Positive")
        self.m_emotions.assert_not_called()
        self.m_full.assert_not_called()
        self.m_target.assert_not_called()
        self.assertNotContains(page, "emotions.exe")
        self.assertNotContains(page, "key_words.exe")
        self.assertEqual(Analysis.objects.get().emotion, "")

    def test_deep_analysis_shows_everything(self):
        page = self.post()
        self.assertContains(page, "Positive")           # the original result is still there
        self.assertContains(page, "emotions.exe")
        self.assertContains(page, "Joy")
        self.assertContains(page, "71.5% sure")
        self.assertContains(page, "key_words.exe")
        self.assertContains(page, "hl--supports hl--3")  # 'love': 30 points
        self.assertContains(page, "hl--opposes hl--2")   # 'hate': 20 points
        self.assertContains(page, "lowers the AI")
        self.assertContains(page, "not how strong the feeling is")
        self.assertContains(page, "not how intense the emotion is")

    def test_all_six_emotions_are_listed(self):
        page = self.post()
        for name in ("Joy", "Sadness", "Anger", "Fear", "Surprise", "Disgust"):
            self.assertContains(page, name)

    def test_top_emotion_is_saved_for_history(self):
        self.post()
        self.assertEqual(Analysis.objects.get().emotion, "joy")
        history = self.client.get(reverse("history"))
        self.assertContains(history, "Joy")

    def test_text_is_escaped_in_highlights(self):
        page = self.post("<script>alert(1)</script> love hate")
        self.assertNotContains(page, "<script>alert(1)</script>")
        self.assertContains(page, "&lt;script&gt;alert(1)&lt;/script&gt;")


class DeepFailureTests(DeepBase):
    def test_emotion_model_failure_keeps_the_sentiment_result(self):
        self.m_emotions.side_effect = RuntimeError("download failed")
        page = self.post()
        self.assertContains(page, "Positive")
        self.assertContains(page, "emotion model couldn")
        self.assertContains(page, "key_words.exe")  # the other parts still work
        self.assertEqual(Analysis.objects.get().emotion, "")

    def test_probability_failure_keeps_everything_else(self):
        self.m_full.side_effect = RuntimeError("boom")
        page = self.post()
        self.assertContains(page, "Positive")
        self.assertContains(page, "emotions.exe")
        self.assertEqual(Analysis.objects.count(), 1)

    def test_highlighting_failure_keeps_everything_else(self):
        self.m_target.side_effect = RuntimeError("boom")
        page = self.post()
        self.assertContains(page, "Positive")
        self.assertContains(page, "Word highlighting couldn")
        self.assertContains(page, "emotions.exe")

    def test_one_word_text_explains_why_there_is_no_highlighting(self):
        page = self.post("Wonderful")
        self.assertContains(page, "at least 2 words")
        self.assertNotContains(page, "hl--supports")

    def test_main_sentiment_failure_is_unchanged(self):
        self.m_text.side_effect = RuntimeError("boom")
        page = self.post()
        self.assertContains(page, "AI model couldn")
        self.assertEqual(Analysis.objects.count(), 0)
        self.m_emotions.assert_not_called()


# ------------------------------------------------- the helpers, without Django pages
class ExplainTests(SimpleTestCase):
    def test_occlusion_scores_and_one_batch_call(self):
        calls = []

        def predict(texts):
            calls.append(len(texts))
            return fake_target_prob_fn("positive")(texts)

        result = explain.explain_words(TEXT, predict)
        self.assertEqual(calls, [8])  # 1 full text + 7 variants, in ONE model call
        by_word = {w["word"]: w for w in result["words"]}
        self.assertEqual((by_word["love"]["direction"], by_word["love"]["points"]), ("supports", 30.0))
        self.assertEqual((by_word["hate"]["direction"], by_word["hate"]["points"]), ("opposes", 20.0))
        self.assertEqual(by_word["movie"]["direction"], "none")

    def test_limits(self):
        with self.assertRaises(explain.ExplainError):
            explain.explain_words("one", lambda t: [0.5] * len(t))
        with self.assertRaises(explain.ExplainError):
            explain.explain_words("word " * 61, lambda t: [0.5] * len(t))

    def test_level_thresholds(self):
        self.assertEqual([explain.level_for(x) for x in (0.02, 0.05, 0.15, 0.40, -0.40)], [0, 1, 2, 3, 3])


class HelperTests(SimpleTestCase):
    def test_distribution_sorted_and_flags_top(self):
        rows = display.distribution(EMOTION["probs"], display.EMOTION_META, "joy")
        self.assertEqual(rows[0]["label"], "joy")
        self.assertTrue(rows[0]["is_top"])
        self.assertEqual(sorted(r["pct"] for r in rows), [r["pct"] for r in reversed(rows)])

    def test_distribution_fixed_order(self):
        rows = display.distribution({"negative": 80.0}, display.SENTIMENT_META, "negative", order=display.SENTIMENT_ORDER)
        self.assertEqual([r["label"] for r in rows], ["positive", "neutral", "negative"])

    def test_emotion_parser_handles_both_output_shapes(self):
        flat = [{"label": "joy", "score": 0.7}, {"label": "fear", "score": 0.3}]
        for shape in (flat, [flat]):
            with patch.object(emotions, "get_emotion_classifier", return_value=lambda *a, **k: shape):
                result = emotions.analyze_emotions("hi")
            self.assertEqual((result["label"], result["score"], result["probs"]["fear"]), ("joy", 70.0, 30.0))

    def test_target_prob_fn_reads_the_right_label(self):
        batch = [[{"label": "positive", "score": 0.8}, {"label": "negative", "score": 0.2}],
                 [{"label": "negative", "score": 0.9}]]
        with patch.object(sentiment, "get_classifier", return_value=lambda *a, **k: batch):
            self.assertEqual(sentiment.target_prob_fn("positive")(["a", "b"]), [0.8, 0.0])

    def test_analyze_text_full_handles_both_output_shapes(self):
        flat = [{"label": "positive", "score": 0.6}, {"label": "neutral", "score": 0.3}, {"label": "negative", "score": 0.1}]
        for shape in (flat, [flat]):
            with patch.object(sentiment, "get_classifier", return_value=lambda *a, **k: shape):
                result = sentiment.analyze_text_full("hi")
            self.assertEqual((result["label"], result["score"], result["probs"]["neutral"]), ("positive", 60.0, 30.0))
