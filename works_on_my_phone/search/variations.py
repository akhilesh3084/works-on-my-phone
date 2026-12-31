"""Tries small changes to a path that should have crashed but did not. No AI is used here.

Bug reports often leave out the detail that matters: "I had turned my phone", "the box was empty".
So we perform the same path again with one kind of disturbance after every step.
"""

from collections.abc import Iterator
from dataclasses import replace

from works_on_my_phone.crash.log import Crash
from works_on_my_phone.phone.actions import Action
from works_on_my_phone.phone.device import NotOnScreen, Phone
from works_on_my_phone.search.replay import Path

TURN_AND_BACK = (Action("turn"), Action("turn"))
LEAVE = (Action("leave and return"),)
ODD_TEXTS = ("", "&'\"<%\\", "a" * 300)


def variations(path: Path) -> Iterator[Path]:
    """The path with a disturbance after every step, then with a restart, other texts, or a double tap at the end."""
    for disturbance in (TURN_AND_BACK, LEAVE):
        yield tuple(action for step in path for action in (step, *disturbance))
    yield (*path, Action("restart"))
    if any(action.do == "type" for action in path):
        for text in ODD_TEXTS:
            yield tuple(replace(a, text=text) if a.do == "type" else a for a in path)
    if path and path[-1].do == "tap":
        yield (*path[:-1], replace(path[-1], do="tap twice"))


def try_path(phone: Phone, path: Path) -> tuple[Path, Crash | None]:
    """Perform the path and return what was really done.

    A disturbance can close a menu, and then the next button is gone. In that case, do the last real step again.
    """
    phone.start_clean()
    done: list[Action] = []
    last_real: Action | None = None
    for action in path:
        try:
            phone.do(action)
        except NotOnScreen:
            if last_real is None:
                return tuple(done), None
            try:
                for again in (last_real, action):
                    phone.do(again)
                    done.append(again)
            except NotOnScreen:
                return tuple(done), None
        else:
            done.append(action)
        if crash := phone.crash():
            return tuple(done), crash
        if action.on:
            last_real = action
    return tuple(done), None
