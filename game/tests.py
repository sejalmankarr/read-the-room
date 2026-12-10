import json
from datetime import date
from unittest.mock import patch

from django.db.models import Sum
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from players.models import GuestPlayer

from . import scoring
from .models import GameSession, PlayerAchievement, Question, Round, XPTransaction
from .seed import DATA_FILE, seed_questions

FAKE_AI = {"label": "positive", "score": 90.0, "probs": {"positive": 90.0, "neutral": 6.0, "negative": 4.0}}
PATCH_AI = "game.services.analyze_text_full"


def achievement_xp(player):
    """XP a player got from achievements (on top of what a game itself paid)."""
    return PlayerAchievement.objects.filter(player=player).aggregate(total=Sum("xp_awarded"))["total"] or 0


# ------------------------------------------------------------------ pure logic
class ScoringTests(SimpleTestCase):
    def test_round_points(self):
        self.assertEqual(scoring.round_points(False, False), 0)
        self.assertEqual(scoring.round_points(False, True), 0)
        self.assertEqual(scoring.round_points(True, True), 10)
        self.assertEqual(scoring.round_points(True, False), 15)  # beat the AI bonus

    def test_xp_includes_completion_bonus(self):
        self.assertEqual(scoring.xp_for_session(0), 10)
        self.assertEqual(scoring.xp_for_session(150), 160)

    def test_streak(self):
        d = date
        self.assertEqual(scoring.next_streak(None, d(2026, 12, 8), 0), 1)
        self.assertEqual(scoring.next_streak(d(2026, 12, 7), d(2026, 12, 8), 3), 4)
        self.assertEqual(scoring.next_streak(d(2026, 12, 8), d(2026, 12, 8), 3), 3)
        self.assertEqual(scoring.next_streak(d(2026, 12, 1), d(2026, 12, 8), 5), 1)

    def test_explain_covers_all_four_cases(self):
        both = scoring.explain("positive", "positive", "positive", 90)
        you_only = scoring.explain("negative", "negative", "positive", 88.4)
        ai_only = scoring.explain("negative", "positive", "negative", 70)
        neither = scoring.explain("neutral", "positive", "negative", 70)
        self.assertIn("both read it right", both)
        self.assertIn("out-read the AI", you_only)
        self.assertIn("88% sure", you_only)
        self.assertIn("AI got this one", ai_only)
        self.assertIn("both missed", neither)


class QuestionBankTests(SimpleTestCase):
    def test_bank_file_is_valid(self):
        items = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(items), 30)
        texts = [i["text"] for i in items]
        self.assertEqual(len(texts), len(set(texts)), "duplicate question text")
        for i in items:
            self.assertIn(i["correct_label"], scoring.LABELS)
            self.assertIn(i["category"], {"clear", "neutral", "mixed", "sarcasm", "slang"})
            self.assertTrue(i["note"].strip())
            self.assertLessEqual(len(i["text"]), 300)
        for label in scoring.LABELS:
            self.assertGreaterEqual(sum(1 for i in items if i["correct_label"] == label), 8)


# --------------------------------------------------------------------- database
class GameTestBase(TestCase):
    def setUp(self):
        self.client.post(reverse("welcome"), {"name": "Tester"})
        self.player = GuestPlayer.objects.get()

    def start(self):
        response = self.client.post(reverse("vibe_start"))
        session = GameSession.objects.get(player=self.player, status=GameSession.Status.ACTIVE)
        return response, session

    def answer(self, session, order, guess):
        return self.client.post(reverse("vibe_answer", args=[session.pk, order]), {"guess": guess})

    def play_all(self, session, guess_fn=None):
        """Answer every round. Default: always answer with the true label."""
        for r in session.rounds.select_related("question").order_by("order"):
            guess = guess_fn(r) if guess_fn else r.question.correct_label
            self.answer(session, r.order, guess)
        session.refresh_from_db()
        return session


