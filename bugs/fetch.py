"""Our list of bugs, and the files they need.

App files and bug reports are not part of this project, because other people made them. They are downloaded
from the same place every time and checked: if one is not exactly what we tested with, we stop.
"""

import hashlib
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

LIST = Path(__file__).parent / "bugs.json"
DOWNLOADS = Path(__file__).parents[1] / "downloads"
THEMIS = "https://raw.githubusercontent.com/the-themis-benchmarks/home/5d68e96f1fa38e5c242813e37ef3ba546106f326/"


def all_bugs() -> list[dict]:
    return json.loads(LIST.read_text("utf-8"))


def bug(bug_id: str) -> dict:
    return next(b for b in all_bugs() if b["id"] == bug_id)


def save(bugs: list[dict]) -> None:
    """Add these bugs to the list. Ones with the same ID are replaced."""
    new = {bug["id"] for bug in bugs}
    bugs = [bug for bug in all_bugs() if bug["id"] not in new] + bugs
    LIST.write_text(json.dumps(bugs, indent=1, ensure_ascii=False) + "\n", "utf-8", newline="\n")


def app_file(bug: dict) -> Path:
    return fetch(bug["app_file"], bug["app_sha256"], DOWNLOADS / bug["id"] / "app.apk")


def start_files(bug: dict) -> dict[str, Path]:
    """Files that must be on the phone before the app opens: place on the phone -> file on this computer."""
    return {
        place: fetch(file["from"], file["sha256"], DOWNLOADS / bug["id"] / place.split("/")[-1])
        for place, file in bug.get("files", {}).items()
    }


def report_text(bug: dict) -> tuple[str, str]:
    """Title and text of the bug report, exactly as we tested it. Later comments are left out."""
    file = DOWNLOADS / bug["id"] / "report.json"
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(download_report(bug["report"])), "utf-8")
    report = json.loads(file.read_text("utf-8"))
    if report_sha256(report) != bug["report_sha256"]:
        raise ValueError(f"Somebody changed this bug report since we tested it: {bug['report']}")
    return report["title"], report["body"]


def report_sha256(report: dict) -> str:
    return hashlib.sha256(json.dumps([report["title"], report["body"]]).encode()).hexdigest()


def download_report(link: str) -> dict:
    owner, project, _, number = link.removeprefix("https://github.com/").split("/")
    request = urllib.request.Request(f"https://api.github.com/repos/{owner}/{project}/issues/{number}")
    if token := os.environ.get("GITHUB_TOKEN"):  # GitHub allows more downloads with it
        request.add_header("Authorization", f"Bearer {token}")
    issue = json.loads(_open(request))
    return {"title": issue["title"], "body": (issue["body"] or "").replace("\r\n", "\n")}


def fetch(address: str, sha256: str, to: Path) -> Path:
    if not to.exists() or _sha256(to) != sha256:
        to.parent.mkdir(parents=True, exist_ok=True)
        to.write_bytes(download(address))
        if _sha256(to) != sha256:
            raise ValueError(f"This is not the file we tested with: {address}")
    return to


def download(address: str) -> bytes:
    """Get a file from the internet, or from our own small files. Short addresses are inside the Themis project."""
    if address.startswith("bugs/files/"):
        return (Path(__file__).parents[1] / address).read_bytes()
    url = address if address.startswith("https:") else THEMIS + urllib.parse.quote(address)
    return _open(url)


def _open(address: str | urllib.request.Request) -> bytes:
    """Websites are down for a moment now and then. That must not end a test of several hours."""
    for wait in (5, 20, 60, None):
        try:
            with urllib.request.urlopen(address, timeout=100) as answer:
                return answer.read()
        except OSError as error:
            if wait is None or getattr(error, "code", 503) < 500:  # "not found" will not get better
                raise
            time.sleep(wait)
    raise AssertionError("not reachable")


def _sha256(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()
