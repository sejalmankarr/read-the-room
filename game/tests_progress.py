"""Step 6 tests: achievements, leaderboard, dashboard."""
from datetime import timedelta
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from players.models import GuestPlayer

from . import achievements, leaderboard, scoring, services
from .models import GameSession, PlayerAchievement, Question, Round, XPTransaction

PATCH_AI = "game.services.analyze_text_full"
POSITIVE_AI = {"label": "positive", "score": 90.0, "probs": {"positive": 90.0, "neutral": 6.0, "negative": 4.0}}
FOOLED_AI = {"label": "negative", "score": 90.0, "probs": {"positive": 4.0, "neutral": 6.0, "negative": 90.0}}
WORDS = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet"]


def make_player(name, xp=0, games=1, best=0):
    n = GuestPlayer.objects.count()
    return GuestPlayer.objects.create(name=name, token_hash=f"{n + 1000:064d}", total_xp=xp,
                                      games_played=games, highest_score=best)


# ------------------------------------------------------------------ pure logic
class AchievementRulesTests(SimpleTestCase):
    def test_definitions_are_sane(self):
        codes = [a.code for a in achievements.ACHIEVEMENTS]
        self.assertEqual(len(codes), len(set(codes)))
        for a in achievements.ACHIEVEMENTS:
            self.assertGreater(a.target, 0)
            self.assertGreater(a.xp, 0)
            self.assertTrue(a.name and a.description and a.icon)

    def test_ai_breaker_rule_is_stated_clearly(self):
        text = achievements.BY_CODE["ai_breaker"].description
        self.assertIn("60%", text)
        self.assertIn("self-reported", text)

    def test_newly_earned(self):
        got = {a.code for a in achievements.newly_earned({"games_played": 1}, set())}
        self.assertEqual(got, {"first_game"})
        self.assertEqual(achievements.newly_earned({"games_played": 1}, {"first_game"}), [])
        many = {a.code for a in achievements.newly_earned({"games_played": 10}, set())}
        self.assertEqual(many, {"first_game", "regular"})

    def test_progress_is_capped(self):
        a = achievements.BY_CODE["emotion_expert"]
        self.assertEqual(achievements.progress(a, {"correct_answers": 4}), (4, 10, 40))
        self.assertEqual(achievements.progress(a, {"correct_answers": 99}), (10, 10, 100))
        self.assertEqual(achievements.progress(a, {}), (0, 10, 0))


class CurrentStreakTests(SimpleTestCase):
    def test_stale_streak_counts_as_zero(self):
        today = timezone.localdate()
        self.assertEqual(GuestPlayer(daily_streak=5, last_played_on=today).current_streak, 5)
        self.assertEqual(GuestPlayer(daily_streak=5, last_played_on=today - timedelta(days=1)).current_streak, 5)
        self.assertEqual(GuestPlayer(daily_streak=5, last_played_on=today - timedelta(days=2)).current_streak, 0)
        self.assertEqual(GuestPlayer(daily_streak=5, last_played_on=None).current_streak, 0)


# --------------------------------------------------------------------- database
class ProgressBase(TestCase):
    def setUp(self):
        patcher = patch.object(services, "MIN_SECONDS_BETWEEN_ATTEMPTS", 0)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client.post(reverse("welcome"), {"name": "Tester"})
        self.player = GuestPlayer.objects.get()

    def fresh(self):
        return GuestPlayer.objects.get(pk=self.player.pk)

    def codes(self):
        return set(PlayerAchievement.objects.filter(player=self.player).values_list("code", flat=True))

    def play_vibe(self, correct=True):
        self.client.post(reverse("vibe_start"))
        session = GameSession.objects.get(player=self.player, mode="vibe", status="active")
        with patch(PATCH_AI, return_value=POSITIVE_AI):
            for r in session.rounds.select_related("question").order_by("order"):
                truth = r.question.correct_label
                guess = truth if correct else next(l for l in scoring.LABELS if l != truth)
                self.client.post(reverse("vibe_answer", args=[session.pk, r.order]), {"guess": guess})
        session.refresh_from_db()
        return session

    def play_beat(self, sentences):
        self.client.post(reverse("beat_start"))
        session = GameSession.objects.get(player=self.player, mode="beat_ai", status="active")
        with patch(PATCH_AI, return_value=FOOLED_AI):
            for i, text in enumerate(sentences, start=1):
                self.client.post(reverse("beat_submit", args=[session.pk, i]), {"text": text, "intended": "positive"})
        session.refresh_from_db()
        return session


