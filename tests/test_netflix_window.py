import unittest
from unittest import mock
import xml.etree.ElementTree as ET

from yawsp_app.netflix_data import Card, Rail, episode_search, largest_search
from yawsp_app.netflix_window import create_window
from yawsp_app.webshare_operations import SearchResult


BASE = "plugin://plugin.video.yawspreloaded/"


def media_card(media_id, title, media="movie", action=None):
    return Card(
        media=media, media_id=media_id, title=title, original_title=title + " Original",
        year=2024, genres=("Drama",), rating=8.4, plot="Plot for " + title,
        art={"poster": "poster-" + str(media_id), "thumb": "thumb-" + str(media_id), "fanart": "backdrop-" + str(media_id)},
        action=action or ("plugin://show" if media == "tvshow" else largest_search(BASE, title)),
        original_action=largest_search(BASE, title + " Original"),
        season=1 if media == "season" else 0, episode=4 if media == "season" else 0,
    )


class Addon:
    def __init__(self):
        self.settings = {"tmdb_api_key": "key", "tmdb_access_token": "session", "tmdb_account_id": "42", "tmdb_sort": "0", "tmdb_hide_unreleased": "false"}

    def getAddonInfo(self, key):
        return {"name": "YAWsP", "path": "C:\\addon"}.get(key, "")

    def getSetting(self, key):
        return self.settings.get(key, "")

    def getLocalizedString(self, string_id):
        return {
            30421: "Filmy", 30422: "Seriály", 30418: "Můj seznam", 30450: "Domů",
            30201: "Hledat", 30202: "Fronta", 30203: "Historie", 30204: "Nastavení",
            30438: "Obnovit", 30452: "Najít na Webshare", 30415: "Trailer", 30414: "Původní název",
            30416: "Zhlédnuto", 30456: "Zobrazit vše", 30457: "Žádné tituly",
            30448: "Načítám", 30402: "Chyba", 30408: "Neznámý název", 30410: "Sezóna {0}",
            30440: "Žádné výsledky", 30458: "Přehrát", 30205: "Nové hledání",
            30211: "Informace", 30213: "Odebrat z historie", 30212: "Stáhnout",
            30214: "Přidat do fronty", 30215: "Odebrat z fronty",
        }.get(string_id, str(string_id))


class ListItem:
    def __init__(self, label="", path=""):
        self.label, self.path, self.art, self.properties = label, path, {}, {}

    def setArt(self, values):
        self.art.update(values)

    def setProperty(self, key, value):
        self.properties[key] = value


class Control:
    def __init__(self, control_id):
        self.control_id, self.items, self.selected = control_id, [], -1
        self.label, self.image, self.visible, self.enabled = "", "", True, True

    def reset(self):
        self.items = []

    def addItems(self, values):
        self.items.extend(values)
        if len(self.items) and self.selected < 0:
            self.selected = 0

    def size(self):
        return len(self.items)

    def selectItem(self, index):
        self.selected = index

    def getSelectedPosition(self):
        return self.selected

    def setLabel(self, value):
        self.label = value

    def setImage(self, value, *args):
        self.image = value

    def setVisible(self, value):
        self.visible = value

    def setPosition(self, x, y):
        self.position = (x, y)

    def setEnabled(self, value):
        self.enabled = value

    def setText(self, value):
        self.label = value


class WindowXML:
    def __init__(self, *args):
        self.controls = {}
        self.focus = None
        self.closed_by_kodi = 0
        self.close_count = 0

    def getControl(self, control_id):
        return self.controls.setdefault(control_id, Control(control_id))

    def setFocusId(self, control_id):
        self.focus = control_id
        self.onFocus(control_id)

    def getFocusId(self):
        return self.focus

    def doModal(self):
        self.onInit()

    def close(self):
        self.closed_by_kodi += 1

    def clearList(self):
        pass


