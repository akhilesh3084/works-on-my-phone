"""Checks which bugs really crash on our phone, by performing the known steps.

Each bug's steps run 3 times, each from a clean start. The crash that we see is saved as the known crash,
and later the tool's answers are compared with it. A bug that does not crash here cannot be used.

    python -m bugs.check emulator-5554 markor-1698 markor-264
"""

import json
import sys
import time
from pathlib import Path

import uiautomator2

from bugs.fetch import all_bugs, app_file, bug, start_files
from works_on_my_phone.crash.log import Crash
from works_on_my_phone.crash.match import same_crash
from works_on_my_phone.phone.actions import Action
from works_on_my_phone.phone.adb import PhoneError
from works_on_my_phone.phone.device import Phone

STEPS = Path(__file__).parent / "known_steps"
KNOWN = Path(__file__).parent / "known_crashes.json"
LOGS = Path(__file__).parents[1] / "runs" / "logs"  # the phone's log, saved when the steps did not cause a crash
PAUSE = 1.5  # seconds between two steps, for slow screens


def run_known_steps(phone: Phone, steps: list[dict]) -> Crash | None:
    """Start clean, perform the steps, and return the crash if there is one."""
    phone.start_clean()
    time.sleep(PAUSE)
    for step in steps:
        _perform(phone, step)
        time.sleep(PAUSE)
        if crash := phone.crash():
            return crash
    time.sleep(PAUSE)
    return phone.crash()


def _perform(phone: Phone, step: dict) -> None:
    ui, do, text = phone.ui, step["do"], step.get("text")
    if do == "turn":
        ui.set_orientation(text)
    elif do == "press" and text == "enter":
        phone.do(Action("enter"))
    elif do == "press":
        ui.press(text)
    elif do in ("open", "restart"):
        phone.do(Action(do))
    elif do == "swipe" and "where" not in step:
        ui.swipe(*step["from"], *step["to"], 0.3)
    elif do == "scroll to":
        ui(scrollable=True).scroll.to(text=text)
    else:
        element = _find(ui, step["where"])
        if not element.wait(timeout=5) and not _scroll_to(ui, step["where"]):
            raise PhoneError(f"not on the screen: {step['where']}, only {_on_the_screen(phone)}")
        _use(ui, element, do, text)


def _on_the_screen(phone: Phone) -> list[str]:
    return [f"{one.kind} {one.label or one.name}" for one in phone.look().elements]


def _scroll_to(ui, where: list[dict]) -> bool:
    """The scripts were made on a bigger screen, so here some things are further down."""
    lists = ui(scrollable=True)
    try:
        return "xpath" not in where[0] and lists.exists and lists.scroll.to(**_look(where[0]))
    except uiautomator2.exceptions.UiObjectNotFoundError:
        return False


def _use(ui, element, do: str, text: str | None) -> None:
    if do == "tap":
        element.click()
    elif do == "double tap":
        ui.double_click(*element.center(), duration=0.1)
    elif do == "hold":
        element = element.get() if "xpath" in type(element).__name__.lower() else element
        ui.long_click(*element.center(), 1.0)  # shorter ones count as a tap on a slow phone
    elif do == "type":
        element.set_text(text)
    elif do == "swipe":
        element.swipe(text)


def _find(ui, where: list[dict]):
    """[{"text": "A"}, {"index": 1}] means the second child inside the element that says A."""
    if "xpath" in where[0]:
        return ui.xpath(where[0]["xpath"])
    element = ui(**_look(where[0]))
    for inside in where[1:]:
        element = element.child(**_look(inside))
    return element


def _look(where: dict) -> dict:
    look = {key: int(value) if key in ("index", "instance") else value for key, value in where.items()}
    if name := look.pop("resourceId", None):  # test versions of apps can have a longer package name
        look["resourceIdMatches"] = f".*:id/{name.split('/')[-1]}"
    return look


def check(phone: Phone, bug: dict, tries: int = 3) -> dict:
    """What happened on our phone: how often it crashed, and with which crash."""
    steps = json.loads((STEPS / f"{bug['id']}.json").read_text("utf-8"))
    crashes, problems = [], []
    phone.files = start_files(bug)
    try:
        phone.install(app_file(bug))
    except PhoneError as error:
        return {"crashed": 0, "of": tries, "problems": [f"cannot be installed: {str(error)[-200:]}"]}
    try:
        for number in range(tries if steps else 0):
            try:
                if crash := run_known_steps(phone, steps):
                    crashes.append(crash)
                else:
                    LOGS.mkdir(parents=True, exist_ok=True)
                    (LOGS / f"{bug['id']}-{number + 1}.txt").write_text(phone.log(), "utf-8")
                    problems.append(f"no crash, on the screen: {_on_the_screen(phone)}")
            except (PhoneError, uiautomator2.exceptions.BaseException) as error:
                problems.append(str(error)[:700])
    finally:
        phone.remove()
    same = [crash for crash in crashes if same_crash(crash, crashes[0])]
    result = {"crashed": len(same), "of": tries}
    if same:
        places = (same[0].app_places or same[0].places)[:5]
        result["crash"] = Crash(same[0].error, same[0].message, places, "").to_json()
    return result | ({"problems": problems} if problems else {})


def known_crashes() -> dict[str, dict]:
    """What happened with every bug on our phone, by bug ID."""
    return json.loads(KNOWN.read_text("utf-8")) if KNOWN.exists() else {}


def main(phone_id: str, *bug_ids: str) -> None:
    phone = Phone(phone_id)
    for bug_id in bug_ids or [b["id"] for b in all_bugs()]:
        begin = time.monotonic()
        result = check(phone, bug(bug_id))
        known = known_crashes() | {bug_id: result}
        KNOWN.write_text(json.dumps(known, indent=1, sort_keys=True) + "\n", "utf-8", newline="\n")
        crash = Crash.from_json(result["crash"]).short if "crash" in result else "no crash"
        problems = result.get("problems", "")
        print(
            f"{bug_id:26} {result['crashed']}/{result['of']}  {crash}  {time.monotonic() - begin:.0f}s {problems}",
            flush=True,
        )


if __name__ == "__main__":
    main(*sys.argv[1:])
