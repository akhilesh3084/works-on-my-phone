"""One try of one bug, in one of three ways:

  random   taps around without thinking
  simple   the AI chooses, but never goes back and never tries variations
  full     the whole tool

Every way gets 10 minutes. The AI ways may also ask only 100 times which action is next.

    python -m evaluate.run emulator-5554 markor-1698 full 1
"""

import json
import random
import sys
from pathlib import Path

from bugs.check import known_crashes
from bugs.fetch import app_file, bug, report_text, start_files
from works_on_my_phone.brain.gemini import Gemini
from works_on_my_phone.brain.saved import SavedAnswers
from works_on_my_phone.crash.log import Crash
from works_on_my_phone.crash.match import same_crash
from works_on_my_phone.phone.adb import PhoneError
from works_on_my_phone.phone.device import Phone
from works_on_my_phone.report.photos import take_photos
from works_on_my_phone.report.result import Result
from works_on_my_phone.search.explorer import Budget
from works_on_my_phone.search.random_taps import tap_randomly
from works_on_my_phone.solve import solve

WAYS = ("random", "simple", "full")
RUNS = Path(__file__).parents[1] / "runs"


def one_try(phone: Phone, bug: dict, way: str, number: int, share: float = 1.0) -> dict:
    """Run it and say whether it found the known crash of this bug."""
    known = Crash.from_json(known_crashes()[bug["id"]]["crash"])
    folder = RUNS / way / f"{bug['id']}-{number}"
    phone.files = start_files(bug)
    phone.install(app_file(bug))
    try:
        if way == "random":
            result = _random_try(phone, known, seed=f"{bug['id']} {number}")
        else:
            gemini = Gemini(SavedAnswers(RUNS / "answers", number), share)
            title, body = report_text(bug)
            result = solve(phone, gemini, title, body, full=way == "full")
        right = result.found and same_crash(result.crash, known)
        result.save(folder)
        if right and way == "full":
            take_photos(phone, result.path, folder)
    finally:
        phone.remove()
    score = {"bug": bug["id"], "way": way, "try": number, "right": right, "answered": result.found}
    score |= {"steps": len(result.path), "choices": result.choices, "seconds": result.seconds}
    (folder / "score.json").write_text(json.dumps(score), "utf-8")
    return score


def _random_try(phone: Phone, known: Crash, seed: str) -> Result:
    """Random tapping is told which crash to look for, and one lucky crash is enough. That is more than the AI gets."""
    budget = Budget(choices=float("inf"))
    found = tap_randomly(phone, lambda crash: same_crash(crash, known), budget, random.Random(seed))
    result = Result(phone.package, seconds=round(budget.used()))
    if found:
        result.path, result.crash = found
        result.repeats = result.tries
    return result


def main(phone_id: str, bug_id: str, ways: str, tries: str, share: str = "1") -> None:
    phone, failed = Phone(phone_id), []
    for number in tries.split(","):
        for way in ways.split(","):
            try:
                print(one_try(phone, bug(bug_id), way, int(number), float(share)), flush=True)
            except PhoneError as problem:  # a broken phone says nothing about the way, so this try has to run again
                failed.append(f"{way} {number}: {problem}")
    if failed:
        sys.exit("These tries did not finish, run them again:\n" + "\n".join(failed))


if __name__ == "__main__":
    main(*sys.argv[1:])
