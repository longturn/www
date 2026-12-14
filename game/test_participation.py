from datetime import datetime, timedelta

from bs4 import BeautifulSoup
from django.contrib.auth.models import AnonymousUser, User
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from longturn.game.models import Game, Joined
from longturn.game.views import game
from longturn.old.models import OldGame


@override_settings(USE_TZ=False)
class ParticipationTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.player = User.objects.create_user(username="Player")
        self.game = Game.objects.create(
            name="LTTest", mode="team game", version="3.1", open=True,
            date_started=datetime.now() + timedelta(days=2),
        )

    def request(self, data=None, user=None, match=None):
        match = match or self.game
        url = reverse("game", args=[match.name])
        request = self.factory.get(url) if data is None else self.factory.post(url, data)
        request.user = user if user is not None else self.player
        return game(request, match.name)

    def page(self, **kwargs):
        response = self.request(**kwargs)
        self.assertEqual(response.status_code, 200)
        return BeautifulSoup(response.content, "html.parser").find("main")

    def test_withdrawal_uses_saved_nation_only(self):
        Joined.objects.create(user=self.player, game=self.game, nation="Finnish")
        page = self.page()
        edit = page.select_one('input[type="text"][name="nation"]')
        edit["value"] = "unfinished edit"
        withdrawal = page.select_one('[name="signout"]').find_parent("form")
        self.assertIsNot(withdrawal, edit.find_parent("form"))
        self.assertEqual(len(page.select("#id_nation")), 1)
        self.assertIsNotNone(withdrawal.select_one('input[type="hidden"][name="nation"]'))
        data = {field["name"]: field.get("value", "") for field in withdrawal.select("input[name]")}
        self.assertEqual(data["nation"], "Finnish")
        self.assertEqual(self.request(data).status_code, 302)
        self.assertFalse(Joined.objects.filter(game=self.game, user=self.player).exists())

    def test_open_checkbox_controls_signup_even_after_start(self):
        self.game.date_started = datetime.now() - timedelta(hours=1)
        self.game.port = 5500
        self.game.open = False
        self.game.save()
        self.assertTrue(self.game.has_started())
        signup = 'a[href="#participation"], input[name="signin"]'
        self.assertFalse(self.page().select(signup))
        self.assertFalse(self.page(user=AnonymousUser()).select("a[href*='?next=']"))
        data = {"signin": "Sign up", "nation": "random"}
        self.request(data)
        self.assertFalse(Joined.objects.filter(game=self.game).exists())

        self.game.open = True
        self.game.save()
        self.assertEqual(len(self.page().select(signup)), 2)
        self.assertEqual(self.request(data).status_code, 302)
        self.assertTrue(Joined.objects.filter(game=self.game, user=self.player).exists())

    def test_admin_links_do_not_replace_signup(self):
        self.player.is_staff = True
        page = self.page()
        self.assertIsNotNone(page.find("a", href=self.game.admin_url))
        self.assertIsNotNone(page.find("a", href=self.game.joined_url))
        self.assertIsNotNone(page.find("a", href="#participation"))

    def test_guest_login_returns_to_open_game(self):
        url = reverse("login") + "?next=" + reverse("game", args=[self.game.name])
        page = self.page(user=AnonymousUser())
        self.assertIsNotNone(page.find("a", href=url))
        self.assertFalse(page.select('input[name="signin"]'))

    def test_confirmation_respects_admin_period_and_open_flag(self):
        joined = Joined.objects.create(user=self.player, game=self.game)
        self.game.date_started = datetime.now() + timedelta(days=4, hours=12)
        self.game.confirm_period = 3
        self.game.save()
        self.assertFalse(self.page().select('[name="confirm"]'))
        self.game.confirm_period = 5
        self.game.save()
        self.assertTrue(self.page().select('[name="confirm"]'))
        self.assertEqual(self.request({"confirm": "confirm"}).status_code, 302)
        joined.refresh_from_db()
        self.assertTrue(joined.confirmed)
        self.assertFalse(self.page().select('[name="confirm"]'))

        self.game.open = False
        self.game.save()
        page = self.page()
        self.assertFalse(page.select('[name="signin"], [name="signout"], [name="confirm"]'))
        self.assertTrue(page.select('[name="delegate"]'))
        self.request({"signout": "Sign out", "nation": "random"})
        self.assertTrue(Joined.objects.filter(pk=joined.pk).exists())

    def test_finished_and_historical_games_have_no_signup(self):
        self.game.date_ended = datetime.now()
        self.game.save()
        old = OldGame.objects.create(name="LTArchive", mode="team game", version="2.1")
        for match in (self.game, old):
            with self.subTest(match=match.name):
                self.assertFalse(self.page(match=match).select('a[href="#participation"], form'))
