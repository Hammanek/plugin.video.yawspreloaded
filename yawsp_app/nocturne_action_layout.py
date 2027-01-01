"""Pure Nocturne action geometry from finite clone-calibrated native text extents.

Calibration: clone-only action-width-probe/calibration-20261128-005. Values are
ceil(native raster ink pixels / 1.5), in the paired 1280x720 layout units.
Unknown labels deliberately retain their complete legacy control width; text is
never estimated from character count.
"""
from types import MappingProxyType


ACTION_X = 32
ACTION_Y = 329
PLOT_HEIGHT = {"default": (45, 68), "nocturne": (41, 62)}


def plot_reflow_offset(layout_family):
    """Reserve exactly three native text rows below the two-row short baseline."""
    minimum, maximum = PLOT_HEIGHT[layout_family]
    return maximum - minimum - 17

ACTION_GAP = 6
PRIMARY_TEXT_OFFSET_X = 22
PLAY_ICON_X = 38
ACTION_HORIZONTAL_PADDING = 14
NAVIGATION_GAP = 4
NAVIGATION_ORIGINS = (110, 164, 214, 269, 351, 420)
NAVIGATION_Y = {"default": 22, "nocturne": 21}


def _immutable(values):
    return MappingProxyType(values)


NATIVE_TEXT_EXTENTS = {
    "nocturne": _immutable({
        "Add to queue": 76, "Download file": 76, "File information": 87,
        "Find on Webshare": 99, "Informace o souboru": 114,
        "Inform\xe1cie o s\xfabore": 110, "Mark as watched": 91,
        "Naj\xedt na Webshare": 100, "New search": 62,
        "Nov\xe9 hled\xe1n\xed": 72, "Nov\xe9 h\u013eadanie": 79,
        "N\xe1js\u0165 na Webshare": 102, "Obnovit": 44, "Obnovi\u0165": 46,
        "Odebrat z fronty": 92, "Odobra\u0165 z fronty": 92,
        "Ozna\u010dit jako zhl\xe9dnut\xe9": 125,
        "Ozna\u010di\u0165 ako zhliadnut\xe9": 124, "Play": 22,
        "Prehra\u0165": 41, "Prida\u0165 do fronty": 88, "P\u0159ehr\xe1t": 40,
        "P\u0159idat do fronty": 88, "Refresh": 40, "Remove from history": 116,
        "Remove from queue": 112, "Search original title": 107,
        "Season 1": 46, "Season 100": 60, "Season 12": 53,
        "Sez\xf3na 1": 46, "Sez\xf3na 100": 60, "Sez\xf3na 12": 53,
        "Show episodes": 82, "Show seasons": 76, "Sk\xfasi\u0165 znova": 68,
        "Smazat z historie": 92, "Stiahnu\u0165 s\xfabor": 82,
        "St\xe1hnout soubor": 93, "S\xe9ria 1": 34, "S\xe9ria 100": 48,
        "S\xe9ria 12": 41, "Trailer": 36, "Try again": 50,
        "Vyhledat p\u016fvodn\xed n\xe1zev": 133,
        "Vyh\u013eada\u0165 p\xf4vodn\xfd n\xe1zov": 136, "Zkusit znovu": 70,
        "Zmaza\u0165 z hist\xf3rie": 94, "Zobrazit epizody": 93,
        "Zobrazit sez\xf3ny": 88, "Zobrazi\u0165 epiz\xf3dy": 93,
        "Zobrazi\u0165 s\xe9rie": 76, "nasleduj\xfaca str\xe1nka": 108,
        "next page": 54, "n\xe1sleduj\xedc\xed str\xe1nka": 101,
        "N\xe1sleduj\xedc\xed str\xe1nka": 104,
        "predch\xe1dzaj\xfaca str\xe1nka": 127, "previous page": 78,
        "p\u0159edchoz\xed str\xe1nka": 96,
        "P\u0159edchoz\xed str\xe1nka": 99,
    }),
    "default": _immutable({
        "Add to queue": 83, "Download file": 84, "File information": 98,
        "Find on Webshare": 110, "Informace o souboru": 129,
        "Inform\xe1cie o s\xfabore": 125, "Mark as watched": 102,
        "Naj\xedt na Webshare": 113, "New search": 70,
        "Nov\xe9 hled\xe1n\xed": 81, "Nov\xe9 h\u013eadanie": 88,
        "N\xe1js\u0165 na Webshare": 116, "Obnovit": 49, "Obnovi\u0165": 50,
        "Odebrat z fronty": 102, "Odobra\u0165 z fronty": 102,
        "Ozna\u010dit jako zhl\xe9dnut\xe9": 142,
        "Ozna\u010di\u0165 ako zhliadnut\xe9": 142, "Play": 25,
        "Prehra\u0165": 46, "Prida\u0165 do fronty": 98, "P\u0159ehr\xe1t": 45,
        "P\u0159idat do fronty": 98, "Refresh": 46, "Remove from history": 129,
        "Remove from queue": 123, "Search original title": 122,
        "Season 1": 52, "Season 100": 69, "Season 12": 62,
        "Sez\xf3na 1": 52, "Sez\xf3na 100": 68, "Sez\xf3na 12": 61,
        "Show episodes": 92, "Show seasons": 86, "Sk\xfasi\u0165 znova": 77,
        "Smazat z historie": 106, "Stiahnu\u0165 s\xfabor": 92,
        "St\xe1hnout soubor": 104, "S\xe9ria 1": 39, "S\xe9ria 100": 56,
        "S\xe9ria 12": 48, "Trailer": 41, "Try again": 57,
        "Vyhledat p\u016fvodn\xed n\xe1zev": 148,
        "Vyh\u013eada\u0165 p\xf4vodn\xfd n\xe1zov": 151, "Zkusit znovu": 77,
        "Zmaza\u0165 z hist\xf3rie": 106, "Zobrazit epizody": 102,
        "Zobrazit sez\xf3ny": 97, "Zobrazi\u0165 epiz\xf3dy": 102,
        "Zobrazi\u0165 s\xe9rie": 84, "nasleduj\xfaca str\xe1nka": 125,
        "next page": 61, "n\xe1sleduj\xedc\xed str\xe1nka": 118,
        "N\xe1sleduj\xedc\xed str\xe1nka": 121,
        "predch\xe1dzaj\xfaca str\xe1nka": 148, "previous page": 87,
        "p\u0159edchoz\xed str\xe1nka": 111,
        "P\u0159edchoz\xed str\xe1nka": 114,
    }),
}


