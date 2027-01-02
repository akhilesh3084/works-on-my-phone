"""Removes the steps that a crash does not need.

The search wanders, so its path can hold 20 actions when 4 are enough. We leave out a part, perform the rest
from a clean start, and keep the shorter path only if the same crash comes back. Big parts first, then pairs,
then single steps. Pairs can undo each other, such as opening and closing a menu, so they have to go together.
"""

from works_on_my_phone.crash.log import Crash
from works_on_my_phone.phone.device import Phone
from works_on_my_phone.search.replay import Path, crashes_again


def shorten(phone: Phone, path: Path, crash: Crash, tries: int = 30) -> Path:
    # Variations disturb the app after every step, but usually only the last disturbance matters.
    calmer = keep_last_disturbance(path)
    if calmer != path and crashes_again(phone, calmer, crash):
        path = calmer
    size = max(1, len(path) // 2)
    while True:
        start = 0
        while start < len(path) - 1:  # the last action causes the crash, so it always stays
            end = min(start + size, len(path) - 1)
            shorter = path[:start] + path[end:]
            if tries == 0:
                return path
            tries -= 1
            if crashes_again(phone, shorter, crash):
                path = shorter
            else:
                start += 1 if size == 2 else size
        if size == 1:
            return path
        size = size // 2 if size > 3 else size - 1


def keep_last_disturbance(path: Path) -> Path:
    """Remove actions like turning the phone, except the last group of them."""
    end = max((i for i, action in enumerate(path) if action.on is None), default=-1)
    start = end
    while start >= 0 and path[start].on is None:
        start -= 1
    return tuple(action for i, action in enumerate(path) if action.on is not None or start < i <= end)
