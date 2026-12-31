"""The command.

works-on-my-phone find app.apk report.txt      looks for the steps that cause the crash
works-on-my-phone repeat result.json app.apk   performs the steps again
"""

import argparse
import sys
from pathlib import Path

from works_on_my_phone.brain.gemini import Gemini, OutOfFreeCalls
from works_on_my_phone.brain.saved import SavedAnswers
from works_on_my_phone.phone.adb import PhoneError, running_phones
from works_on_my_phone.phone.device import Phone
from works_on_my_phone.report.photos import take_photos
from works_on_my_phone.report.reply import write_reply
from works_on_my_phone.report.result import Result
from works_on_my_phone.report.words import plain_steps
from works_on_my_phone.search.replay import count_repeats
from works_on_my_phone.solve import solve


def main() -> None:
    options = _read_options()
    try:
        done = _find(options) if options.command == "find" else _repeat(options)
    except (PhoneError, OutOfFreeCalls) as problem:
        sys.exit(f"Stopped: {problem}")
    sys.exit(0 if done else 1)


def _find(options: argparse.Namespace) -> bool:
    title, _, report = options.report.read_text("utf-8").strip().partition("\n")
    gemini = Gemini(SavedAnswers(Path("answers")))
    phone = Phone(options.phone or _only_phone())
    phone.install(options.app)
    result = solve(phone, gemini, title, report)
    result.save(options.out)
    if result.found:
        take_photos(phone, result.path, options.out)
    (options.out / "reply.md").write_text(write_reply(result), "utf-8")
    print("\n" + ("Found it:" if result.found else "Not found."))
    for number, step in enumerate(plain_steps(result.path) if result.found else [], 1):
        print(f"  {number}. {step}")
    print(f"Everything is in {options.out}")
    return result.found


def _repeat(options: argparse.Namespace) -> bool:
    result = Result.load(options.result)
    phone = Phone(options.phone or _only_phone())
    phone.install(options.app)
    repeats = count_repeats(phone, result.path, result.crash)
    print(f"Crashed in {repeats} of 3 tries: {result.crash.short}")
    return repeats > 0


def _only_phone() -> str:
    phones = running_phones()
    if len(phones) != 1:
        raise PhoneError(f"Start one virtual phone, or choose one with --phone. Running now: {phones or 'none'}")
    return phones[0]


def _read_options() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="works-on-my-phone", description="Finds the steps that make an app crash.")
    commands = parser.add_subparsers(dest="command", required=True)
    find = commands.add_parser("find", help="look for the steps")
    find.add_argument("app", type=Path, help="the app file (.apk)")
    find.add_argument("report", type=Path, help="a text file: the title on the first line, then the bug report")
    find.add_argument("--out", type=Path, default=Path("runs/latest"), help="where to save the answer")
    repeat = commands.add_parser("repeat", help="perform the steps of an earlier answer again")
    repeat.add_argument("result", type=Path, help="the result.json of the answer")
    repeat.add_argument("app", type=Path, help="the app file (.apk)")
    for command in (find, repeat):
        command.add_argument("--phone", help="the virtual phone to use, such as emulator-5554. It will be wiped.")
    return parser.parse_args()


if __name__ == "__main__":
    main()