# Complete native ControlButton auto widths for font10/textoffsetx=8 in the
# paired 1280x720 layouts, clone navigation-calibration-20261128-001. These are
# deliberately separate from the CTA font_flag/nocturne_action ink extents.
NATIVE_NAVIGATION_WIDTHS = {
    "nocturne": _immutable({
        "Domů": 47, "Filmy": 42, "Seriály": 49, "Můj seznam": 77, "Hledat": 49,
        "Home": 46, "Movies": 51, "TV shows": 63, "My list": 48, "Search": 50,
        "Domov": 53, "Môj zoznam": 78, "Hľadať": 52,
        # Native auto-width probe 2027-01-01: both current font families.
        "Chci si stáhnout": 128, "Historie stahování": 145, "Nastavení": 86,
        "Queue": 64, "Download history": 142, "Download settings": 132,
        "Chcem si stiahnuť": 144, "História sťahovania": 154, "Nastavenia": 95,
    }),
    "default": _immutable({
        "Domů": 60, "Filmy": 54, "Seriály": 64, "Můj seznam": 103, "Hledat": 63,
        "Home": 60, "Movies": 66, "TV shows": 82, "My list": 62, "Search": 64,
        "Domov": 68, "Môj zoznam": 104, "Hľadať": 65,
        "Chci si stáhnout": 128, "Historie stahování": 145, "Nastavení": 86,
        "Queue": 64, "Download history": 142, "Download settings": 132,
        "Chcem si stiahnuť": 144, "História sťahovania": 154, "Nastavenia": 95,
    }),
}


