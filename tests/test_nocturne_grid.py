import unittest

from yawsp_app.netflix_data import Card, Rail
from yawsp_app.nocturne_grid import (
    GridPlacement,
    build_grid_document,
    clamp_scroll,
    max_scroll,
    move_grid_target,
    page_scroll,
    scroll_to_target,
    visible_blocks,
)


def card(index):
    return Card(
        media="movie", media_id=index, title="Movie {0}".format(index),
        original_title="", year=2024, genres=(), rating=0.0,
        plot="", art={}, action="",
    )


def linear_visible_blocks(document, offset, viewport_top, viewport_bottom):
    placements = []
    for block in document.blocks:
        block_top = block.top - offset
        block_bottom = block_top + block.height
        top = max(block_top, viewport_top)
        bottom = min(block_bottom, viewport_bottom)
        if top < bottom:
            placements.append(GridPlacement(block, top, bottom - top))
    return tuple(placements)


class CountingBlocks:
    def __init__(self, blocks):
        self.blocks = tuple(blocks)
        self.candidates = 0

    def __iter__(self):
        for block in self.blocks:
            self.candidates += 1
            yield block

    def __getitem__(self, index):
        selected = self.blocks[index]
        if isinstance(index, slice):
            self.candidates += len(selected)
        return selected


