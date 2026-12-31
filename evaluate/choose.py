"""Turns "practice", "final" or a list of IDs into the bugs to run, each with its Android version.

Used by the workflows. With "check" in front, bugs that never crashed on our phone are included too.
"""

import json
import sys

from bugs.check import known_crashes
from bugs.fetch import all_bugs


def choose(wanted: list[str], only_usable: bool = True) -> list[dict]:
    """Only bugs that crashed on our phone in at least 2 of 3 tries can be used in the comparison."""
    usable = {bug_id for bug_id, seen in known_crashes().items() if seen["crashed"] >= 2}
    return [
        {"bug": bug["id"], "android": bug.get("android", 25)}
        for bug in all_bugs()
        if (bug["set"] in wanted or bug["id"] in wanted) and (bug["id"] in usable or not only_usable)
    ]


if __name__ == "__main__":
    check = sys.argv[1] == "check"
    print("bugs=" + json.dumps(choose(" ".join(sys.argv[1:]).split(), only_usable=not check)))
