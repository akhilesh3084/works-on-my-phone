"""Builds our bug list from Themis, a public set of real Android crashes (MIT licence).

Themis gives each bug an app file and a small script that repeats the crash.
The scripts are read as text and turned into plain steps. They are never run.

    python -m bugs.import_themis            writes bugs/bugs.json and bugs/known_steps/*.json
"""

import ast
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bugs.fetch import THEMIS, download, download_report, report_sha256, save
from works_on_my_phone.crash.log import read_trace

STEPS = Path(__file__).parent / "known_steps"
LISTING = f"https://api.github.com/repos/the-themis-benchmarks/home/git/trees/{THEMIS.split('/')[-2]}?recursive=1"
FOLDER = {"Anki-Android": "AnkiDroid"}

# The bugs we may look at while building. All others stay untouched until the final test.
PRACTICE = [
    "aphotomanager-116",
    "markor-1698",
    "anki-android-5638",
    "amazefilemanager-1796",
    "amazefilemanager-1837",
    "markor-264",
    "activitydiary-285",
    "geohashdroid-73",
    "phonograph-112",
]

# Files that must be on the phone before the app opens.
START_FILES = {
    "phonograph-112": {
        "/sdcard/Music/music1.mp3": "Phonograph/music1.mp3",
        "/sdcard/Music/music2.mp3": "Phonograph/music2.mp3",
    },
    "amazefilemanager-2647": {"/sdcard/Download/archive.tar.gz": "bugs/files/archive.tar.gz"},
}

# Some scripts expect a bigger screen, flashcards that already exist, or that somebody already went through the
# app's welcome pages. I corrected the steps of these bugs by hand, so importing again leaves them alone.
CORRECTED = [
    "activitydiary-118",
    "amazefilemanager-2647",
    "amazefilemanager-3304",
    "anki-android-10687",
    "anki-android-11586",
    "anki-android-5756",
    "anki-android-8973",
    "anki-android-9164",
    "anki-android-9914",
    "markor-1698",
    "markor-264",
    "myexpenses-744",
    "myexpenses-825",
    "omni-notes-745",
    "scarlet-notes-114",
]

TARGET_ACTIONS = {"click": "tap", "long_click": "hold", "set_text": "type", "send_keys": "type", "swipe": "swipe"}
PHONE_ACTIONS = {"press": "press", "set_orientation": "turn"}
KEYBOARD_ENTER = "com.google.android.inputmethod.latin:id/key_pos_ime_action"  # not every keyboard has this name


def read_table(text: str) -> list[dict]:
    """The bugs in the README that need no internet and no login, and run on Android 7.1."""
    bugs = []
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) < 9 or not cells[0].isdigit():
            continue
        app = re.search(r"\[([^\]]+)\]", cells[1])[1]
        link = re.search(r"https://github\.com/[\w.-]+/[\w.-]+/(?:issues|pull)/(\d+)", line)
        needs_nothing = cells[7].lower().startswith("no") and cells[8].lower().startswith("no")
        if link and needs_nothing and "7.1" in cells[6]:
            bugs.append({"id": f"{app}-{link[1]}".lower(), "app": app, "report": link[0], "number": link[1]})
    return bugs


class _FillIn(ast.NodeTransformer):
    """Replace names like FILE_NAME with the text they stand for."""

    def __init__(self, tree: ast.Module):
        set_once = [node for node in tree.body if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)]
        self.texts = {node.targets[0].id: node.value for node in set_once}
        self.tree = self.visit(tree)

    def visit_Name(self, node: ast.Name) -> ast.expr:
        return self.texts.get(node.id, node) if isinstance(node.ctx, ast.Load) else node


def steps_from_script(code: str) -> tuple[list[dict], list[str]]:
    """Turn a uiautomator2 script into plain steps. Also returns the lines that could not be turned."""
    tree = _FillIn(ast.parse(code)).tree
    main = next(node for node in tree.body if isinstance(node, ast.If))
    steps, unknown, centre = [], [], None
    for node in main.body:
        call = node.value if isinstance(node, ast.Assign | ast.Expr) else None
        if not isinstance(call, ast.Call):
            continue
        source = ast.unparse(call)
        if source.startswith("d.app_start") and steps:
            steps.append({"do": "open"})
            continue
        if source.endswith(".center()"):  # x, y = d(...).center() and then d.double_click(x, y)
            centre = _where(call.func.value)
            continue
        step = {"do": "double tap", "where": centre} if source.startswith("d.double_click") else _step(call)
        if step:
            steps.append(step)
        elif not re.match(r"(print|wait|time\.sleep|u2\.connect|d\.app_start|d\.app_current|d\.service)\b", source):
            unknown.append(source)
    return steps, unknown