class QuestionSeedTests(TestCase):
    def test_migrate_seeds_the_bank_and_seeding_is_idempotent(self):
        before = Question.objects.count()
        self.assertGreaterEqual(before, 30)
        seed_questions()
        self.assertEqual(Question.objects.count(), before)


class HubAndStartTests(GameTestBase):
    def test_hub_requires_a_player(self):
        self.client.cookies.clear()
        response = self.client.get(reverse("play_hub"))
        self.assertRedirects(response, f"{reverse('welcome')}?next=/play/")

    def test_hub_loads(self):
        response = self.client.get(reverse("play_hub"))
        self.assertContains(response, "Guess the Vibe")

    def test_start_creates_session_with_ten_distinct_questions(self):
        response, session = self.start()
        self.assertRedirects(response, reverse("vibe_session", args=[session.pk]), fetch_redirect_response=False)
        self.assertEqual(session.rounds.count(), 10)
        self.assertEqual(len({r.question_id for r in session.rounds.all()}), 10)
        self.assertEqual([r.order for r in session.rounds.all()], list(range(1, 11)))

    def test_starting_again_resumes_instead_of_duplicating(self):
        _, first = self.start()
        self.client.post(reverse("vibe_start"))
        self.assertEqual(GameSession.objects.count(), 1)
        self.assertEqual(GameSession.objects.get().pk, first.pk)

    def test_start_requires_post(self):
        self.assertEqual(self.client.get(reverse("vibe_start")).status_code, 405)

    def test_stale_active_game_is_abandoned_and_replaced(self):
        _, old = self.start()
        from datetime import timedelta
        from django.utils import timezone
        GameSession.objects.filter(pk=old.pk).update(started_at=timezone.now() - timedelta(hours=3))
        self.client.post(reverse("vibe_start"))
        old.refresh_from_db()
        self.assertEqual(old.status, GameSession.Status.ABANDONED)
        self.assertEqual(GameSession.objects.filter(status=GameSession.Status.ACTIVE).count(), 1)


class QuestionPageTests(GameTestBase):
    def test_question_page_does_not_leak_the_answer(self):
        _, session = self.start()
        first = session.rounds.select_related("question").get(order=1)
        response = self.client.get(reverse("vibe_round", args=[session.pk, 1]))
        self.assertContains(response, first.question.text.replace("'", "&#x27;"))
        self.assertNotContains(response, first.question.note.replace("'", "&#x27;"))
        self.assertNotContains(response, "The vibe is")
        self.assertNotContains(response, "AI said")

    def test_cannot_skip_ahead(self):
        _, session = self.start()
        response = self.client.get(reverse("vibe_round", args=[session.pk, 3]))
        self.assertRedirects(response, reverse("vibe_round", args=[session.pk, 1]), fetch_redirect_response=False)

    def test_session_url_goes_to_current_round(self):
        _, session = self.start()
        response = self.client.get(reverse("vibe_session", args=[session.pk]))
        self.assertRedirects(response, reverse("vibe_round", args=[session.pk, 1]), fetch_redirect_response=False)

    def test_unknown_round_is_404(self):
        _, session = self.start()
        self.assertEqual(self.client.get(reverse("vibe_round", args=[session.pk, 99])).status_code, 404)

    def test_other_players_cannot_open_my_game(self):
        _, session = self.start()
        other = self.client_class()
        other.post(reverse("welcome"), {"name": "Intruder"})
        self.assertEqual(other.get(reverse("vibe_round", args=[session.pk, 1])).status_code, 404)
        self.assertEqual(other.post(reverse("vibe_answer", args=[session.pk, 1]), {"guess": "positive"}).status_code, 404)
        self.assertEqual(other.get(reverse("vibe_results", args=[session.pk])).status_code, 404)


