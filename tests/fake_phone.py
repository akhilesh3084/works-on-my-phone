"""A pretend phone with a pretend notes app, so the whole search can be tested in a second.

The app is a small map: on this screen, this action leads to that screen. Four bugs are planted in it.
"""

from works_on_my_phone.brain.choosers import Choice, Situation
from works_on_my_phone.crash.log import Crash
from works_on_my_phone.phone.actions import Action
from works_on_my_phone.phone.device import NotOnScreen
from works_on_my_phone.phone.screen import Element, Screen

BUTTONS = {
    "notes": ["Add note", "Search", "Settings", "Help"],
    "add note": ["Save", "Attach photo"],
    "search": ["Find"],
    "settings": ["Dark theme", "Export notes", "About"],
    "help": ["Contact us", "Notes guide", "Search tips"],
    "about": ["Licences"],
}
TEXT_BOXES = {"add note": "Title", "search": "Words"}
LEADS_TO = {"Add note": "add note", "Search": "search", "Settings": "settings", "Help": "help", "About": "about"}
LEADS_TO |= {"Save": "notes", "Search tips": "help", "Notes guide": "help"}


def crash(name: str, place: str) -> Crash:
    return Crash(f"java.lang.{name}", "", (f"com.example.notes.{place}",), f"java.lang.{name}\n    at {place}")


EXPORT = crash("NullPointerException", "Export.write")  # Settings > Export notes
TURNED = crash("IllegalArgumentException", "Search.show")  # turn the phone in Search, then press Find
EMPTY = crash("IndexOutOfBoundsException", "Note.save")  # save a note with an empty title
LICENCES = crash("SecurityException", "About.open")  # a bug that nobody complained about


class FakePhone:
    def __init__(self):
        self.clean_starts = 0
        self.start_clean()

    def start_clean(self) -> None:
        self.clean_starts += 1
        self.on, self.typed, self.turns, self.crashed = "notes", None, 0, None

    def look(self) -> Screen:
        buttons = BUTTONS[self.on]
        box = [Element("text box", TEXT_BOXES[self.on], "", "", 0, (0, 0, 9, 9))] if self.on in TEXT_BOXES else []
        elements = [Element("button", label, "", "", 0, (0, 0, 9, 9)) for label in buttons]
        return Screen("com.example.notes", self.on, (*box, *elements), tuple(buttons), (720, 1280), self.turns % 2 == 1)

    def do(self, action: Action, screen: Screen | None = None) -> None:
        if action.on and action.on[1] not in [*BUTTONS[self.on], TEXT_BOXES.get(self.on)]:
            raise NotOnScreen(action.words())
        if action.do == "turn":
            self.turns += 1
        elif action.do == "back" and self.on != "help":  # Help is a dead end, only a clean start leads out
            self._show("notes")
        elif action.do == "type":
            self.typed = action.text
        elif action.do == "tap":
            self._tap(action.on[1])

    def _tap(self, label: str) -> None:
        if label == "Export notes":
            self.crashed = EXPORT
        elif label == "Licences":
            self.crashed = LICENCES
        elif label == "Find" and self.turns:
            self.crashed = TURNED
        elif label == "Save" and self.typed == "":
            self.crashed = EMPTY
        else:
            self._show(LEADS_TO.get(label, self.on))

    def _show(self, name: str) -> None:
        if name != self.on:
            self.on, self.typed, self.turns = name, None, 0

    def crash(self) -> Crash | None:
        return self.crashed


class WordChooser:
    """Stands in for the AI: picks the option that shares the most words with the step."""

    def __init__(self):
        self.asked = 0

    def choose(self, situation: Situation) -> Choice:
        self.asked += 1
        step = situation.steps[situation.step]
        following = situation.steps[min(situation.step + 1, len(situation.steps) - 1)]
        last = situation.done[-1] if situation.done else ""
        done = _shared(step, last) >= 0.5
        return Choice(float(done), self._scores(step, situation), self._scores(following, situation))

    def _scores(self, step: str, situation: Situation) -> tuple[float, ...]:
        return tuple(_shared(step, option) for option in situation.options)


def _shared(step: str, option: str) -> float:
    wanted = set(step.lower().split())
    return len(wanted & set(option.lower().replace('"', "").split())) / len(wanted)
