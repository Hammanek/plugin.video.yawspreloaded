"""Pure visual geometry for the vertically scrolling Nocturne card grid."""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from types import MappingProxyType


CARD_COLUMNS = 6
HEADING_HEIGHT = 20
CARD_ROW_HEIGHT = 120
FILE_ROW_HEIGHT = 56
BLOCK_GAP = 12


@dataclass(frozen=True)
class GridBlock:
    kind: str
    section: int
    card_indices: tuple
    top: int
    height: int


@dataclass(frozen=True)
class GridPlacement:
    block: GridBlock
    top: int
    height: int


@dataclass(frozen=True)
class GridDocument:
    blocks: tuple
    content_height: int
    section_rows: object
    _block_tops: tuple = field(init=False, repr=False, compare=False)
    _block_bottoms: tuple = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        blocks = tuple(self.blocks)
        object.__setattr__(self, "blocks", blocks)
        object.__setattr__(self, "_block_tops", tuple(block.top for block in blocks))
        object.__setattr__(self, "_block_bottoms", tuple(block.top + block.height for block in blocks))
        object.__setattr__(
            self,
            "section_rows",
            MappingProxyType({
                section: tuple(rows)
                for section, rows in self.section_rows.items()
            }),
        )


def build_grid_document(rails, hero_bottom, sections=None, file_rows=False):
    rails = tuple(rails)
    section_ids = tuple(range(len(rails))) if sections is None else tuple(sections)
    if len(section_ids) != len(rails):
        raise ValueError("grid section identity count must match rails")
    blocks = []
    section_rows = {}
    top = hero_bottom
    for section, rail in zip(section_ids, rails):
        blocks.append(GridBlock("heading", section, (), top, HEADING_HEIGHT))
        top += HEADING_HEIGHT + BLOCK_GAP
        rows = []
        if file_rows:
            for card_index in range(len(rail.cards)):
                block = GridBlock("file_row", section, (card_index,), top, FILE_ROW_HEIGHT)
                blocks.append(block)
                rows.append(block)
                top += FILE_ROW_HEIGHT + BLOCK_GAP
        else:
            for start in range(0, len(rail.cards), CARD_COLUMNS):
                block = GridBlock(
                    "cards",
                    section,
                    tuple(range(start, min(start + CARD_COLUMNS, len(rail.cards)))),
                    top,
                    CARD_ROW_HEIGHT,
                )
                blocks.append(block)
                rows.append(block)
                top += CARD_ROW_HEIGHT + BLOCK_GAP
        if not rail.cards:
            blocks.append(GridBlock("status", section, (), top, CARD_ROW_HEIGHT))
            top += CARD_ROW_HEIGHT + BLOCK_GAP
        section_rows[section] = tuple(rows)
    return GridDocument(
        tuple(blocks),
        top - BLOCK_GAP if blocks else hero_bottom,
        section_rows,
    )


def max_scroll(document, viewport_bottom, bottom_margin):
    return max(0, document.content_height + bottom_margin - viewport_bottom)


def clamp_scroll(document, offset, viewport_bottom, bottom_margin):
    return min(max(0, offset), max_scroll(document, viewport_bottom, bottom_margin))


def _grid_row(document, section, card):
    rows = document.section_rows.get(section, ())
    for position, row in enumerate(rows):
        if card in row.card_indices:
            return position, row, row.card_indices.index(card)
    return None


def move_grid_target(document, section, card, direction):
    location = _grid_row(document, section, card)
    if direction in ("left", "right"):
        if location is None:
            return section, card
        unused_position, row, column = location
        column += -1 if direction == "left" else 1
        column = min(max(0, column), len(row.card_indices) - 1)
        return section, row.card_indices[column]
    if direction not in ("up", "down"):
        return section, card

    step = -1 if direction == "up" else 1
    column = 0 if location is None else location[2]
    section_rows = document.section_rows
    if location is not None:
        row_position = location[0]
        rows = section_rows[section]
        if 0 <= row_position + step < len(rows):
            row = rows[row_position + step]
            return section, row.card_indices[min(column, len(row.card_indices) - 1)]
    section_ids = sorted(section_rows)
    if section not in section_ids:
        return section, card
    current_position = section_ids.index(section)
    for position in range(current_position + step, len(section_ids) if step > 0 else -1, step):
        next_section = section_ids[position]
        rows = section_rows.get(next_section, ())
        if rows:
            row = rows[0] if step > 0 else rows[-1]
            return next_section, row.card_indices[min(column, len(row.card_indices) - 1)]
        status = next((
            block for block in document.blocks
            if block.kind == "status" and block.section == next_section
        ), None)
        if status is not None:
            return next_section, 0
    return section, card


def scroll_to_target(document, section, card, offset, viewport_top, viewport_bottom, bottom_margin):
    location = _grid_row(document, section, card)
    if location is None:
        row = next((
            block for block in document.blocks
            if block.kind == "status" and block.section == section
        ), None)
    else:
        row = location[1]
    if row is None:
        return clamp_scroll(document, offset, viewport_bottom, bottom_margin)
    candidate = offset
    if row.top - offset < viewport_top:
        candidate = row.top - viewport_top
    elif row.top + row.height - offset > viewport_bottom:
        candidate = row.top + row.height - viewport_bottom
    return clamp_scroll(document, candidate, viewport_bottom, bottom_margin)


def page_scroll(document, offset, delta, viewport_top, viewport_bottom, bottom_margin):
    return clamp_scroll(document, offset + delta, viewport_bottom, bottom_margin)


def visible_blocks(document, offset, viewport_top, viewport_bottom):
    placements = []
    first = bisect_right(document._block_bottoms, offset + viewport_top)
    stop = bisect_left(document._block_tops, offset + viewport_bottom)
    for block in document.blocks[first:stop]:
        block_top = block.top - offset
        block_bottom = block_top + block.height
        top = max(block_top, viewport_top)
        bottom = min(block_bottom, viewport_bottom)
        if top < bottom:
            placements.append(GridPlacement(block, top, bottom - top))
    return tuple(placements)
