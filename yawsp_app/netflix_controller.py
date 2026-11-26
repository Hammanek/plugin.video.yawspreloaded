"""Pure Netflix screen, focus, back-stack and single-handoff state.

No Kodi control, transport or provider method is invoked by focus/render state.
"""


class NetflixController:
    def __init__(self, provider=None):
        self.provider = provider
        self.screen = "home"
        self.rails = ()
        self.section_index = 0
        self.card_index = 0
        self.destination = None
        self.handoff_pending = False
        self._history = []

    @property
    def hero(self):
        if not 0 <= self.section_index < len(self.rails):
            return None
        rail = self.rails[self.section_index]
        if not 0 <= self.card_index < len(rail.cards):
            return None
        return rail.cards[self.card_index]

    def show_home(self):
        self.screen = "home"
        self._history.clear()
        self.handoff_pending = False
        self.destination = None
        self._focus_first_usable()
        return "home"

    def push_screen(self, name, rails=()):
        self._history.append(
            (self.screen, self.rails, self.section_index, self.card_index)
        )
        self.screen = name
        self.rails = tuple(rails)
        self.section_index = 0
        self.card_index = 0
        self.destination = None
        self.handoff_pending = False

    def focus(self, section_index, card_index):
        if type(section_index) is not int or type(card_index) is not int:
            raise IndexError("focus indices must be integers")
        if not 0 <= section_index < len(self.rails):
            raise IndexError("rail does not exist")
        if not 0 <= card_index < len(self.rails[section_index].cards):
            raise IndexError("card does not exist")
        self.section_index = section_index
        self.card_index = card_index
        return self.hero

    def _focus_first_usable(self):
        for section, rail in enumerate(self.rails):
            if rail.cards:
                self.section_index = section
                self.card_index = 0
                return
        self.section_index = 0
        self.card_index = 0

    def _focus_after_replacement(self, key):
        if self.hero is not None:
            return
        current = self.section_index
        candidates = []
        if 0 <= current < len(self.rails):
            candidates.append(current)
        candidates.extend(
            index
            for index, value in enumerate(self.rails)
            if value.key == key and index not in candidates
        )
        candidates.extend(
            index for index in range(len(self.rails)) if index not in candidates
        )
        for section in candidates:
            rail = self.rails[section]
            if rail.cards:
                self.section_index = section
                self.card_index = min(self.card_index, len(rail.cards) - 1)
                return
        self.section_index = 0
        self.card_index = 0

    def replace_rail(self, rail):
        for index, current in enumerate(self.rails):
            if current.key == rail.key:
                self.rails = self.rails[:index] + (rail,) + self.rails[index + 1 :]
                break
        else:
            self.rails = self.rails + (rail,)
        if self.hero is not None and self.section_index < len(self.rails):
            selected = self.rails[self.section_index]
            self.card_index = min(self.card_index, len(selected.cards) - 1)
        self._focus_after_replacement(rail.key)
        return rail

    def retry_rail(self, key):
        selected = next((rail for rail in self.rails if rail.key == key), None)
        if selected is None:
            raise KeyError(key)
        self.replace_rail(
            type(selected)(
                key=selected.key,
                title=selected.title,
                cards=selected.cards,
                status="loading",
                error="",
            )
        )
        return ("retry", key)

    def activate(self):
        if self.handoff_pending:
            return None
        hero = self.hero
        if hero is None or not isinstance(hero.action, str) or not hero.action:
            return None
        self.destination = hero.action
        self.handoff_pending = True
        return self.destination

    def finish_handoff(self):
        destination = self.destination
        self.destination = None
        self.handoff_pending = False
        return destination

    def back(self):
        if self.handoff_pending:
            return None
        if self._history:
            self.screen, self.rails, self.section_index, self.card_index = self._history.pop()
            self._focus_after_replacement("")
            return self.screen
        if self.screen != "home":
            return self.show_home()
        return "close"
