from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from players.models import GuestPlayer

from . import scoring, services, text_rules
from .models import Attempt, GameSession, PlayerAchievement, XPTransaction

PATCH_AI = "game.services.analyze_text_full"


def achievement_xp(player):
    """XP a player got from achievements (on top of what a game itself paid)."""
    return PlayerAchievement.objects.filter(player=player).aggregate(total=Sum("xp_awarded"))["total"] or 0

SENTENCES = [
    "Oh sure, because standing in line for two hours is my idea of fun.",
    "This update is straight fire, no cap, devs ate that.",
    "The food was cold but the company made the night perfect.",
    "I absolutely adore being woken up at five in the morning.",
    "My team lost horribly yet somehow I had the best time ever.",
    "Another day another bug, I am thrilled beyond words.",
]


def fake_ai(label, score):
    others = [l for l in scoring.LABELS if l != label]
    rest = round((100 - score) / 2, 1)
    return {"label": label, "score": score, "probs": {label: score, others[0]: rest, others[1]: rest}}


FOOLED_AI = fake_ai("negative", 90.0)  # with intended "positive" -> fooled


# ------------------------------------------------------------------ pure logic
class BeatRulesTests(SimpleTestCase):
    def test_outcome_thresholds(self):
        o = scoring.beat_outcome
        self.assertEqual(o("positive", "negative", 90), "fooled")
        self.assertEqual(o("positive", "negative", 60), "fooled")
        self.assertEqual(o("positive", "negative", 59.9), "confused")
        self.assertEqual(o("positive", "positive", 99), "agreed")

    def test_points_and_xp(self):
        self.assertEqual([scoring.beat_points(x) for x in ("fooled", "confused", "agreed")], [20, 10, 0])
        self.assertEqual(scoring.beat_raw_xp(100), 105)

    def test_text_cleaning_and_key(self):
        text, key = text_rules.clean_attempt("  Oh sure,   I LOVE waiting in line!  ")
        self.assertEqual(text, "Oh sure, I LOVE waiting in line!")
        self.assertEqual(key, text_rules.clean_attempt("oh sure i love waiting in line")[1])

    def test_bad_sentences_rejected(self):
        for bad in ("too short", "x " * 120, "this has a link http://x.com ok yes", "wowwwwwwwww is great today folks",
                    "12345 67890 11111 22222", "!!!! ???? .... ,,,, ;;;;", "twowords herefifteenchars", ""):
            with self.assertRaises(text_rules.InvalidAttempt, msg=bad):
                text_rules.clean_attempt(bad)


# --------------------------------------------------------------------- database
class BeatBase(TestCase):
    def setUp(self):
        patcher = patch.object(services, "MIN_SECONDS_BETWEEN_ATTEMPTS", 0)  # tests answer instantly
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client.post(reverse("welcome"), {"name": "Tester"})
        self.player = GuestPlayer.objects.get()

    def start(self):
        self.client.post(reverse("beat_start"))
        return GameSession.objects.get(player=self.player, mode=GameSession.Mode.BEAT_AI, status=GameSession.Status.ACTIVE)

    def submit(self, session, order, text, intended="positive", **extra):
        return self.client.post(reverse("beat_submit", args=[session.pk, order]), {"text": text, "intended": intended, **extra})

    def play_match(self, session, intended="positive"):
        for i in range(5):
            self.submit(session, i + 1, SENTENCES[i], intended)
        session.refresh_from_db()
        return session


class BeatStartTests(BeatBase):
    def test_start_creates_a_beat_session(self):
        session = self.start()
        self.assertEqual((session.mode, session.total_rounds, session.attempts.count()), ("beat_ai", 5, 0))

    def test_start_again_resumes(self):
        first = self.start()
        self.client.post(reverse("beat_start"))
        self.assertEqual(GameSession.objects.filter(mode="beat_ai").count(), 1)
        self.assertEqual(GameSession.objects.get(mode="beat_ai").pk, first.pk)

    def test_both_modes_can_be_active(self):
        self.start()
        self.client.post(reverse("vibe_start"))
        self.assertEqual(GameSession.objects.filter(status="active").count(), 2)

    def test_hub_lists_both_modes(self):
        response = self.client.get(reverse("play_hub"))
        self.assertContains(response, "Guess the Vibe")
        self.assertContains(response, "Beat the AI")

    def test_start_requires_post(self):
        self.assertEqual(self.client.get(reverse("beat_start")).status_code, 405)

    def test_form_page_loads_without_any_result(self):
        session = self.start()
        response = self.client.get(reverse("beat_attempt", args=[session.pk, 1]))
        self.assertContains(response, "Analyze")
        self.assertNotContains(response, "AI said")

    def test_cannot_skip_ahead(self):
        session = self.start()
        response = self.client.get(reverse("beat_attempt", args=[session.pk, 3]))
        self.assertRedirects(response, reverse("beat_attempt", args=[session.pk, 1]), fetch_redirect_response=False)

    def test_other_players_get_404(self):
        session = self.start()
        other = self.client_class()
        other.post(reverse("welcome"), {"name": "Intruder"})
        self.assertEqual(other.get(reverse("beat_attempt", args=[session.pk, 1])).status_code, 404)
        self.assertEqual(other.post(reverse("beat_submit", args=[session.pk, 1]), {"text": SENTENCES[0], "intended": "positive"}).status_code, 404)
        self.assertEqual(other.get(reverse("beat_results", args=[session.pk])).status_code, 404)