class GridDocumentTests(unittest.TestCase):
    def test_two_categories_split_six_columns_and_keep_status_source(self):
        rails = (
            Rail("movies", "Movies", tuple(card(index) for index in range(8))),
            Rail("shows", "Shows", status="error", error="Unavailable"),
        )

        document = build_grid_document(rails, hero_bottom=391)

        self.assertEqual(
            [(block.kind, block.section, block.top, block.height) for block in document.blocks],
            [
                ("heading", 0, 391, 20),
                ("cards", 0, 423, 120),
                ("cards", 0, 555, 120),
                ("heading", 1, 687, 20),
                ("status", 1, 719, 120),
            ],
        )
        self.assertEqual(document.blocks[1].card_indices, tuple(range(6)))
        self.assertEqual(document.blocks[2].card_indices, (6, 7))
        self.assertEqual(document.blocks[4].card_indices, ())
        self.assertEqual(
            [tuple(block.top for block in document.section_rows[0])],
            [(423, 555)],
        )
        self.assertEqual(document.content_height, 839)
        self.assertEqual(max_scroll(document, 702, 18), 155)

    def test_explicit_section_mapping_survives_skipped_home_category(self):
        rails = (
            Rail("popular_movies", "Popular", (card(10),)),
            Rail("popular_shows", "Shows", (card(20),)),
        )

        document = build_grid_document(rails, 391, sections=(2, 3))

        self.assertEqual([block.section for block in document.blocks], [2, 2, 3, 3])
        self.assertEqual(document.section_rows[2][0].card_indices, (0,))
        self.assertEqual(move_grid_target(document, 2, 0, "down"), (3, 0))

    def test_file_rows_are_single_items_with_bounded_navigation_and_scroll(self):
        rails = (
            Rail("files", "Files", tuple(card(index) for index in range(12))),
            Rail("broken", "Broken", status="error"),
        )
        document = build_grid_document(rails, hero_bottom=391, sections=(2, 3), file_rows=True)

        rows = [block for block in document.blocks if block.kind == "file_row"]
        self.assertEqual(len(rows), 12)
        self.assertEqual(rows[0].card_indices, (0,))
        self.assertEqual(rows[-1].card_indices, (11,))
        self.assertEqual([row.top for row in rows], [423 + 68 * index for index in range(12)])
        self.assertTrue(all(row.height == 56 for row in rows))
        self.assertEqual(document.section_rows[2], tuple(rows))
        self.assertEqual(document.blocks[-2].kind, "heading")
        self.assertEqual(document.blocks[-1].kind, "status")
        self.assertEqual(document.content_height, 1391)
        self.assertEqual(max_scroll(document, 702, 18), 707)
        self.assertEqual(clamp_scroll(document, -1, 702, 18), 0)
        self.assertEqual(clamp_scroll(document, 9999, 702, 18), 707)

        self.assertEqual(move_grid_target(document, 2, 0, "down"), (2, 1))
        self.assertEqual(move_grid_target(document, 2, 11, "up"), (2, 10))
        self.assertEqual(move_grid_target(document, 2, 5, "left"), (2, 5))
        self.assertEqual(move_grid_target(document, 2, 5, "right"), (2, 5))
        self.assertEqual(move_grid_target(document, 2, 11, "down"), (3, 0))
        self.assertEqual(move_grid_target(document, 3, 0, "up"), (2, 11))
        self.assertEqual(scroll_to_target(document, 2, 11, 0, 60, 702, 18), 525)
        self.assertEqual(scroll_to_target(document, 3, 0, 0, 60, 702, 18), 689)

        first = visible_blocks(document, 374, 60, 702)[0]
        self.assertEqual(first.block.kind, "file_row")
        self.assertEqual((first.top, first.height), (60, 45))

        ordinary = build_grid_document(
            (Rail("files", "Files", tuple(card(index) for index in range(7))),),
            hero_bottom=391, file_rows=False,
        )
        self.assertEqual([block.kind for block in ordinary.blocks], ["heading", "cards", "cards"])

    def test_clamps_negative_oversized_and_short_document_offsets(self):
        document = build_grid_document(
            (Rail("movies", "Movies", tuple(card(index) for index in range(8))),
             Rail("shows", "Shows", status="error")),
            hero_bottom=391,
        )

        self.assertEqual(clamp_scroll(document, -1, 702, 18), 0)
        self.assertEqual(clamp_scroll(document, 999, 702, 18), 155)
        self.assertEqual(clamp_scroll(document, 999, 702, 20), 157)
        self.assertEqual(max_scroll(build_grid_document((), 391), 702, 18), 0)

    def test_visible_blocks_intersect_without_leaking_above_navbar(self):
        document = build_grid_document(
            (Rail("movies", "Movies", tuple(card(index) for index in range(6))),),
            hero_bottom=391,
        )

        placements = visible_blocks(document, offset=332, viewport_top=60, viewport_bottom=702)

        self.assertEqual([placement.block.kind for placement in placements], ["heading", "cards"])
        self.assertEqual((placements[0].top, placements[0].height), (60, 19))
        self.assertEqual((placements[1].top, placements[1].height), (91, 120))
        self.assertEqual(
            visible_blocks(document, offset=10_000, viewport_top=60, viewport_bottom=702),
            (),
        )

    def test_large_file_lookup_processes_only_visible_candidates(self):
        document = build_grid_document(
            (Rail("files", "Files", tuple(card(index) for index in range(1000))),),
            hero_bottom=391,
            file_rows=True,
        )
        counted = CountingBlocks(document.blocks)
        object.__setattr__(document, "blocks", counted)
        bottom_offset = max_scroll(document, 702, 18)

        for offset, expected_visible in ((bottom_offset // 2, 11), (bottom_offset, 10)):
            with self.subTest(offset=offset):
                counted.candidates = 0
                placements = visible_blocks(document, offset, 60, 702)

                self.assertEqual(len(placements), expected_visible)
                self.assertLessEqual(counted.candidates, len(placements))

    def test_visible_blocks_match_linear_geometry_at_all_block_boundaries(self):
        rails = (
            Rail("movies", "Movies", tuple(card(index) for index in range(19))),
            Rail("broken", "Broken", status="error"),
            Rail("shows", "Shows", tuple(card(index + 19) for index in range(13))),
        )

        for file_rows in (False, True):
            document = build_grid_document(rails, 391, file_rows=file_rows)
            for viewport_top, viewport_bottom in ((60, 702), (-72, 834), (60, 60), (702, 60)):
                offsets = {-10_000, -1, 0, 1, 10_000}
                for block in document.blocks:
                    for boundary in (
                        block.top - viewport_top,
                        block.top + block.height - viewport_top,
                        block.top - viewport_bottom,
                        block.top + block.height - viewport_bottom,
                    ):
                        offsets.update((boundary - 1, boundary, boundary + 1))
                for offset in sorted(offsets):
                    with self.subTest(
                        file_rows=file_rows,
                        viewport=(viewport_top, viewport_bottom),
                        offset=offset,
                    ):
                        self.assertEqual(
                            visible_blocks(document, offset, viewport_top, viewport_bottom),
                            linear_visible_blocks(document, offset, viewport_top, viewport_bottom),
                        )


class GridNavigationTests(unittest.TestCase):
    def test_short_last_row_navigation_and_scroll_boundaries(self):
        for count in (8, 14):
            with self.subTest(count=count):
                document = build_grid_document(
                    (Rail("movies", "Movies", tuple(card(index) for index in range(count))),),
                    hero_bottom=391,
                )
                self.assertEqual(move_grid_target(document, 0, 0, "left"), (0, 0))
                self.assertEqual(move_grid_target(document, 0, 5, "right"), (0, 5))
                if count == 8:
                    self.assertEqual(move_grid_target(document, 0, 1, "down"), (0, 7))
                    self.assertEqual(move_grid_target(document, 0, 7, "up"), (0, 1))
                else:
                    self.assertEqual(move_grid_target(document, 0, 6, "down"), (0, 12))
                    self.assertEqual(move_grid_target(document, 0, 12, "up"), (0, 6))
                self.assertEqual(move_grid_target(document, 0, 6, "right"), (0, 7))
                self.assertEqual(move_grid_target(document, 0, 7, "left"), (0, 6))
                self.assertEqual(move_grid_target(document, 0, count - 1, "down"), (0, count - 1))

        document = build_grid_document(
            (Rail("broken", "Broken", status="error"),
             Rail("movies", "Movies", (card(0), card(1), card(2)))),
            hero_bottom=391,
        )
        self.assertEqual(move_grid_target(document, 0, 0, "down"), (1, 0))
        self.assertEqual(move_grid_target(document, 1, 0, "up"), (0, 0))

    def test_navigation_skips_heading_to_nearest_adjacent_category(self):
        document = build_grid_document(
            (Rail("movies", "Movies", tuple(card(index) for index in range(8))),
             Rail("shows", "Shows", tuple(card(index + 8) for index in range(3)))),
            hero_bottom=391,
        )

        self.assertEqual(move_grid_target(document, 0, 7, "down"), (1, 1))
        self.assertEqual(move_grid_target(document, 1, 1, "up"), (0, 7))

    def test_error_status_is_navigable_and_can_be_revealed(self):
        document = build_grid_document(
            (Rail("movies", "Movies", (card(0),)),
             Rail("broken", "Broken", status="error")),
            hero_bottom=391,
        )

        self.assertEqual(move_grid_target(document, 0, 0, "down"), (1, 0))
        self.assertEqual(move_grid_target(document, 1, 0, "up"), (0, 0))
        self.assertEqual(scroll_to_target(document, 1, 0, 0, 60, 702, 18), 5)

    def test_wheel_and_page_scroll_clamps_without_moving_card_identity(self):
        document = build_grid_document(
            (Rail("movies", "Movies", tuple(card(index) for index in range(8))),
             Rail("shows", "Shows", status="error")),
            hero_bottom=391,
        )

        self.assertEqual(page_scroll(document, 0, -132, 60, 702, 18), 0)
        self.assertEqual(page_scroll(document, 0, 132, 60, 702, 18), 132)
        self.assertEqual(page_scroll(document, 132, 660, 60, 702, 18), 155)
        self.assertEqual(page_scroll(document, 155, 132, 60, 702, 18), 155)
        self.assertEqual(page_scroll(document, 155, -660, 60, 702, 18), 0)
        self.assertEqual((document.section_rows[0][0].section, document.section_rows[0][0].card_indices[0]), (0, 0))

    def test_focus_reveal_scrolls_next_category_card_into_viewport(self):
        document = build_grid_document(
            (Rail("movies", "Movies", tuple(card(index) for index in range(8))),
             Rail("shows", "Shows", (card(8), card(9)))),
            hero_bottom=391,
        )

        self.assertEqual(scroll_to_target(document, 1, 1, 0, 60, 702, 18), 137)
        self.assertEqual(scroll_to_target(document, 1, 1, 155, 60, 702, 18), 155)
        self.assertEqual(scroll_to_target(document, 0, 0, 155, 60, 702, 18), 155)
        self.assertEqual(scroll_to_target(document, 0, 0, 155, 60, 222, 18), 321)


if __name__ == "__main__":
    unittest.main()