class Providers:
    def __init__(self):
        self.calls = []
        self.watched = []
        self.watchlist_values = [media_card(1, "Alpha"), media_card(2, "Beta")]
        self.show_values = [media_card(3, "Series", "tvshow")]

    def read_watchlist_preview(self, category):
        self.calls.append(("preview", category))
        values = self.watchlist_values if category == "movies" else self.show_values
        return Rail("watchlist_" + category, category, values, status="cache")

    def load_discovery(self, source, retry_generation=0):
        self.calls.append(("discover", source))
        media = "tvshow" if "shows" in source else "movie"
        values = [media_card(10, "Discovery " + media, media)]
        return Rail(source, source, values, status="content")

    def open_watchlist(self, category, manual_refresh=False):
        self.calls.append(("watchlist", category, manual_refresh))
        values = self.watchlist_values if category == "movies" else self.show_values
        return Rail("watchlist_" + category, category, tuple(values), status="content")

    def open_seasons(self, show_id, category="shows"):
        self.calls.append(("seasons", show_id))
        return (media_card(show_id, "Season", "season", "plugin://season"),)

    def open_episodes(self, show_id, season, title):
        self.calls.append(("episodes", show_id, season, title))
        return (media_card(show_id, "Pilot", "episode", episode_search(BASE, title, season, 4)),)

    def mark_watched(self, media_id, category):
        self.watched.append(media_id)
        self.watchlist_values = [value for value in self.watchlist_values if value.media_id != media_id]
        return self.open_watchlist(category)

    def webshare_search(self, what, offset=0, category=None, sort=None):
        self.calls.append(("webshare", what, offset, category, sort))
        result = media_card(90, "Webshare result", "file", "plugin://file")
        return SearchResult((result,), 1, None, None)


class NativeWindowTests(unittest.TestCase):
    def setUp(self):
        self.xbmc = mock.Mock()
        self.xbmcgui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        self.providers = Providers()
        self.window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)

    def test_home_has_six_rails_and_lazy_only_first_public_category(self):
        self.window.doModal()
        self.assertEqual(len(self.window.controller.rails), 6)
        self.assertEqual(self.providers.calls.count(("discover", "popular_movies")), 1)
        self.assertNotIn(("discover", "popular_shows"), self.providers.calls)
        self.assertEqual(self.window.hero.title, "Alpha")
        self.assertEqual(self.window.getControl(1002).label, "Alpha")
        self.assertIn("backdrop-1", self.window.getControl(1001).image)
        self.assertEqual(self.window.getControl(5001).size(), 2)

    def test_horizontal_navigation_changes_hero_without_duplicate_catalog_calls(self):
        self.window.doModal()
        self.window.getControl(5001).selectItem(1)
        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual(self.window.hero.title, "Beta")
        self.assertEqual(self.window.getControl(1002).label, "Beta")
        self.assertEqual(self.window.getControl(1001).image, "backdrop-2")
        self.assertEqual(self.providers.calls.count(("discover", "popular_movies")), 1)

    def test_native_select_action_opens_the_same_detail_as_click(self):
        self.window.doModal()
        self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertEqual(self.window.screen, "detail")
        self.assertEqual(self.window.getControl(1002).label, "Alpha")
        self.assertFalse(self.window.closed_by_kodi)

    def test_detail_and_original_action_never_auto_plays_media(self):
        self.window.doModal()
        self.window.onClick(5001)
        self.assertFalse(self.window.closed_by_kodi)
        self.assertEqual(self.window.screen, "detail")
        self.assertEqual(self.window.getControl(1002).label, "Alpha")
        self.window.onClick(1006)
        self.assertIn(("webshare", "Alpha Original", 0, None, "largest"), self.providers.calls)
        self.assertEqual(self.window.screen, "files")
        self.assertFalse(self.window.closed_by_kodi)
        self.assertIsNone(self.window.destination)

    def test_primary_detail_action_uses_largest_search_and_watched_refreshes(self):
        self.window.doModal()
        self.window.onClick(5001)
        self.window.onClick(1005)
        self.assertIn(("webshare", "Alpha", 0, None, "largest"), self.providers.calls)
        self.window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)
        self.window.doModal()
        self.window.onClick(5001)
        self.window.onClick(1007)
        self.assertIn(1, self.providers.watched)

    def test_show_opens_seasons_then_canonical_episode_search(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.assertIsNone(self.window.destination)
        self.window.onClick(5001)
        self.window.onClick(1005)
        self.assertIn(("webshare", "Season Original S01E04", 0, None, None), self.providers.calls)
        self.assertEqual(self.window.screen, "files")
        self.assertFalse(self.window.closed_by_kodi)

    def test_season_and_episode_heroes_update_without_native_focus_callback(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.assertEqual(self.window.getControl(1002).label, "Season")
        self.window.onClick(5001)
        self.assertEqual(self.window.getControl(1002).label, "Pilot")

    def test_back_from_episodes_restores_season_state(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "episodes")
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "seasons")
        self.assertEqual(self.window.controller.rails[0].key, "seasons")
        self.assertEqual(self.window.getControl(1002).label, "Season")

    def test_error_rail_can_be_retried_without_pretending_cached_success(self):
        original_load = self.providers.load_discovery
        failing = {"once": True}
        attempts = []

        def load(source, retry_generation=0):
            attempts.append(source)
            if source == "popular_movies" and failing.pop("once", False):
                return Rail(source, source, status="error", error="offline")
            return original_load(source)

        self.providers.load_discovery = load
        self.window.doModal()
        self.assertTrue(any(rail.status == "error" for rail in self.window.controller.rails))
        self.window.onClick(5003)
        self.assertEqual(attempts.count("popular_movies"), 2)
        self.assertEqual(self.window.getControl(5003).size(), 1)

    def test_error_rail_retry_and_back_have_single_close(self):
        self.window.doModal()
        for _ in range(2):
            self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.closed_by_kodi, 1)
        self.assertTrue(self.window.closed)


