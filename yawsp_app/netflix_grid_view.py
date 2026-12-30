"""Bounded native presentation for the pure Nocturne vertical grid model."""

from yawsp_app.nocturne_grid import clamp_scroll, max_scroll, visible_blocks


MAX_VISIBLE_ROWS = 6
CARD_COLUMNS = 6
CARD_SLOT_COUNT = MAX_VISIBLE_ROWS * CARD_COLUMNS
FILE_SLOT_COUNT = 12
_CARD_X = (32, 236, 441, 645, 849, 1054)
_EMPTY_POSTER = "special://home/addons/plugin.video.yawspreloaded/resources/skins/default/media/poster-empty.png"
_TOP_CARD_SHADE = "special://home/addons/plugin.video.yawspreloaded/resources/skins/default/media/card-shade-top.png"


def monogram_for_card(card):
    if card.media == "episode" and card.season >= 0 and card.episode > 0:
        return "S{0:02d}E{1:02d}".format(card.season, card.episode)
    words = tuple(
        cleaned for cleaned in (
            "".join(character for character in word if character.isalnum())
            for word in card.title.split()
        ) if cleaned
    )
    if len(words) > 1:
        return (words[0][:1] + words[1][:1]).upper()
    return (words[0][:2] if words else "?").upper()


class _DesiredControl:
    def __init__(self, renderer, control_id):
        self.renderer = renderer
        self.control_id = control_id

    def __getattr__(self, name):
        if not name.startswith("set"):
            raise AttributeError(name)
        return lambda *args: self.renderer._set_native(self.control_id, name, args)


