"""Adds up all tries and says whether the difference could be luck.

A way finds a bug when at least 2 of its 3 tries find it. To compare two ways we look only at the bugs where
they disagree. If both were equally good, each disagreement would be a coin flip, so we calculate how often
coins would fall this unevenly (the sign test).

    python -m evaluate.score runs        reads every score.json and writes evaluate/results.json
"""

import json
import sys
from math import comb
from pathlib import Path

RESULTS = Path(__file__).parent / "results.json"
WAYS = ("random", "simple", "full")
ENOUGH = 2  # of 3 tries


def add_up(tries: list[dict]) -> dict:
    """Results by bug and way, with the totals."""
    bugs = sorted({one["bug"] for one in tries})
    table = {
        bug: {
            way: sorted((t for t in tries if t["bug"] == bug and t["way"] == way), key=lambda t: t["try"])
            for way in WAYS
        }
        for bug in bugs
    }
    found = {way: [bug for bug in bugs if sum(t["right"] for t in table[bug][way]) >= ENOUGH] for way in WAYS}
    once = {way: [bug for bug in bugs if any(t["right"] for t in table[bug][way])] for way in WAYS}
    wrong = {way: sum(t["answered"] and not t["right"] for t in tries if t["way"] == way) for way in WAYS}
    return {
        "bugs": len(bugs),
        "found": {way: len(found[way]) for way in WAYS},
        "found_at_least_once": {way: len(once[way]) for way in WAYS},
        "wrong_answers": wrong,
        "full_against_random": compare(found["full"], found["random"]),
        "full_against_simple": compare(found["full"], found["simple"]),
        "table": table,
    }


def compare(ours: list[str], theirs: list[str]) -> dict:
    more, fewer = len(set(ours) - set(theirs)), len(set(theirs) - set(ours))
    return {"only_we_found": more, "only_they_found": fewer, "chance_of_luck": round(chance_of_luck(more, fewer), 4)}


def chance_of_luck(more: int, fewer: int) -> float:
    """How often fair coins would fall at least this unevenly, in either direction."""
    flips = more + fewer
    if flips == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(flips, k) for k in range(max(more, fewer), flips + 1)) / 2**flips)


def main(folder: str) -> None:
    tries = [json.loads(file.read_text("utf-8")) for file in sorted(Path(folder).rglob("score.json"))]
    result = add_up(tries)
    RESULTS.write_text(json.dumps(result, indent=1) + "\n", "utf-8", newline="\n")
    print(json.dumps({key: value for key, value in result.items() if key != "table"}, indent=1))
    for bug, ways in result["table"].items():
        print(f"{bug:28}", *(f"{way} {sum(t['right'] for t in ways[way])}/{len(ways[way])} " for way in WAYS))


if __name__ == "__main__":
    main(*sys.argv[1:])