class AchievementUnlockTests(ProgressBase):
    def test_first_game_unlocks_once_and_pays_once(self):
        session = self.play_vibe(correct=False)
        pa = PlayerAchievement.objects.get(player=self.player, code="first_game")
        self.assertEqual((pa.session_id, pa.xp_awarded), (session.pk, 10))
        ledger = XPTransaction.objects.get(player=self.player, reason="achievement", detail="first_game")
        self.assertEqual(ledger.amount, 10)
        paid = PlayerAchievement.objects.filter(player=self.player).aggregate(t=Sum("xp_awarded"))["t"]
        self.assertEqual(self.fresh().total_xp, session.xp_awarded + paid)

        self.play_vibe(correct=False)  # second game: nothing to unlock again
        self.assertEqual(PlayerAchievement.objects.filter(code="first_game").count(), 1)
        self.assertEqual(XPTransaction.objects.filter(detail="first_game").count(), 1)

    def test_only_what_was_earned_unlocks(self):
        self.play_vibe(correct=False)
        self.assertEqual(self.codes(), {"first_game"})

    def test_perfect_game_unlocks_the_vibe_badges(self):
        self.play_vibe(correct=True)
        self.assertTrue({"first_game", "emotion_expert", "perfect_read", "human_wins"} <= self.codes())

    def test_database_blocks_duplicate_claims(self):
        self.play_vibe(correct=False)
        with self.assertRaises(IntegrityError), transaction.atomic():
            PlayerAchievement.objects.create(player=self.player, code="first_game", xp_awarded=999)

    def test_awarding_again_changes_nothing(self):
        session = self.play_vibe(correct=True)
        xp_before, count_before = self.fresh().total_xp, PlayerAchievement.objects.count()
        for _ in range(2):
            with transaction.atomic():
                services.award_achievements(GuestPlayer.objects.select_for_update().get(pk=self.player.pk), session)
        self.assertEqual(self.fresh().total_xp, xp_before)
        self.assertEqual(PlayerAchievement.objects.count(), count_before)

    def test_streak_master_after_seven_days(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        GuestPlayer.objects.update(daily_streak=6, last_played_on=yesterday)
        self.play_vibe(correct=False)
        self.assertEqual(self.fresh().daily_streak, 7)
        self.assertIn("streak_master", self.codes())

    def test_level_3_badge(self):
        GuestPlayer.objects.update(total_xp=395)
        self.play_vibe(correct=False)
        self.assertGreaterEqual(self.fresh().level, 3)
        self.assertIn("level_3", self.codes())

    def test_sarcasm_and_slang_badges_count_correct_category_answers(self):
        session = GameSession.objects.create(player=self.player, mode="vibe", status="finished", total_rounds=10)
        sarcasm = list(Question.objects.filter(category="sarcasm")[:5])
        slang = list(Question.objects.filter(category="slang")[:5])
        for i, q in enumerate(sarcasm + slang, start=1):
            Round.objects.create(session=session, question=q, order=i, guess=q.correct_label,
                                 is_correct=True, ai_label="positive", points=10)
        with transaction.atomic():
            services.award_achievements(GuestPlayer.objects.select_for_update().get(pk=self.player.pk), session)
        self.assertTrue({"sarcasm_detector", "slang_fluent"} <= self.codes())

    def test_ai_breaker_needs_ten_fooled_sentences(self):
        sentences = [f"Truly {w} moments make me feel absolutely thrilled today" for w in WORDS]
        self.play_beat(sentences[:5])
        self.assertNotIn("ai_breaker", self.codes())
        self.play_beat(sentences[5:])
        self.assertIn("ai_breaker", self.codes())

    def test_results_page_shows_new_achievements(self):
        session = self.play_vibe(correct=False)
        page = self.client.get(reverse("vibe_results", args=[session.pk]))
        self.assertContains(page, "achievement_unlocked.exe")
        self.assertContains(page, "First Guess")

    def test_reset_removes_achievements(self):
        self.play_vibe(correct=True)
        self.client.post(reverse("reset_progress"), {"confirm": "yes"})
        self.assertEqual(PlayerAchievement.objects.count(), 0)
        self.assertEqual(self.fresh().total_xp, 0)

    def test_achievements_page(self):
        page = self.client.get(reverse("achievements"))
        self.assertContains(page, "0 of 10 unlocked")
        self.assertContains(page, "AI Breaker")
        self.assertContains(page, "0 / 10")
        self.play_vibe(correct=False)
        page = self.client.get(reverse("achievements"))
        self.assertContains(page, "1 of 10 unlocked")
        self.assertContains(page, "Unlocked")


class DashboardTests(ProgressBase):
    def test_requires_a_player(self):
        self.client.cookies.clear()
        self.assertRedirects(self.client.get(reverse("dashboard")), f"{reverse('welcome')}?next=/dashboard/")

    def test_new_player_dashboard(self):
        page = self.client.get(reverse("dashboard"))
        self.assertContains(page, "Welcome back, Tester!")
        self.assertContains(page, "No games yet")
        self.assertContains(page, 'href="/leaderboard/"')

    def test_dashboard_after_a_game(self):
        self.play_vibe(correct=True)
        page = self.client.get(reverse("dashboard"))
        self.assertNotContains(page, "No games yet")
        self.assertContains(page, "Guess the Vibe")
        self.assertContains(page, "4 of 10 unlocked")
        self.assertContains(page, "Your rank")

    def test_welcome_goes_to_the_dashboard_for_existing_players(self):
        self.assertRedirects(self.client.get(reverse("welcome")), reverse("dashboard"))


class LeaderboardTests(ProgressBase):
    def test_empty_board(self):
        page = self.client.get(reverse("leaderboard"))
        self.assertContains(page, "Nobody is ranked yet")
        self.assertContains(page, "Finish a game to get on the leaderboard")

    def test_requires_a_player(self):
        self.client.cookies.clear()
        self.assertEqual(self.client.get(reverse("leaderboard")).status_code, 302)

    def test_ordered_by_xp_and_unranked_players_hidden(self):
        make_player("Alphaman", xp=500, best=40)
        make_player("Bravoman", xp=900, best=10)
        make_player("Ghostly", xp=5000, games=0)  # never finished a game
        text = self.client.get(reverse("leaderboard")).content.decode()
        self.assertLess(text.index("Bravoman"), text.index("Alphaman"))
        self.assertNotIn("Ghostly", text)

    def test_ranking_tie_breaks(self):
        low = make_player("Lowbest", xp=100, best=50)
        high = make_player("Highbest", xp=100, best=80)
        self.assertEqual((leaderboard.rank_of(high), leaderboard.rank_of(low)), (1, 2))
        first = make_player("Joinedfirst", xp=300, best=60)
        second = make_player("Joinedsecond", xp=300, best=60)
        self.assertLess(leaderboard.rank_of(first), leaderboard.rank_of(second))

    def test_rank_is_none_before_the_first_game(self):
        self.assertIsNone(leaderboard.rank_of(self.player))
        GuestPlayer.objects.update(games_played=1)
        self.assertEqual(leaderboard.rank_of(self.fresh()), 1)

    def test_shows_my_rank_and_highlights_me(self):
        make_player("Rival", xp=900)
        GuestPlayer.objects.filter(pk=self.player.pk).update(games_played=1, total_xp=100)
        page = self.client.get(reverse("leaderboard"))
        self.assertContains(page, "Your rank: #2 of 2")
        self.assertContains(page, "row--me")

    def test_only_names_and_stats_are_public(self):
        other = make_player("Publicname", xp=10)
        page = self.client.get(reverse("leaderboard")).content.decode()
        self.assertIn("Publicname", page)
        self.assertNotIn(str(other.public_id), page)
        self.assertNotIn(self.client.session["player_token"], page)

    def test_names_are_escaped(self):
        make_player("<b>x</b>", xp=10)
        page = self.client.get(reverse("leaderboard")).content.decode()
        self.assertNotIn("<b>x</b>", page)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", page)

    def test_player_outside_the_top_50_still_sees_their_rank(self):
        GuestPlayer.objects.bulk_create(
            [GuestPlayer(name=f"P{i}", token_hash=f"{i + 5000:064d}", total_xp=1000 + i, games_played=1) for i in range(50)]
        )
        GuestPlayer.objects.filter(pk=self.player.pk).update(games_played=1, total_xp=10)
        page = self.client.get(reverse("leaderboard"))
        self.assertContains(page, "Your rank: #51 of 51")
        self.assertContains(page, "outside the top 50")
        self.assertEqual(len(leaderboard.top_players()), 50)

    def test_game_updates_the_board(self):
        self.play_vibe(correct=True)
        self.assertEqual(leaderboard.rank_of(self.fresh()), 1)
        self.assertContains(self.client.get(reverse("leaderboard")), "Tester")