class BeatScoringTests(BeatBase):
    def test_fooled(self):
        session = self.start()
        with patch(PATCH_AI, return_value=fake_ai("negative", 90.0)) as ai:
            response = self.submit(session, 1, SENTENCES[0], "positive")
        attempt = Attempt.objects.get()
        self.assertEqual((attempt.outcome, attempt.points), ("fooled", 20))
        self.assertEqual((attempt.ai_label, attempt.ai_confidence, attempt.intended_label), ("negative", 90.0, "positive"))
        self.assertEqual(attempt.ai_probs["negative"], 90.0)
        ai.assert_called_once_with(SENTENCES[0])
        self.assertRedirects(response, reverse("beat_attempt", args=[session.pk, 1]))
        page = self.client.get(reverse("beat_attempt", args=[session.pk, 1]))
        self.assertContains(page, "The AI was fooled")
        self.assertContains(page, "self-reported")

    def test_confused_when_ai_disagrees_but_is_unsure(self):
        session = self.start()
        with patch(PATCH_AI, return_value=fake_ai("negative", 50.0)):
            self.submit(session, 1, SENTENCES[0], "positive")
        self.assertEqual((Attempt.objects.get().outcome, Attempt.objects.get().points), ("confused", 10))

    def test_agreed_scores_nothing(self):
        session = self.start()
        with patch(PATCH_AI, return_value=fake_ai("positive", 95.0)):
            self.submit(session, 1, SENTENCES[0], "positive")
        self.assertEqual((Attempt.objects.get().outcome, Attempt.objects.get().points), ("agreed", 0))
        session.refresh_from_db()
        self.assertEqual(session.score, 0)

    def test_client_cannot_inject_points_or_outcome(self):
        session = self.start()
        with patch(PATCH_AI, return_value=fake_ai("positive", 95.0)):
            self.submit(session, 1, SENTENCES[0], "positive", points="999", outcome="fooled", score="999", xp="999")
        attempt = Attempt.objects.get()
        self.assertEqual((attempt.outcome, attempt.points), ("agreed", 0))


class BeatValidationTests(BeatBase):
    def test_bad_input_never_reaches_the_model_or_the_database(self):
        session = self.start()
        cases = [
            (SENTENCES[0], "", "intended"),                      # no vibe chosen
            (SENTENCES[0], "angry", "intended"),                 # made-up vibe
            ("too short", "positive", "at least 15 characters"),
            ("Check out www.example.com for more info please", "positive", "No links"),
        ]
        with patch(PATCH_AI, return_value=FOOLED_AI) as ai:
            for text, intended, expected in cases:
                response = self.submit(session, 1, text, intended)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, expected)
            ai.assert_not_called()
        self.assertEqual(Attempt.objects.count(), 0)

    def test_form_keeps_what_the_player_typed_on_error(self):
        session = self.start()
        response = self.submit(session, 1, "too short", "negative")
        self.assertContains(response, "too short")
        self.assertContains(response, "checked")

    def test_same_sentence_cannot_be_used_twice_even_reformatted(self):
        session = self.start()
        with patch(PATCH_AI, return_value=FOOLED_AI):
            self.submit(session, 1, SENTENCES[0])
            response = self.submit(session, 2, SENTENCES[0].upper().replace(",", ""))
        self.assertContains(response, "already tried")
        self.assertEqual(Attempt.objects.count(), 1)

    def test_database_blocks_duplicate_text_for_one_player(self):
        session = GameSession.objects.create(player=self.player, mode="beat_ai", total_rounds=5)
        common = dict(session=session, player=self.player, text="a", text_key="same", intended_label="positive",
                      ai_label="positive", ai_confidence=1.0, outcome="agreed")
        Attempt.objects.create(order=1, **common)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Attempt.objects.create(order=2, **common)

    def test_double_submit_counts_once(self):
        session = self.start()
        with patch(PATCH_AI, return_value=FOOLED_AI):
            self.submit(session, 1, SENTENCES[0])
            self.submit(session, 1, SENTENCES[1])
        self.assertEqual(Attempt.objects.count(), 1)
        self.assertEqual(Attempt.objects.get().text, SENTENCES[0])

    def test_cannot_submit_out_of_order(self):
        session = self.start()
        with patch(PATCH_AI, return_value=FOOLED_AI):
            self.submit(session, 4, SENTENCES[0])
        self.assertEqual(Attempt.objects.count(), 0)

    def test_submit_requires_post(self):
        session = self.start()
        self.assertEqual(self.client.get(reverse("beat_submit", args=[session.pk, 1])).status_code, 405)

    def test_model_failure_is_friendly_and_consumes_nothing(self):
        session = self.start()
        with patch(PATCH_AI, side_effect=RuntimeError("boom")):
            response = self.submit(session, 1, SENTENCES[0])
        self.assertContains(response, "AI model couldn")
        self.assertContains(response, "Oh sure")  # their text is still in the box
        self.assertEqual(Attempt.objects.count(), 0)

    def test_rate_limit(self):
        session = self.start()
        with patch.object(services, "MIN_SECONDS_BETWEEN_ATTEMPTS", 5), patch(PATCH_AI, return_value=FOOLED_AI):
            self.submit(session, 1, SENTENCES[0])
            response = self.submit(session, 2, SENTENCES[1])
        self.assertContains(response, "Slow down")
        self.assertEqual(Attempt.objects.count(), 1)


