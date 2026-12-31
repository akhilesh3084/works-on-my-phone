"""Decides whether two crashes are the same bug.

Two crashes are the same when the error has the same type and it happened in the same place in the app's code.
Line numbers are ignored, because they move whenever somebody edits the file.
"""

import re

from works_on_my_phone.crash.log import Crash


def same_crash(one: Crash, two: Crash, nearest: int = 1) -> bool:
    """Compare the nearest place in the code. Allow more places when the other phone had another app version."""
    return one.error == two.error and bool(set(_places(one)[:nearest]) & set(_places(two)[:nearest]))


def _places(crash: Crash) -> list[str]:
    """Places in the app's code say the most. Without any, use all of them."""
    places = crash.app_places or crash.places
    # The compiler numbers its small helper functions (lambda$save$4), and the numbers change with every build.
    return [re.sub(r"(lambda\$\w+?)\$\d+", r"\1", place) for place in places]
