import unittest

from yawsp_app.local_media import ParsedMedia, normalize_media_title, parse_media_path


class LocalMediaParsingTests(unittest.TestCase):
    def test_movie_names_and_parent_fallback(self):
        cases = (
            ("Filmy/Oppenheimer.2023.1080p.BluRay.x264.mkv", ParsedMedia("movie", "Oppenheimer", 2023)),
            ("Dune Part Two (2024)/movie.mkv", ParsedMedia("movie", "Dune Part Two", 2024)),
            ("Příliš žluťoučký.avi", ParsedMedia("movie", "Příliš žluťoučký", 0)),
            ("Blade Runner 2049 (2017).mkv", ParsedMedia("movie", "Blade Runner 2049", 2017)),
        )
        for path, expected in cases:
            with self.subTest(path=path):
                self.assertEqual(expected, parse_media_path(path, 2026))

    def test_standalone_czdab_is_ignored_without_changing_real_titles(self):
        cases = (
            ("Clayface CZdab.mkv", ParsedMedia("movie", "Clayface", 0)),
            ("Clayface CZdabing 2026.mkv", ParsedMedia("movie", "Clayface", 2026)),
            ("Clayface.cz-dab.2026.mkv", ParsedMedia("movie", "Clayface", 2026)),
            ("Clayface.CZ dab.mkv", ParsedMedia("movie", "Clayface", 0)),
            ("CZdabova.mkv", ParsedMedia("movie", "CZdabova", 0)),
        )
        for path, expected in cases:
            with self.subTest(path=path):
                self.assertEqual(expected, parse_media_path(path, 2026))

    def test_episode_patterns_and_grouping_values(self):
        cases = (
            ("Show.S01E02.1080p.mkv", ParsedMedia("episode", "Show", 0, 1, 2)),
            ("Dark/1x02 - Lies.mkv", ParsedMedia("episode", "Dark", 0, 1, 2)),
            ("Shogun/Season 01/Shogun.S01E02.1080p.mkv", ParsedMedia("episode", "Shogun", 0, 1, 2)),
            ("Specials/Show.S00E01.mkv", ParsedMedia("episode", "Show", 0, 0, 1)),
            ("Dark.S01E02/episode.mkv", ParsedMedia("episode", "Dark", 0, 1, 2)),
        )
        for path, expected in cases:
            with self.subTest(path=path):
                self.assertEqual(expected, parse_media_path(path, 2026))

    def test_title_numbers_and_ambiguous_episode_tokens(self):
        self.assertEqual(
            ParsedMedia("episode", "1923", 0, 1, 2),
            parse_media_path("1923.S01E02.mkv", 2026),
        )
        self.assertEqual(
            ParsedMedia("movie", "2001 A Space Odyssey", 1968),
            parse_media_path("2001 A Space Odyssey (1968).mkv", 2026),
        )
        self.assertEqual(
            ParsedMedia("episode", "Show", 0, 1, 2),
            parse_media_path("Show.S01E02E03.mkv", 2026),
        )
        self.assertEqual(
            "movie", parse_media_path("Some 2x4 wood.mkv", 2026).media
        )

    def test_generic_values_never_raise_and_normalize(self):
        self.assertEqual(ParsedMedia("movie", ""), parse_media_path("", 2026))
        self.assertEqual(ParsedMedia("movie", "movie"), parse_media_path("movie.mkv", 2026))
        self.assertEqual("prilis zlutoucky", normalize_media_title(" Příliš_Žluťoučký "))
        self.assertEqual("怪獣8号", normalize_media_title("怪獣8号"))
        self.assertEqual("오징어 게임", normalize_media_title("오징어 게임"))
        self.assertEqual("привет мир", normalize_media_title("Привет.Мир"))


if __name__ == "__main__":
    unittest.main()