def _step(call: ast.Call) -> dict | None:
    if not isinstance(call.func, ast.Attribute):
        return None
    name, on = call.func.attr, call.func.value
    values = [arg.value for arg in call.args if isinstance(arg, ast.Constant)]
    values += [k.value.value for k in call.keywords if k.arg == "text" and isinstance(k.value, ast.Constant)]
    where = _where(on)
    if where and where[0].get("resourceId") == KEYBOARD_ENTER:
        return {"do": "press", "text": "enter"}
    if where and name in TARGET_ACTIONS:
        step = {"do": TARGET_ACTIONS[name], "where": where}
        return step | ({"text": values[0]} if values and name != "click" else {})
    if ast.unparse(on) == "d(scrollable=True).scroll" and name == "to":
        return {"do": "scroll to", "text": values[0]}
    if ast.unparse(on) == "d" and name in ("swipe", "drag"):
        return {"do": "swipe", "from": values[:2], "to": values[2:4]}
    if ast.unparse(on) == "d" and name == "swipe_ext" and values[0] == "up":
        return {"do": "swipe", "from": [0.5, 0.7], "to": [0.5, 0.3]}
    if ast.unparse(on) == "d" and name in PHONE_ACTIONS and values:
        return {"do": PHONE_ACTIONS[name], "text": values[0]}
    return None


def _where(node: ast.expr) -> list[dict] | None:
    """d(text="A").child(index="1") becomes [{"text": "A"}, {"index": "1"}]."""
    if not isinstance(node, ast.Call):
        return None
    look = {k.arg: k.value.value for k in node.keywords if isinstance(k.value, ast.Constant)}
    if isinstance(node.func, ast.Name) and node.func.id == "d":
        return [look]
    if isinstance(node.func, ast.Attribute) and node.func.attr == "xpath":
        return [{"xpath": node.args[0].value}]
    if isinstance(node.func, ast.Attribute) and node.func.attr == "child":
        parent = _where(node.func.value)
        return [*parent, look] if parent else None
    return None


def main() -> None:
    listing = [item for item in json.loads(download(LISTING))["tree"] if item["type"] == "blob"]
    bugs = read_table(download("README.md").decode("utf-8", errors="ignore"))

    def fill_in(bug: dict) -> tuple[dict, list[str]]:
        number, folder = bug.pop("number"), FOLDER.get(bug["app"], bug["app"]) + "/"
        mine = [
            i["path"] for i in listing if i["path"].startswith(folder) and re.search(rf"(?<!\d){number}\b", i["path"])
        ]
        app_file = next(path for path in mine if path.endswith(".apk"))
        script = next((path for path in mine if path.endswith(".py")), None)
        record = next(path for path in mine if path.endswith(".txt"))
        crash = read_trace(download(record).decode("utf-8", errors="ignore"))
        steps, unknown = steps_from_script(download(script).decode("utf-8", errors="ignore")) if script else ([], [])
        if bug["id"] not in CORRECTED:
            (STEPS / f"{bug['id']}.json").write_text(json.dumps(steps, indent=1, ensure_ascii=False) + "\n", "utf-8")
        bug["report_sha256"] = report_sha256(download_report(bug["report"]))
        bug["set"] = "practice" if bug["id"] in PRACTICE else "final"
        bug |= {"app_file": app_file, "app_sha256": sha256(download(app_file)), "themis_crash": crash.short}
        if bug["id"] in START_FILES:
            files = START_FILES[bug["id"]].items()
            bug["files"] = {place: {"from": path, "sha256": sha256(download(path))} for place, path in files}
        return bug, unknown

    def sha256(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    with ThreadPoolExecutor(8) as pool:
        filled = list(pool.map(fill_in, bugs))
    save([bug for bug, _ in filled])
    for bug, unknown in filled:
        steps = json.loads((STEPS / f"{bug['id']}.json").read_text("utf-8"))
        print(f"{bug['id']:26} {len(steps):2} steps  {bug['themis_crash']}  {unknown or ''}")


if __name__ == "__main__":
    main()
