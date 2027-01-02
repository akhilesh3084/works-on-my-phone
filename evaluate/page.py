"""Collects everything the results page shows, from the same files that hold the results.

python -m evaluate.page runs        writes site/public/data.json and the photos next to it
"""

import json
import shutil
import sys
from pathlib import Path

from PIL import Image

from bugs.fetch import all_bugs, report_text
from evaluate.score import ENOUGH, RESULTS, WAYS
from works_on_my_phone.report.result import Result
from works_on_my_phone.report.words import plain_steps

SITE = Path(__file__).parents[1] / "site" / "public"
HEIGHT = 720  # photos are made smaller, so the page loads fast on a phone


def main(folder: str) -> None:
    results = json.loads(RESULTS.read_text("utf-8"))
    shutil.rmtree(SITE / "photos", ignore_errors=True)
    table = {bug_id: tries for part in results.values() for bug_id, tries in part["table"].items()}
    bugs = [_bug(bug, table[bug["id"]], Path(folder)) for bug in all_bugs() if bug["id"] in table]
    summary = {key: value for key, value in results["final"].items() if key != "table"}
    data = {"summary": summary, "bugs": bugs}
    (SITE / "data.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", "utf-8", newline="\n")


def _bug(bug: dict, tries: dict, folder: Path) -> dict:
    title, _ = report_text(bug)
    shown = {name: bug[name] for name in ("id", "app", "set", "report")}
    shown["title"] = title.replace("`", "").strip()[:140]
    shown["tries"] = {way: [one["right"] for one in tries[way]] for way in WAYS}
    shown["found"] = {way: sum(shown["tries"][way]) >= ENOUGH for way in WAYS}
    good = next((one for one in tries["full"] if one["right"]), None)
    if good:
        source = next(folder.rglob(f"full/{bug['id']}-{good['try']}"))
        result = Result.load(source / "result.json")
        shown |= {"steps": plain_steps(result.path), "crash": result.crash.short, "repeats": result.repeats}
        shown |= {"choices": result.choices, "seconds": result.seconds, "photos": _photos(source, bug["id"])}
    return shown


def _photos(source: Path, bug_id: str) -> list[str]:
    """One small photo per step, in order."""
    names = []
    for number, file in enumerate(sorted(source.glob("step-*.jpg"), key=lambda f: int(f.stem.split("-")[1])), 1):
        name = f"photos/{bug_id}-{number}.webp"
        (SITE / name).parent.mkdir(parents=True, exist_ok=True)
        with Image.open(file) as photo:
            photo.thumbnail((HEIGHT, HEIGHT))
            photo.save(SITE / name, quality=70)
        names.append(name)
    return names


if __name__ == "__main__":
    main(*sys.argv[1:])
