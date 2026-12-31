"""Adds up all tries and says whether the difference could be luck.

A way finds a bug when at least 2 of its 3 tries find it. To compare two ways we look only at the bugs where
they disagree. If both were equally good, each disagreement would be a coin flip, so we calculate how often
coins would fall this unevenly (the sign test).

    python -m evaluate.score runs        reads every score.json, writes evaluate/results.json and the README's table

The practice bugs and the newer bugs are added up separately, so they never make the final numbers look better.
"""

import json
import sys
from math import comb
from pathlib import Path

from bugs.fetch import all_bugs

RESULTS = Path(__file__).parent / "results.json"
README = Path(__file__).parents[1] / "README.md"
MARKS = ("<!-- results start -->\n", "<!-- results end -->")  # the README's table is written between these
SETS = {"final": "Real bugs, locked before the test", "newer": "Reported after 18 December 2026"}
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


def readme_table(results: dict) -> str:
    """The numbers for the README, so that they always come from the results file."""
    lines = ["| | Bugs | This tool | AI without the search | Random tapping |", "|---|---|---|---|---|"]
    for name, words in SETS.items():
        if name in results:
            numbers, found = results[name]["bugs"], results[name]["found"]
            lines.append(f"| {words} | {numbers} | **{found['full']}** | {found['simple']} | {found['random']} |")
    return "\n".join(lines) + "\n"


def main(folder: str) -> None:
    tries = [json.loads(file.read_text("utf-8")) for file in sorted(Path(folder).rglob("score.json"))]
    sets = {bug["id"]: bug["set"] for bug in all_bugs()}
    results = {}
    for name in ("final", "newer", "practice"):
        if part := [one for one in tries if sets[one["bug"]] == name]:
            results[name] = add_up(part)
    RESULTS.write_text(json.dumps(results, indent=1) + "\n", "utf-8", newline="\n")
    before, _, rest = README.read_text("utf-8").partition(MARKS[0])
    README.write_text(
        before + MARKS[0] + readme_table(results) + MARKS[1] + rest.partition(MARKS[1])[2], "utf-8", newline="\n"
    )
    for name, result in results.items():
        print(name, json.dumps({key: value for key, value in result.items() if key != "table"}, indent=1))
        for bug, ways in result["table"].items():
            print(f"{bug:28}", *(f"{way} {sum(t['right'] for t in ways[way])}/{len(ways[way])} " for way in WAYS))


if __name__ == "__main__":
    main(*sys.argv[1:])