class ResourceShapeTests(unittest.TestCase):
    def test_cards_have_readable_titles_fallback_art_and_visible_rails(self):
        from pathlib import Path
        resources = Path(__file__).resolve().parents[1] / "resources/skins/default"
        root = ET.parse(str(resources / "720p/NetflixHome.xml")).getroot()
        self.assertTrue((resources / "media/poster-empty.png").is_file())
        self.assertTrue((resources / "media/card-shade.png").is_file())
        self.assertTrue((resources / "media/hero-shade.png").is_file())
        backdrop = root.find(".//control[@id='1001']")
        self.assertEqual(backdrop.findtext("width"), "1280")
        self.assertEqual(backdrop.findtext("height"), "720")
        first_rail = root.find(".//control[@id='5001']")
        second_title = root.find(".//control[@id='5102']")
        first_label = first_rail.find("focusedlayout").find("control[@type='label']")
        first_label_bottom = int(first_rail.findtext("posy")) + int(first_label.findtext("posy")) + 16
        self.assertGreaterEqual(int(second_title.findtext("posy")) - first_label_bottom, 12)
        for control_id in range(5001, 5007):
            control = root.find(".//control[@id='{0}']".format(control_id))
            if control.findtext("visible") != "false":
                self.assertLessEqual(int(control.findtext("posy")) + int(control.findtext("height")), 720)
            for layout_name in ("itemlayout", "focusedlayout"):
                layout = control.find(layout_name)
                labels = layout.findall("control[@type='label']")
                self.assertTrue(any(label.findtext("label") == "$INFO[ListItem.Label]" for label in labels))
                poster = next(image for image in layout.findall("control[@type='image']") if "poster-empty.png" in (image.findtext("texture") or ""))
                self.assertGreater(int(poster.findtext("width")), int(poster.findtext("height")))
                self.assertEqual(layout.get("width"), "202")
                self.assertTrue(any("card-shade.png" in (image.findtext("texture") or "") for image in layout.findall("control[@type='image']")))

    def test_all_nocturne_rails_are_independent_horizontal_lists(self):
        from pathlib import Path
        root = ET.parse(str(Path(__file__).resolve().parents[1] / "resources/skins/default/720p/NetflixHome.xml")).getroot()
        for control_id in range(5001, 5007):
            controls = root.findall(".//control[@id='{0}']".format(control_id))
            self.assertEqual(len(controls), 1)
            self.assertEqual(controls[0].findtext("orientation"), "horizontal")
            self.assertIn(controls[0].get("type"), ("list", "panel", "wraplist", "fixedlist"))


if __name__ == "__main__":
    unittest.main()
