"""Taps around without thinking. This is what the AI has to beat."""

import random
from collections.abc import Callable

from works_on_my_phone.crash.log import Crash
from works_on_my_phone.phone.actions import possible_actions
from works_on_my_phone.phone.adb import PhoneError
from works_on_my_phone.phone.device import NotOnScreen, Phone
from works_on_my_phone.search.explorer import HICCUPS, Budget
from works_on_my_phone.search.replay import Path


def tap_randomly(
    phone: Phone, fits: Callable[[Crash], bool], budget: Budget, chance: random.Random
) -> tuple[Path, Crash] | None:
    path: Path | None = None  # None means that we have to start clean
    hiccups = 0
    while not budget.is_empty():
        try:
            if path is None:
                phone.start_clean()
                path = ()
            screen = phone.look()
            action, _ = chance.choice(possible_actions(screen))
            phone.do(action, screen)
            path = (*path, action)
            crash = phone.crash()
        except NotOnScreen:
            continue
        except PhoneError:  # phones freeze sometimes, and the other ways may start clean then too
            hiccups += 1
            if hiccups == HICCUPS:
                raise
            path = None
            continue
        if crash:
            if fits(crash):
                return path, crash
            path = None
    return None
