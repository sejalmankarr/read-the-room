from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from . import levels
from .models import GuestPlayer
from .names import InvalidName, clean_name
from .services import SESSION_KEY, hash_token


class LevelTests(SimpleTestCase):
    def test_level_boundaries(self):
        self.assertEqual(levels.level_for_xp(0), 1)
        self.assertEqual(levels.level_for_xp(99), 1)
        self.assertEqual(levels.level_for_xp(100), 2)
        self.assertEqual(levels.level_for_xp(399), 2)
        self.assertEqual(levels.level_for_xp(400), 3)

    def test_progress(self):
        level, into, needed, pct = levels.level_progress(150)
        self.assertEqual((level, into, needed, pct), (2, 50, 300, 17))

    def test_negative_xp_is_safe(self):
        self.assertEqual(levels.level_for_xp(-5), 1)


class NameTests(SimpleTestCase):
    def test_cleans_whitespace(self):
        self.assertEqual(clean_name("  Vibe   Hunter  "), "Vibe Hunter")

    def test_length_limits(self):
        for bad in ("a", "", "x" * 21):
            with self.assertRaises(InvalidName):
                clean_name(bad)

    def test_bad_characters(self):
        for bad in ("<script>", "hi!!", "a\u202eb", "__", "..", "name@home"):
            with self.assertRaises(InvalidName):
                clean_name(bad)

    def test_blocklist_including_leetspeak(self):
        for bad in ("fuck", "Sh1t", "b1tch"):
            with self.assertRaises(InvalidName):
                clean_name(bad)

    def test_allows_normal_names(self):
        for ok in ("Sejal", "Pikupandu", "vibe_hunter-9", "Zoë"):
            self.assertEqual(clean_name(ok), ok)


class GuestPlayerModelTests(TestCase):
    def test_derived_values(self):
        p = GuestPlayer.objects.create(name="Tester", token_hash="a" * 64, total_xp=150,
                                       answers_given=4, correct_answers=3)
        self.assertEqual(p.level, 2)
        self.assertEqual(p.accuracy_pct, 75)

    def test_accuracy_none_without_answers(self):
        p = GuestPlayer.objects.create(name="Tester", token_hash="b" * 64)
        self.assertIsNone(p.accuracy_pct)

    def test_reset_keeps_name_clears_stats(self):
        p = GuestPlayer.objects.create(name="Keeper", token_hash="c" * 64, total_xp=500,
                                       games_played=5, answers_given=9, correct_answers=7,
                                       highest_score=80, daily_streak=3)
        p.reset_progress()
        p.refresh_from_db()
        self.assertEqual(p.name, "Keeper")
        self.assertEqual((p.total_xp, p.games_played, p.correct_answers, p.highest_score, p.daily_streak),
                         (0, 0, 0, 0, 0))


class GuestFlowTests(TestCase):
    def start(self, name="Sejal"):
        return self.client.post(reverse("welcome"), {"name": name})

    def test_welcome_page_loads(self):
        response = self.client.get(reverse("welcome"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Start playing")

    def test_start_creates_player_and_session(self):
        response = self.start("Sejal")
        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(GuestPlayer.objects.count(), 1)
        self.assertEqual(GuestPlayer.objects.get().name, "Sejal")

    def test_token_is_hashed_and_public_id_not_in_session(self):
        self.start()
        token = self.client.session[SESSION_KEY]
        player = GuestPlayer.objects.get()
        self.assertNotEqual(player.token_hash, token)
        self.assertEqual(player.token_hash, hash_token(token))
        self.assertNotIn(str(player.public_id), str(dict(self.client.session)))
        page = self.client.get(reverse("profile"))
        self.assertNotContains(page, token)

    def test_invalid_name_creates_nobody(self):
        response = self.client.post(reverse("welcome"), {"name": "x"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "between 2 and 20")
        self.assertEqual(GuestPlayer.objects.count(), 0)

    def test_returning_player_is_redirected_and_not_duplicated(self):
        self.start()
        response = self.client.post(reverse("welcome"), {"name": "Another"})
        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(GuestPlayer.objects.count(), 1)
        self.assertRedirects(self.client.get(reverse("welcome")), reverse("dashboard"))

    def test_profile_requires_player_and_remembers_destination(self):
        response = self.client.get(reverse("profile"))
        self.assertRedirects(response, f"{reverse('welcome')}?next=/profile/")

    def test_next_param_cannot_leave_the_site(self):
        response = self.client.post(reverse("welcome"), {"name": "Sejal", "next": "https://evil.example/x"})
        self.assertRedirects(response, reverse("dashboard"))

    def test_next_param_allows_local_paths(self):
        response = self.client.post(reverse("welcome"), {"name": "Sejal", "next": "/analyzer/"})
        self.assertRedirects(response, "/analyzer/")

    def test_stale_session_is_handled_gracefully(self):
        session = self.client.session
        session[SESSION_KEY] = "garbage-token"
        session.save()
        response = self.client.get(reverse("profile"), follow=True)
        self.assertEqual(response.redirect_chain[0][0], f"{reverse('welcome')}?next=%2Fprofile%2F")
        self.assertContains(response, "saved progress (the session expired or was cleared)")
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_rename(self):
        self.start("Old")
        response = self.client.post(reverse("rename"), {"name": "New Name"}, follow=True)
        self.assertEqual(GuestPlayer.objects.get().name, "New Name")
        self.assertContains(response, "Name updated")

    def test_rename_invalid_keeps_old_name(self):
        self.start("Old")
        response = self.client.post(reverse("rename"), {"name": "<b>"}, follow=True)
        self.assertEqual(GuestPlayer.objects.get().name, "Old")
        self.assertContains(response, "letters, numbers")

    def test_rename_requires_post(self):
        self.start()
        self.assertEqual(self.client.get(reverse("rename")).status_code, 405)

    def test_reset_needs_confirmation(self):
        self.start()
        GuestPlayer.objects.update(total_xp=300, games_played=2)
        self.client.post(reverse("reset_progress"), {})
        self.assertEqual(GuestPlayer.objects.get().total_xp, 300)

    def test_reset_with_confirmation(self):
        self.start("Keeper")
        GuestPlayer.objects.update(total_xp=300, games_played=2)
        self.client.post(reverse("reset_progress"), {"confirm": "yes"})
        player = GuestPlayer.objects.get()
        self.assertEqual((player.name, player.total_xp, player.games_played), ("Keeper", 0, 0))

    def test_name_is_escaped_in_pages(self):
        # defence in depth: even if a bad name got into the DB, templates escape it
        self.start()
        GuestPlayer.objects.update(name="<b>hi</b>")
        page = self.client.get(reverse("profile"))
        self.assertNotContains(page, "<b>hi</b>")
        self.assertContains(page, "&lt;b&gt;hi&lt;/b&gt;")

    def test_old_analyzer_still_works_at_new_path(self):
        self.assertEqual(reverse("index"), "/analyzer/")
        self.assertEqual(self.client.get(reverse("index")).status_code, 200)
        self.assertEqual(self.client.get(reverse("history")).status_code, 200)