def layout_navigation(layout_family, entries, metrics=None, right_edge=None):
    """Return native widths and collision-safe (x, y) navigation positions.

    Entries are ``(id, label, preferred_x, y, current_native_width)``. Known
    finite strings use the exact family calibration. Unknown strings retain
    their complete current native width; no character-count estimate is made.
    The first origin never grows left into the branding. Every following
    button uses the same four-unit boundary gap for visually consistent navigation.
    """
    lookup = NATIVE_NAVIGATION_WIDTHS if metrics is None else metrics
    widths, positions = {}, {}
    if right_edge is not None:
        next_x = right_edge
        for control_id, label, preferred_x, y, current_width in reversed(entries):
            width = lookup[layout_family].get(label, current_width)
            x = next_x - width
            widths[control_id] = width
            positions[control_id] = (x, y)
            next_x = x - NAVIGATION_GAP
        return widths, positions
    previous_x, previous_width = None, 0
    for control_id, label, preferred_x, y, current_width in entries:
        width = lookup[layout_family].get(label, current_width)
        x = preferred_x if previous_x is None else previous_x + previous_width + NAVIGATION_GAP
        widths[control_id] = width
        positions[control_id] = (x, y)
        previous_x, previous_width = x, width
    return widths, positions


def measure_action(layout_family, label, legacy_width, primary=False, play_icon=False, metrics=None):
    """Return complete (control width, usable text width, native text offset).

    The host has no runtime text-offset setter. Both primary variants therefore
    retain the XML's native 22-unit text origin. Icon state is still an explicit
    part of the layout contract, and only a primary may request that icon.
    """
    if play_icon and not primary:
        raise ValueError("the play icon is primary-only")
    lookup = NATIVE_TEXT_EXTENTS if metrics is None else metrics
    extent = lookup[layout_family].get(label)
    offset = PRIMARY_TEXT_OFFSET_X if primary else 0
    left = PRIMARY_TEXT_OFFSET_X if primary else ACTION_HORIZONTAL_PADDING
    # Kodi CGUIButtonControl reserves textoffsetx on BOTH left and right edges
    # when clipping a left-aligned button label (width - 2 * textoffsetx).
    right = PRIMARY_TEXT_OFFSET_X if primary else ACTION_HORIZONTAL_PADDING
    # Native auto-width calibration (native-auto-20261128-007) independently
    # measured 161/174 for Nocturne/Default Webshare: one boundary unit above
    # ink+2*origin. This is measured renderer boundary slack, not a glyph guess.
    # Default needs a second boundary unit after setWidth even though its initial
    # auto-sized 174 control is complete; the post-change Default route rejected 174.
    native_boundary = (2 if layout_family == "default" else 1) if primary and extent is not None else 0
    width = legacy_width if extent is None else int(extent + left + right + native_boundary)
    return width, width - left - right - native_boundary, offset


def layout_actions(layout_family, actions, metrics=None):
    """Lay out (id, label, visible, legacy width, primary, play icon) records."""
    widths, text_widths, offsets, positions = {}, {}, {}, {}
    x = ACTION_X
    for control_id, label, visible, legacy_width, primary, play_icon in actions:
        if not visible:
            continue
        width, text_width, offset = measure_action(
            layout_family, label, legacy_width, primary, play_icon, metrics,
        )
        widths[control_id], text_widths[control_id], offsets[control_id] = width, text_width, offset
        positions[control_id] = (x, ACTION_Y)
        x += width + ACTION_GAP
    return widths, text_widths, offsets, positions
