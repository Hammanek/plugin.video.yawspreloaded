import unittest

from yawsp_app.netflix_data import Card, Rail
from yawsp_app.nocturne_grid import (
    build_grid_document,
    clamp_scroll,
    max_scroll,
    visible_blocks,
)


def card(index):
    return Card(
        media="movie", media_id=index, title="Movie {0}".format(index),
        original_title="", year=2024, genres=(), rating=0.0,
        plot="", art={}, action="",
    )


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


if __name__ == "__main__":
    unittest.main()