@patch(PATCH_AI, return_value=FOOLED_AI)
class BeatFinishTests(BeatBase):
    def test_full_match_awards_xp_once_and_leaves_accuracy_alone(self, _ai):
        session = self.play_match(self.start())
        player = GuestPlayer.objects.get()
        self.assertEqual(session.status, GameSession.Status.FINISHED)
        self.assertEqual(session.score, 100)
        self.assertEqual(session.xp_awarded, 105)
        self.assertEqual((player.total_xp - achievement_xp(player), player.games_played, player.daily_streak), (105, 1, 1))
        # self-reported results must not touch the human-labelled stats:
        self.assertEqual((player.answers_given, player.correct_answers, player.highest_score), (0, 0, 0))
        self.assertEqual(XPTransaction.objects.filter(reason="beat_ai_session").count(), 1)

    def test_nothing_more_counts_after_the_match_ends(self, _ai):
        session = self.play_match(self.start())
        xp_after_match = GuestPlayer.objects.get().total_xp
        self.submit(session, 6, "A completely new sentence about something else entirely.")
        self.submit(session, 1, "Yet another brand new sentence to try right now please.")
        self.assertEqual(Attempt.objects.count(), 5)
        self.assertEqual(GuestPlayer.objects.get().total_xp, xp_after_match)

    def test_daily_xp_cap(self, _ai):
        XPTransaction.objects.create(player=self.player, session=None, amount=100, reason="beat_ai_session")
        session = self.play_match(self.start())
        self.assertEqual(session.xp_awarded, 20)  # 120 cap - 100 already earned today
        self.assertEqual(GuestPlayer.objects.get().total_xp, 20 + achievement_xp(self.player))
        page = self.client.get(reverse("beat_results", args=[session.pk]))
        self.assertContains(page, "Daily limit reached")

    def test_cap_fully_used_gives_zero_xp_but_match_still_completes(self, _ai):
        XPTransaction.objects.create(player=self.player, session=None, amount=120, reason="beat_ai_session")
        session = self.play_match(self.start())
        self.assertEqual((session.status, session.xp_awarded), (GameSession.Status.FINISHED, 0))

    def test_results_page_and_level_up(self, _ai):
        GuestPlayer.objects.update(total_xp=50)
        session = self.play_match(self.start())
        self.assertTrue(session.leveled_up)
        page = self.client.get(reverse("beat_results", args=[session.pk]))
        self.assertContains(page, "+105 XP earned")
        self.assertContains(page, "Fooled 5")
        self.assertContains(page, "LEVEL UP")

    def test_last_reveal_links_to_results(self, _ai):
        session = self.play_match(self.start())
        self.assertContains(self.client.get(reverse("beat_attempt", args=[session.pk, 5])), "See final score")

    def test_results_redirect_while_unfinished(self, _ai):
        session = self.start()
        response = self.client.get(reverse("beat_results", args=[session.pk]))
        self.assertRedirects(response, reverse("beat_session", args=[session.pk]), fetch_redirect_response=False)

    def test_reset_progress_deletes_sentences(self, _ai):
        self.play_match(self.start())
        self.client.post(reverse("reset_progress"), {"confirm": "yes"})
        self.assertEqual((Attempt.objects.count(), GameSession.objects.count(), XPTransaction.objects.count()), (0, 0, 0))
        self.assertEqual(GuestPlayer.objects.get().total_xp, 0)
