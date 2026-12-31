"""Turns "practice", "final" or a list of IDs into the bugs to run. Used by the workflow."""

import json
import sys

from bugs.check import known_crashes
from bugs.fetch import all_bugs


def choose(wanted: str) -> list[str]:
    """Only bugs that crashed on our phone in at least 2 of 3 tries can be used."""
    usable = {bug_id for bug_id, seen in known_crashes().items() if seen["crashed"] >= 2}
    if wanted in ("practice", "final", "newer"):
        return [bug["id"] for bug in all_bugs() if bug["set"] == wanted and bug["id"] in usable]
    return wanted.split()


if __name__ == "__main__":
    print("bugs=" + json.dumps(choose(sys.argv[1])))
