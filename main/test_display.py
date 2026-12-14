from types import SimpleNamespace

from bs4 import BeautifulSoup
from django.contrib.auth.models import AnonymousUser, User
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase
from django.urls import reverse

from longturn.views import hello


class NavigationTests(TestCase):
    def home(self, user):
        request = RequestFactory().get(reverse("hello"))
        request.user = user
        return BeautifulSoup(hello(request).content, "html.parser")

    def test_mobile_menu_complements_the_quick_links(self):
        for user, account_link in (
            (AnonymousUser(), "login"),
            (User(username="Player"), "myprofile"),
        ):
            with self.subTest(account=account_link):
                page = self.home(user)
                menu = page.select_one("details.mobile-menu")
                self.assertEqual(menu.find("h3").text, "Account")
                quick = page.select(".topmenu > ul > li:not(.wide) a")
                expected = [reverse(name) for name in ("hello", "game_list", account_link)]
                self.assertEqual([link["href"] for link in quick], expected)
                extra = {link["href"] for link in menu.find_all("a")}
                self.assertFalse(extra.intersection(expected))
                desktop = {link["href"] for link in page.select(".leftpanel a")}
                self.assertEqual(extra.union(expected), desktop)
                self.assertEqual(quick[0].get("aria-current"), "page")

    def test_admin_link_stays_in_both_menus(self):
        page = self.home(User(username="Staff", is_staff=True))
        for selector in (".mobile-menu", ".leftpanel"):
            self.assertIsNotNone(page.select_one(selector).find("a", href=reverse("admin:index")))


class ChartTests(TestCase):
    def test_chart_labels_use_the_latest_turn_even_when_rows_are_unsorted(self):
        values = dict(population=10000, cities=2, trade=10, production=6, units=4, pollution=0)
        rows = [SimpleNamespace(turn=8, units_killed=7, **values),
                SimpleNamespace(turn=3, units_killed=1, **values)]
        html = render_to_string("games/game.html", {
            "game": SimpleNamespace(name="LTTest", has_ended=True),
            "serv": rows,
            "user": AnonymousUser(),
        })
        page = BeautifulSoup(html, "html.parser")
        charts = page.select("figure.chart")
        self.assertEqual(len(charts), 7)
        for chart in charts:
            image = chart.find("img")
            self.assertIn("Turn 8", chart.figcaption.text)
            self.assertTrue(image["alt"])
            self.assertEqual((image["width"], image["height"]), ("650", "300"))
        kills = page.select_one('img[src$="/LTTest/kills.svg"]')
        self.assertTrue(kills.find_parent("figure").figcaption.text.endswith("7"))
