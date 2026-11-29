import math
from types import MappingProxyType, SimpleNamespace
import unittest

from yawsp_app.discovery_ui import DiscoveryRecord
from yawsp_app.netflix_data import (
    Card,
    card_from_discovery,
    card_from_watchlist,
    episode_card,
    episode_search,
    largest_search,
    webshare_card,
)


BASE = "plugin://plugin.video.yawspreloaded/"


class NetflixDataTests(unittest.TestCase):
    def test_discovery_card_preserves_detached_values_and_canonical_actions(self):
        record = DiscoveryRecord(
            media="movie", media_id=42, title="Film Test", original_title="Original Test",
            year=2024, genres=("Drama", "Komedie"), rating=7.25, plot="Příliš žluťoučký",
            art=MappingProxyType({"poster": "https://img/p.jpg", "fanart": "https://img/b.jpg"}),
            search_url=largest_search(BASE, "Film Test"),
            original_search_url=largest_search(BASE, "Original Test"),
        )
        card = card_from_discovery(record)

        self.assertEqual(card.media, "movie")
        self.assertEqual(card.media_id, 42)
        self.assertEqual(card.title, "Film Test")
        self.assertEqual(card.original_title, "Original Test")
        self.assertEqual(card.year, 2024)
        self.assertEqual(card.genres, ("Drama", "Komedie"))
        self.assertEqual(card.rating, 7.25)
        self.assertEqual(card.plot, "Příliš žluťoučký")
        self.assertEqual(card.art["poster"], "https://img/p.jpg")
        self.assertEqual(card.action, "plugin://plugin.video.yawspreloaded/?action=search&what=Film+Test&sort=largest")
        self.assertEqual(card.original_action, "plugin://plugin.video.yawspreloaded/?action=search&what=Original+Test&sort=largest")
        with self.assertRaises(TypeError):
            card.genres[0] = "Changed"
        with self.assertRaises(TypeError):
            card.art["poster"] = "Changed"

    def test_discovery_tv_uses_same_tvshow_media_contract_as_watchlist(self):
        record = DiscoveryRecord(
            media="tv", media_id=201, title="Show", original_title="Show Original",
            year=2023, genres=("Drama",), rating=8.0, plot="Plot",
            art={}, search_url="https://show",
            original_search_url="https://original",
        )
        self.assertEqual(card_from_discovery(record).media, "tvshow")

    def test_specials_zero_season_keeps_episode_and_canonical_search(self):
        card = episode_card(
            {"episode_number": 1, "name": "Special", "vote_average": 9}, 7, 0,
            "Series", episode_search(BASE, "Series", 0, 1),
        )
        self.assertIsNotNone(card)
        self.assertEqual(card.season, 0)
        self.assertTrue(card.action.endswith("what=Series+S00E01"))

    def test_watchlist_normalizes_paths_missing_metadata_unicode_and_nonfinite_numbers(self):
        long_title = "Ž" * 900
        card = card_from_watchlist(
            {
                "id": "42", "name": long_title, "original_name": None,
                "first_air_date": "2023-04-05", "genre_ids": [18, 35],
                "genre_map": {18: "Drama", 35: "Komedie"},
                "overview": None, "vote_average": float("nan"),
                "poster_path": "/poster.jpg", "backdrop_path": "/backdrop.jpg",
            },
            "tv", "plugin://search/tv", original_action="plugin://search/original",
            unknown_title="Neznámý název",
        )
        self.assertEqual(card.title, long_title)
        self.assertEqual(card.original_title, long_title)
        self.assertEqual(card.year, 2023)
        self.assertEqual(card.genres, ("Drama", "Komedie"))
        self.assertEqual(card.rating, 0.0)
        self.assertTrue(math.isfinite(card.rating))
        self.assertEqual(card.art, {
            "poster": "https://image.tmdb.org/t/p/w500/poster.jpg",
            "thumb": "https://image.tmdb.org/t/p/w500/poster.jpg",
            "fanart": "https://image.tmdb.org/t/p/w780/backdrop.jpg",
        })

        fallback = card_from_watchlist(
            {"id": 7, "title": None, "original_title": None, "poster_path": 17,
             "backdrop_path": [], "vote_average": True}, "movie", "",
            unknown_title="Neznámý název",
        )
        self.assertEqual(fallback.title, "Neznámý název")
        self.assertEqual(fallback.year, 0)
        self.assertEqual(fallback.art, {})
        self.assertEqual(fallback.rating, 0.0)

    def test_invalid_media_ids_and_files_are_skipped_not_rendered_as_false_cards(self):
        for value in (None, True, 0, -1, "0", "not-id", [], {}):
            with self.subTest(value=value):
                self.assertIsNone(card_from_watchlist(value, "movie", "unused"))
        self.assertIsNone(card_from_watchlist({"id": True, "title": "Bad"}, "movie", "unused"))
        self.assertIsNone(webshare_card({"name": "missing ident"}, "unused"))
        self.assertIsNone(webshare_card({"ident": "abc", "name": 4}, "unused"))

    def test_episode_has_full_metadata_art_and_exact_series_episode_action(self):
        expected = episode_search(BASE, "Seriál", 2, 7)
        card = episode_card(
            {
                "episode_number": 7, "name": "Pilot",
                "air_date": "2024-03-02", "overview": "Epizoda",
                "vote_average": "8.5", "runtime": 24,
                "still_path": "/still.jpg",
            },
            show_id=88, season=2, series_title="Seriál", action=expected,
        )
        self.assertEqual(card.media, "episode")
        self.assertEqual(card.media_id, 88)
        self.assertEqual(card.title, "Pilot")
        self.assertEqual(card.year, 2024)
        self.assertEqual(card.season, 2)
        self.assertEqual(card.episode, 7)
        self.assertEqual(card.duration, 1440)
        self.assertEqual(card.art, {"thumb": "https://image.tmdb.org/t/p/w300/still.jpg"})
        self.assertEqual(card.action, "plugin://plugin.video.yawspreloaded/?action=search&what=Seri%C3%A1l+S02E07")

    def test_webshare_file_uses_only_valid_detached_file_fields(self):
        card = webshare_card(
            {"ident": "abc", "name": "Film.mkv", "size": "1073741824", "img": "https://img/file.jpg"},
            "plugin://play/abc",
        )
        self.assertEqual(card.media, "file")
        self.assertEqual(card.media_id, "abc")
        self.assertEqual(card.title, "Film.mkv (1.00GB)")
        self.assertEqual(card.rating, 0.0)
        self.assertEqual(card.art, {"thumb": "https://img/file.jpg"})
        self.assertEqual(card.action, "plugin://play/abc")

    def test_webshare_card_separates_exact_unicode_filename_and_safe_size(self):
        filename = "Příliš žluťoučký kůň 😀 … " + "velmi dlouhý název. " * 12 + "1080p.CZ.mkv"
        card = webshare_card(
            {"ident": "unicode-file", "name": filename, "size": "1073741824"},
            "plugin://play/unicode",
        )

        self.assertEqual(card.original_title, filename)
        self.assertEqual(card.title, filename + " (1.00GB)")
        self.assertEqual(card.size_label, "1.00GB")
        for size, expected in ((None, "?"), (0, "?"), ("invalid-size", "invalid-size")):
            with self.subTest(size=size):
                current = webshare_card(
                    {"ident": "size", "name": "File.mkv", "size": size}, "unused",
                )
                self.assertEqual(current.size_label, expected)
        non_file = Card("movie", 1, "Title", "Original", 0, (), 0.0, "", {}, "")
        self.assertEqual(non_file.size_label, "")


if __name__ == "__main__":
    unittest.main()
