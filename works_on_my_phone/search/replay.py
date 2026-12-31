"""Performs a list of actions again from a clean start. This is how we go back, and how we check an answer."""

from works_on_my_phone.crash.log import Crash
from works_on_my_phone.crash.match import same_crash
from works_on_my_phone.phone.actions import Action
from works_on_my_phone.phone.adb import PhoneError
from works_on_my_phone.phone.device import Phone

Path = tuple[Action, ...]


def replay(phone: Phone, path: Path) -> Crash | None:
    """Start clean and do every action. Stops at the first crash. Raises NotOnScreen if a button is missing."""
    phone.start_clean()
    for action in path:
        phone.do(action)
        if crash := phone.crash():
            return crash
    return None


def crashes_again(phone: Phone, path: Path, crash: Crash) -> bool:
    """Does this path cause this crash?"""
    try:
        again = replay(phone, path)
    except PhoneError:
        return False
    return again is not None and same_crash(again, crash)


def count_repeats(phone: Phone, path: Path, crash: Crash, tries: int = 3) -> int:
    """How many clean tries cause the crash. One lucky crash is not an answer."""
    return sum(crashes_again(phone, path, crash) for _ in range(tries))
