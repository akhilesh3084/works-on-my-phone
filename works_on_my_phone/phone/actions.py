"""Everything the tool can do on a phone, and which of those things make sense on a given screen.

The AI never invents an action. It can only pick one from the list made here.
"""

from dataclasses import asdict, dataclass

from works_on_my_phone.phone.screen import HOME, Element, Screen

# Actions that work on any screen, with the words shown to people and to the AI.
ANYWHERE = {
    "back": "Press the phone's back button",
    "turn": "Turn the phone sideways",
    "leave and return": "Leave the app with the home button, then come back to it",
    "restart": "Close the app completely, then open it again",
    "enter": "Press enter on the keyboard",
    "menu": "Press the phone's menu button",
    "volume up": "Press the volume up button",
    "volume down": "Press the volume down button",
}

OPEN = "Open the app again"
TURN_BACK = "Turn the phone back upright"

# How the two kinds of moving areas can be moved.
MOVES = {"scroll area": ("scroll down", "scroll up"), "pages": ("next page", "previous page")}


@dataclass(frozen=True)
class Action:
    """One thing to do. 'on' says which element, in a way that still works after a restart."""

    do: str
    on: tuple[str, str, str, int] | None = None  # kind, label, name, number
    text: str | None = None

    def words(self) -> str:
        """The action in plain English."""
        if self.on is None:
            return ANYWHERE.get(self.do, OPEN)
        kind, label, name, number = self.on
        thing = f'"{label}"' if label else f"the {name.replace('_', ' ') or kind}"
        if number:
            thing += f" (number {number + 1})"
        if self.do == "type":
            box = f"the text box {thing}" if label or name else thing
            return f"Empty {box}" if self.text == "" else f'Type "{self.text}" in {box}'
        if kind in MOVES:
            return {"next page": "Swipe to the next page", "previous page": "Swipe to the previous page"}.get(
                self.do, self.do.capitalize()
            )
        return {"tap": f"Tap {thing}", "hold": f"Press and hold {thing}", "tap twice": f"Tap {thing} twice, fast"}[
            self.do
        ]

    def to_json(self) -> dict:
        return {key: value for key, value in asdict(self).items() if value is not None}

    @staticmethod
    def from_json(data: dict) -> "Action":
        return Action(data["do"], tuple(data["on"]) if data.get("on") else None, data.get("text"))


def possible_actions(screen: Screen, texts: tuple[str, ...] = ("test",)) -> list[tuple[Action, str]]:
    """Every sensible action on this screen, each with a description that says where it is."""
    if screen.package == HOME:
        return [(Action("open"), OPEN)]
    found: list[tuple[Action, str]] = []

    def add(do: str, element: Element, text: str | None = None) -> None:
        action = Action(do, (element.kind, element.label, element.name, element.number), text)
        found.append((action, f"{action.words()}{_hint(element, screen)}"))

    for element in screen.elements:
        if element.kind in MOVES:
            for move in MOVES[element.kind]:
                add(move, element)
        elif element.kind == "text box":
            for text in texts:
                add("type", element, text)
            if element.detail:
                add("type", element, "")
        else:
            add("tap", element)
            if element.can_hold:
                add("hold", element)
    here = ANYWHERE | ({"turn": TURN_BACK} if screen.is_sideways else {})
    found += [(Action(name), words) for name, words in here.items()]
    return found


def find(screen: Screen, action: Action) -> Element | None:
    """Find the element again on a fresh screen. Its place may have moved, so go by name, not by position."""
    kind, label, name, number = action.on
    same = [e for e in screen.elements if (e.kind, e.label, e.name) == (kind, label, name)]
    if len(same) > number:
        return same[number]
    # Second chance: the words or the name may have changed a little, but never both.
    close = [e for e in screen.elements if e.kind == kind and (label and e.label == label or name and e.name == name)]
    return close[0] if len(close) == 1 else None


def _hint(element: Element, screen: Screen) -> str:
    """Where it is and what is next to it, so that two similar buttons can be told apart."""
    x, y = element.middle
    width, height = screen.size
    row = "top" if y < height / 4 else "bottom" if y > height * 3 / 4 else "middle"
    column = "left" if x < width / 3 else "right" if x > width * 2 / 3 else "centre"
    notes = [f"{row} {column}"]
    if element.is_on is not None:
        notes.append("on" if element.is_on else "off")
    if element.detail:
        notes.append(f'now "{element.detail}"' if element.kind == "text box" else element.detail)
    return f" ({', '.join(notes)})"
