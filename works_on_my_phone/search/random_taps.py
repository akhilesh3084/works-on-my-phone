"""Taps around without thinking. This is what the AI has to beat."""

import random
from collections.abc import Callable

from works_on_my_phone.crash.log import Crash
from works_on_my_phone.phone.actions import possible_actions
from works_on_my_phone.phone.device import NotOnScreen, Phone
from works_on_my_phone.search.explorer import Budget
from works_on_my_phone.search.replay import Path


def tap_randomly(
    phone: Phone, fits: Callable[[Crash], bool], budget: Budget, chance: random.Random
) -> tuple[Path, Crash] | None:
    phone.start_clean()
    path: Path = ()
    while not budget.is_empty():
        screen = phone.look()
        action, _ = chance.choice(possible_actions(screen))
        try:
            phone.do(action, screen)
        except NotOnScreen:
            continue
        path = (*path, action)
        if crash := phone.crash():
            if fits(crash):
                return path, crash
            phone.start_clean()
            path = ()
    return None