@patch(PATCH_AI, return_value=FAKE_AI)
class AnsweringTests(GameTestBase):
    def test_correct_answer_scores_and_uses_the_real_model_output(self, mock_ai):
        _, session = self.start()
        rnd = session.rounds.select_related("question").get(order=1)
        self.answer(session, 1, rnd.question.correct_label)
        rnd.refresh_from_db()
        ai_correct = rnd.question.correct_label == "positive"
        self.assertTrue(rnd.is_correct)
        self.assertEqual(rnd.points, scoring.round_points(True, ai_correct))
        self.assertEqual((rnd.ai_label, rnd.ai_confidence), ("positive", 90.0))
        self.assertEqual(rnd.ai_probs["neutral"], 6.0)
        mock_ai.assert_called_once_with(rnd.question.text)

    def test_wrong_answer_scores_zero(self, mock_ai):
        _, session = self.start()
        rnd = session.rounds.select_related("question").get(order=1)
        wrong = next(l for l in scoring.LABELS if l != rnd.question.correct_label)
        self.answer(session, 1, wrong)
        rnd.refresh_from_db()
        self.assertFalse(rnd.is_correct)
        self.assertEqual(rnd.points, 0)

    def test_reveal_page_shows_answer_and_explanation(self, mock_ai):
        _, session = self.start()
        rnd = session.rounds.select_related("question").get(order=1)
        response = self.client.post(reverse("vibe_answer", args=[session.pk, 1]), {"guess": "positive"}, follow=True)
        self.assertContains(response, rnd.question.note.replace("'", "&#x27;"))
        self.assertContains(response, "90.0% sure")
        self.assertContains(response, "Next question")

    def test_invalid_guess_is_rejected(self, mock_ai):
        _, session = self.start()
        for bad in ("", "angry", "POSITIVE", "positive; drop table"):
            self.answer(session, 1, bad)
        self.assertFalse(session.rounds.get(order=1).answered)
        mock_ai.assert_not_called()

    def test_client_cannot_inject_points_or_correctness(self, mock_ai):
        _, session = self.start()
        rnd = session.rounds.select_related("question").get(order=1)
        wrong = next(l for l in scoring.LABELS if l != rnd.question.correct_label)
        self.client.post(
            reverse("vibe_answer", args=[session.pk, 1]),
            {"guess": wrong, "points": "999", "score": "999", "is_correct": "true", "xp": "999"},
        )
        rnd.refresh_from_db()
        session.refresh_from_db()
        self.assertEqual((rnd.points, session.score, rnd.is_correct), (0, 0, False))

    def test_double_submit_counts_once(self, mock_ai):
        _, session = self.start()
        for _ in range(3):
            self.answer(session, 1, "positive")
        session.refresh_from_db()
        self.assertEqual(session.rounds.filter(guess__isnull=False).count(), 1)
        self.assertLessEqual(session.score, 15)

    def test_cannot_answer_out_of_order(self, mock_ai):
        _, session = self.start()
        self.answer(session, 5, "positive")
        self.assertEqual(session.rounds.filter(guess__isnull=False).count(), 0)

    def test_answer_requires_post(self, mock_ai):
        _, session = self.start()
        self.assertEqual(self.client.get(reverse("vibe_answer", args=[session.pk, 1])).status_code, 405)

    def test_model_failure_does_not_consume_the_question(self, mock_ai):
        mock_ai.side_effect = RuntimeError("model exploded")
        _, session = self.start()
        response = self.client.post(reverse("vibe_answer", args=[session.pk, 1]), {"guess": "positive"}, follow=True)
        self.assertContains(response, "AI model couldn")
        self.assertFalse(session.rounds.get(order=1).answered)
        self.assertEqual(GuestPlayer.objects.get().total_xp, 0)