class NativeGridRenderer:
    def __init__(self, get_control, family, status_label=None, show_more=None):
        self._native_get_control = get_control
        self._get_control = self._desired_control
        self._desired_controls = {}
        self._native_committed = {}
        self._native_staged = None
        self.family = family
        self.viewport_top = 60
        self.viewport_bottom = 700 if family == "nocturne" else 702
        self.bottom_margin = 20 if family == "nocturne" else 18
        self.status_label = status_label or (lambda rail: rail.error or "")
        self.show_more = show_more or (lambda key: False)
        self._slot_targets = {}
        self._slot_heights = {}
        self._more_targets = {}
        self._card_slots = ()
        self.scroll_offset = 0
        self.max_offset = 0

    def _desired_control(self, control_id):
        if control_id not in self._desired_controls:
            self._desired_controls[control_id] = _DesiredControl(self, control_id)
        return self._desired_controls[control_id]

    def _set_native(self, control_id, method, args):
        key = (control_id, method)
        if self._native_staged is not None:
            self._native_staged[key] = args
            return
        control = self._native_get_control(control_id)
        getattr(control, method)(*args)
        self._native_committed[key] = args

    def _commit_native(self):
        for (control_id, method), args in self._native_staged.items():
            key = (control_id, method)
            if self._native_committed.get(key, object()) == args:
                continue
            control = self._native_get_control(control_id)
            getattr(control, method)(*args)
            self._native_committed[key] = args

    def reset(self):
        self._native_committed.clear()
        self._native_staged = None
        self._slot_targets = {}
        self._slot_heights = {}
        self._more_targets = {}
        self._card_slots = ()

    @property
    def viewport_height(self):
        return self.viewport_bottom - self.viewport_top

    def _hide_cards(self):
        for slot in range(CARD_SLOT_COUNT):
            for control_id in (5500 + slot, 5550 + slot):
                control = self._get_control(control_id)
                control.setVisible(False)
                control.setImage("")
                control.setPosition(32, -120)
            button = self._get_control(5600 + slot)
            button.setVisible(False)
            button.setLabel("")
            button.setPosition(32, -120)
            monogram = self._get_control(5900 + slot)
            monogram.setVisible(False)
            monogram.setLabel("")
            monogram.setPosition(32, -120)
        for control_id in range(5660, 5666):
            control = self._get_control(control_id)
            control.setVisible(False)
            control.setLabel("")
            control.setPosition(32, -120)
        for control_id in range(5650, 5656):
            control = self._get_control(control_id)
            control.setVisible(False)
            control.setLabel("")
            control.setPosition(32, -120)
        for slot in range(FILE_SLOT_COUNT):
            control = self._get_control(5800 + slot)
            control.setVisible(False)
            control.setLabel("")
            control.setPosition(32, -56)
            size = self._get_control(5850 + slot)
            size.setVisible(False)
            size.setLabel("")
            size.setPosition(1092, -56)
        for control_id in range(5301, 5307):
            self._get_control(control_id).setVisible(False)
        for control_id in range(5401, 5405):
            self._get_control(control_id).setVisible(False)

    def hide_focus_frame(self):
        for control_id in range(5401, 5405):
            self._get_control(control_id).setVisible(False)

    def _frame(self, x, top, card_width=194, card_height=120):
        for control_id, (dx, dy, width, height) in {
            5401: (2, 0, card_width - 4, 2),
            5402: (2, card_height - 2, card_width - 4, 2),
            5403: (0, 0, 2, card_height),
            5404: (card_width - 2, 0, 2, card_height),
        }.items():
            control = self._get_control(control_id)
            control.setPosition(x + dx, top + dy)
            control.setWidth(width)
            control.setHeight(height)
            control.setVisible(True)

    def render(self, document, rails, offset, selected, focus_id):
        self._native_staged = {}
        try:
            self._render_staged(document, rails, offset, selected, focus_id)
            self._commit_native()
        finally:
            self._native_staged = None

    def _render_staged(self, document, rails, offset, selected, focus_id):
        offset = clamp_scroll(document, offset, self.viewport_bottom, self.bottom_margin)
        self.scroll_offset = offset
        self.max_offset = max_scroll(document, self.viewport_bottom, self.bottom_margin)
        self._slot_targets = {}
        self._slot_heights = {}
        self._more_targets = {}
        self._hide_cards()
        card_slots = []
        file_slots = []
        heading_slot = 0
        status_slot = 0
        placements = visible_blocks(document, offset, self.viewport_top, self.viewport_bottom)
        for placement in placements:
            block = placement.block
            if block.section >= len(rails):
                continue
            rail = rails[block.section]
            if block.kind == "heading":
                if heading_slot >= 6:
                    continue
                control = self._get_control(5660 + heading_slot)
                control.setPosition(32, placement.top)
                control.setHeight(placement.height)
                control.setLabel(rail.title)
                control.setVisible(True)
                more = self._get_control(5301 + heading_slot)
                more.setPosition(1120, placement.top)
                show_more = bool(rail.cards) and self.show_more(rail.key)
                inline_more = show_more and rail.cards[-1].media == "show_all"
                more.setVisible(show_more and not inline_more)
                if show_more and not inline_more:
                    self._more_targets[5301 + heading_slot] = block.section
                heading_slot += 1
                continue
            if block.kind == "status":
                if status_slot >= 6:
                    continue
                control = self._get_control(5650 + status_slot)
                control.setPosition(32, placement.top)
                control.setWidth(1216)
                control.setHeight(placement.height)
                control.setLabel(self.status_label(rail))
                control.setVisible(True)
                status_id = 5650 + status_slot
                self._slot_targets[status_id] = (block.section, 0)
                self._slot_heights[status_id] = block.height
                if selected == (block.section, 0) and focus_id == status_id and placement.height == 120:
                    self._frame(32, placement.top, 1216)
                status_slot += 1
                continue
            if block.kind == "file_row":
                if len(file_slots) >= FILE_SLOT_COUNT or not block.card_indices:
                    continue
                card_index = block.card_indices[0]
                if card_index >= len(rail.cards):
                    continue
                slot = len(file_slots)
                card = rail.cards[card_index]
                button = self._get_control(5800 + slot)
                button.setPosition(32, placement.top)
                button.setWidth(1216)
                button.setHeight(placement.height)
                button.setLabel(card.original_title)
                size = self._get_control(5850 + slot)
                size.setPosition(1092, placement.top)
                size.setWidth(144)
                size.setHeight(placement.height)
                size.setLabel(card.size_label)
                size.setVisible(True)
                button.setVisible(True)
                button_id = 5800 + slot
                self._slot_targets[button_id] = (block.section, card_index)
                self._slot_heights[button_id] = block.height
                file_slots.append(button_id)
                if focus_id == button_id and placement.height == block.height:
                    self._frame(32, placement.top, 1216, block.height)
                continue
            if block.kind != "cards":
                continue
            for column, card_index in enumerate(block.card_indices):
                if len(card_slots) >= CARD_SLOT_COUNT or card_index >= len(rail.cards):
                    break
                slot = len(card_slots)
                x = _CARD_X[column % CARD_COLUMNS]
                card = rail.cards[card_index]
                image = self._get_control(5500 + slot)
                image.setPosition(x, placement.top)
                image.setHeight(placement.height)
                artwork = card.art.get("fanart", "") or card.art.get("thumb", "") or card.art.get("poster", "")
                image.setImage(artwork or _EMPTY_POSTER)
                image.setVisible(True)
                monogram = self._get_control(5900 + slot)
                monogram.setPosition(x, placement.top)
                monogram.setHeight(placement.height)
                monogram.setLabel("" if artwork else monogram_for_card(card))
                monogram.setVisible(not artwork)
                shade = self._get_control(5550 + slot)
                shade.setImage(_TOP_CARD_SHADE)
                shade.setPosition(x, placement.top)
                shade.setHeight(min(44, max(0, placement.height)))
                shade.setVisible(placement.height > 16)
                button = self._get_control(5600 + slot)
                button.setPosition(x, placement.top)
                button.setHeight(placement.height)
                button.setLabel(card.title)
                button.setVisible(True)
                button_id = 5600 + slot
                self._slot_targets[button_id] = (block.section, card_index)
                self._slot_heights[button_id] = block.height
                card_slots.append(button_id)
                if focus_id == button_id and placement.height == 120:
                    self._frame(x, placement.top)
        self._card_slots = tuple(card_slots)
        self.set_scroll(offset, self.max_offset)

    def slot_target(self, control_id):
        return self._slot_targets.get(control_id)

    def slot_height(self, control_id):
        return self._slot_heights.get(control_id)

    def more_target(self, control_id):
        return self._more_targets.get(control_id)

    def visible_card_slots(self):
        return self._card_slots

    def set_scroll(self, offset, max_offset):
        controls = [self._get_control(control_id) for control_id in (5701, 5702, 5703)]
        if max_offset <= 0:
            for control in controls:
                control.setVisible(False)
            return
        track, thumb, surface = controls
        track.setPosition(1258, self.viewport_top)
        track.setWidth(4)
        track.setHeight(self.viewport_height)
        track.setVisible(True)
        thumb_height = min(
            self.viewport_height,
            max(28, int(round(self.viewport_height * self.viewport_height / float(self.viewport_height + max_offset)))),
        )
        bounded = min(max(0, offset), max_offset)
        travel = self.viewport_height - thumb_height
        thumb_top = self.viewport_top + int(round(travel * bounded / float(max_offset)))
        thumb.setPosition(1258, thumb_top)
        thumb.setWidth(4)
        thumb.setHeight(thumb_height)
        thumb.setVisible(True)
        surface.setPosition(1248, self.viewport_top)
        surface.setWidth(24)
        surface.setHeight(self.viewport_height)
        surface.setVisible(True)
