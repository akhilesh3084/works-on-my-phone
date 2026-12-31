"""Our list of bugs, and the files they need.

App files are not part of this project. They are downloaded once, always from the same place, and checked:
if a file is not exactly the one we tested with, we stop.
"""

import hashlib
import json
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
    LIST.write_text(json.dumps(bugs, indent=1, ensure_ascii=False) + "\n", "utf-8", newline="\n")


def app_file(bug: dict) -> Path:
    return fetch(bug["app_file"], bug["app_sha256"], DOWNLOADS / bug["id"] / "app.apk")


def start_files(bug: dict) -> dict[str, Path]:
    """Files that must be on the phone before the app opens: place on the phone -> file on this computer."""
    return {
        place: fetch(file["from"], file["sha256"], DOWNLOADS / bug["id"] / place.split("/")[-1])
        for place, file in bug.get("files", {}).items()
    }


def fetch(address: str, sha256: str, to: Path) -> Path:
    if not to.exists() or _sha256(to) != sha256:
        to.parent.mkdir(parents=True, exist_ok=True)
        to.write_bytes(download(address))
        if _sha256(to) != sha256:
            raise ValueError(f"This is not the file we tested with: {address}")
    return to


def download(address: str) -> bytes:
    """Get a file from the internet. Short addresses are inside the Themis project."""
    url = address if address.startswith("https:") else THEMIS + urllib.parse.quote(address)
    with urllib.request.urlopen(url, timeout=100) as answer:
        return answer.read()


def _sha256(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()