@patch(PATCH_AI, return_value=FAKE_AI)
class FinishingTests(GameTestBase):
    def test_full_game_awards_xp_once_and_updates_player(self, mock_ai):
        _, session = self.start()
        session = self.play_all(session)
        player = GuestPlayer.objects.get()
        expected_score = sum(r.points for r in session.rounds.all())
        self.assertEqual(session.status, GameSession.Status.FINISHED)
        self.assertEqual(session.score, expected_score)
        self.assertEqual(session.correct_count, 10)
        self.assertEqual(session.xp_awarded, expected_score + scoring.COMPLETION_XP)
        self.assertEqual(player.total_xp, session.xp_awarded + achievement_xp(player))
        self.assertEqual((player.games_played, player.answers_given, player.correct_answers), (1, 10, 10))
        self.assertEqual(player.highest_score, expected_score)
        self.assertEqual(player.daily_streak, 1)
        self.assertEqual(XPTransaction.objects.filter(reason="vibe_session").count(), 1)

    def test_answering_again_after_finish_gives_no_extra_xp(self, mock_ai):
        _, session = self.start()
        session = self.play_all(session)
        xp = GuestPlayer.objects.get().total_xp
        for order in (1, 10):
            self.answer(session, order, "positive")
        self.assertEqual(GuestPlayer.objects.get().total_xp, xp)
        self.assertEqual(XPTransaction.objects.filter(reason="vibe_session").count(), 1)

    def test_database_blocks_a_second_award_for_the_same_game(self, mock_ai):
        from django.db import IntegrityError, transaction
        _, session = self.start()
        session = self.play_all(session)
        with self.assertRaises(IntegrityError), transaction.atomic():
            XPTransaction.objects.create(
                player=self.player, session=session, amount=999, reason=XPTransaction.Reason.VIBE_SESSION
            )

    def test_results_page(self, mock_ai):
        _, session = self.start()
        session = self.play_all(session)
        response = self.client.get(reverse("vibe_results", args=[session.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f"+{session.xp_awarded} XP earned")
        self.assertContains(response, "Play again")

    def test_results_redirects_while_game_is_unfinished(self, mock_ai):
        _, session = self.start()
        response = self.client.get(reverse("vibe_results", args=[session.pk]))
        self.assertRedirects(response, reverse("vibe_session", args=[session.pk]), fetch_redirect_response=False)

    def test_last_answer_shows_final_score_link(self, mock_ai):
        _, session = self.start()
        self.play_all(session)
        response = self.client.get(reverse("vibe_round", args=[session.pk, 10]))
        self.assertContains(response, "See final score")

    def test_level_up_is_detected(self, mock_ai):
        GuestPlayer.objects.update(total_xp=95)
        _, session = self.start()
        session = self.play_all(session)
        self.assertEqual(session.level_before, 1)
        self.assertGreaterEqual(session.level_after, 2)
        self.assertTrue(session.leveled_up)
        response = self.client.get(reverse("vibe_results", args=[session.pk]))
        self.assertContains(response, "LEVEL UP")

    def test_highest_score_only_goes_up(self, mock_ai):
        _, first = self.start()
        self.play_all(first)
        best = GuestPlayer.objects.get().highest_score
        _, second = self.start()
        self.play_all(second, guess_fn=lambda r: next(l for l in scoring.LABELS if l != r.question.correct_label))
        self.assertEqual(GuestPlayer.objects.get().highest_score, best)
        self.assertEqual(GuestPlayer.objects.get().games_played, 2)

    def test_reset_progress_clears_game_history(self, mock_ai):
        _, session = self.start()
        self.play_all(session)
        self.client.post(reverse("reset_progress"), {"confirm": "yes"})
        player = GuestPlayer.objects.get()
        self.assertEqual((player.total_xp, player.games_played), (0, 0))
        self.assertEqual(GameSession.objects.count(), 0)
        self.assertEqual(Round.objects.count(), 0)
        self.assertEqual(XPTransaction.objects.count(), 0)

    def test_second_game_prefers_unseen_questions(self, mock_ai):
        _, first = self.start()
        first_ids = {r.question_id for r in first.rounds.all()}
        self.play_all(first)
        _, second = self.start()
        second_ids = {r.question_id for r in second.rounds.all()}
        self.assertEqual(first_ids & second_ids, set())  # 42 questions, so 10+10 can be all different
