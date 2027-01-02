"""Turns Android's description of a screen into a short list of things you can use on it.

Android describes a screen as a tree: a window holds a list, a list holds rows, a row holds text.
We walk that tree once and keep only what a person could tap, hold, type into or scroll.
"""

import hashlib
import re
from dataclasses import dataclass
from xml.etree import ElementTree

# The clock bar, the back/home buttons and the keyboard are not part of the app being tested.
NOT_THE_APP = ("com.android.systemui", "com.android.inputmethod", "com.google.android.inputmethod")

HOME = "home screen"  # the package name we use when the app is closed

Box = tuple[int, int, int, int]  # left, top, right, bottom


@dataclass(frozen=True)
class Element:
    """One thing on the screen that can be used."""

    kind: str  # button, text box, switch, scroll area, pages
    label: str  # what a person would call it
    detail: str  # extra words near it, such as a file's date
    name: str  # the developer's name for it in the app, may be empty
    number: int  # 0 for the first one with this kind, label and name, 1 for the second...
    box: Box
    can_hold: bool = False
    is_on: bool | None = None  # only for switches

    @property
    def middle(self) -> tuple[int, int]:
        left, top, right, bottom = self.box
        return (left + right) // 2, (top + bottom) // 2


@dataclass(frozen=True)
class Screen:
    package: str  # which app is showing
    activity: str  # which part of the app, such as SettingsActivity
    elements: tuple[Element, ...]
    words: tuple[str, ...]  # every piece of text a person can read
    size: tuple[int, int]
    is_sideways: bool = False

    @property
    def id(self) -> str:
        """The same screen always gets the same ID, even after a restart.

        Numbers are blanked out because clocks and counters change. What was typed is left out too.
        """
        parts = [self.package, self.activity, "sideways" if self.is_sideways else "upright"]
        parts += [f"{e.kind}|{_steady(e.label)}|{e.name}|{e.is_on}" for e in self.elements]
        parts += [_steady(word) for word in self.words]
        return hashlib.sha256("\n".join(dict.fromkeys(parts)).encode()).hexdigest()[:12]


def read_screen(xml: str, activity: str = "") -> Screen:
    """Read the screen description that Android gives us."""
    tree = ElementTree.fromstring(xml)
    parents = {child: parent for parent in tree.iter() for child in parent}
    nodes = [n for n in tree.iter("node") if not n.get("package", "").startswith(NOT_THE_APP) and _has_size(n)]
    if not nodes:
        return Screen("", activity, (), (), (0, 0))

    typed_into = {n for n in nodes if _is_text_box(n)}
    words = [_own_words(n) for n in nodes if n not in typed_into and _own_words(n)]
    usable = [n for n in nodes if _kind(n)]
    elements: list[Element] = []
    seen: dict[tuple, int] = {}
    for place, node in enumerate(usable):
        if _is_covered(node, usable[place + 1 :]):
            continue
        kind = _kind(node)
        label, detail = _label(node, kind, parents)
        name = node.get("resource-id", "").split("/")[-1]
        same = (kind, label, name)
        seen[same] = seen.get(same, -1) + 1
        elements.append(
            Element(
                kind=kind,
                label=label,
                detail=detail,
                name=name,
                number=seen[same],
                box=_box(node),
                can_hold=_yes(node, "long-clickable") or _is_list_row(node, parents),
                is_on=_yes(node, "checked") if _yes(node, "checkable") else None,
            )
        )
    size = max(_box(n)[2] for n in nodes), max(_box(n)[3] for n in nodes)
    is_sideways = tree.get("rotation") in ("1", "3")  # a small window can be upright on a phone that is sideways
    words = tuple(dict.fromkeys(words))
    return Screen(nodes[0].get("package", ""), activity, tuple(elements), words, size, is_sideways)


def _kind(node) -> str:
    if node.get("enabled") == "false":
        return ""
    if _is_text_box(node):
        return "text box"
    is_drop_down = node.get("class", "").endswith("Spinner")  # says that it scrolls, but people tap it
    if _yes(node, "scrollable") and not is_drop_down:
        return "pages" if re.search(r"ViewPager|HorizontalScroll", node.get("class", "")) else "scroll area"
    if _yes(node, "clickable") or _yes(node, "long-clickable") or _yes(node, "checkable"):
        return "switch" if _yes(node, "checkable") else "button"
    return ""


def _is_covered(node, later: list) -> bool:
    """Android draws later elements on top. A button under another small button cannot be tapped."""
    left, top, right, bottom = _box(node)
    x, y = (left + right) // 2, (top + bottom) // 2
    inside = set(node.iter("node"))
    for other in later:
        a, b, c, d = _box(other)
        is_small = (c - a) * (d - b) <= 2 * (right - left) * (bottom - top)
        if a <= x < c and b <= y < d and is_small and other not in inside:
            return True
    return False


def _label(node, kind: str, parents: dict) -> tuple[str, str]:
    """The best short name for an element, and any extra words that help to recognise it."""
    if kind in ("scroll area", "pages"):
        return "", ""
    if kind == "text box":
        # Its own text is what was typed, so it is named after the words next to it.
        name = node.get("content-desc") or node.get("hint") or _words_beside(node, parents) or _spell_out(node)
        return _short(name), _short(node.get("text", ""))
    if _own_words(node):
        return _short(_own_words(node)), ""
    inside = [_own_words(n) for n in node.iter("node") if _own_words(n)]
    if inside:
        return _short(inside[0]), _short(", ".join(inside[1:3]))
    return _short(_words_beside(node, parents) if kind == "switch" else "") or _spell_out(node), ""


def _words_beside(node, parents: dict) -> str:
    """The nearest text above or to the left, inside the same group. This is how people name a text box."""
    _, top, right, _ = _box(node)
    group = node
    for _ in range(2):
        group = parents.get(group)
        if group is None or group.tag != "node":
            return ""
        before = []
        for other in group.iter("node"):
            if other is not node and _own_words(other) and not _is_text_box(other):
                box = _box(other)
                if box[1] <= top + 10 and box[0] <= right:
                    before.append((box[1], _own_words(other)))
        if before:
            return max(before)[1]
    return ""


def _is_list_row(node, parents: dict) -> bool:
    """Rows in a list often react to a long press even when Android does not say so."""
    parent = parents.get(node)
    return parent is not None and bool(re.search(r"ListView|RecyclerView|GridView", parent.get("class", "")))


def _is_text_box(node) -> bool:
    return _yes(node, "editable") or node.get("class", "").endswith(("EditText", "AutoCompleteTextView"))


def _own_words(node) -> str:
    return " ".join((node.get("text") or node.get("content-desc") or "").split())


def _spell_out(node) -> str:
    """'fab_expandMenu' becomes 'fab expand menu', for icons that have no words at all."""
    name = node.get("resource-id", "").split("/")[-1]
    return re.sub(r"(?<=[a-z])(?=[A-Z])|_", " ", name).lower().strip()


def _steady(text: str) -> str:
    return re.sub(r"\d+", "#", text)


def _short(text: str, limit: int = 60) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _yes(node, name: str) -> bool:
    return node.get(name) == "true"


def _box(node) -> Box:
    numbers = re.findall(r"-?\d+", node.get("bounds", "[0,0][0,0]"))
    return tuple(int(n) for n in numbers[:4])


def _has_size(node) -> bool:
    left, top, right, bottom = _box(node)
    return right > left and bottom > top and node.get("visible-to-user") != "false"
