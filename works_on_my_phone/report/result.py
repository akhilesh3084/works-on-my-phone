"""What we found, saved in one file that the reply, the results page and the score all read."""

import json
from dataclasses import dataclass, field
from pathlib import Path

from works_on_my_phone.crash.log import Crash
from works_on_my_phone.phone.actions import Action
from works_on_my_phone.search.replay import Path as Steps


@dataclass
class Result:
    app: str
    path: Steps = ()  # the steps that cause the crash, empty if nothing was found
    crash: Crash | None = None
    repeats: int = 0  # how many clean tries crashed the same way
    tries: int = 3
    question: str = ""  # what to ask the reporter when nothing was found
    needs: str = "nothing"  # login or internet, which we cannot give
    tried: list[str] = field(default_factory=list)  # everything we did, in words
    other_crashes: list[str] = field(default_factory=list)
    choices: int = 0  # how often we asked which action is next
    seconds: float = 0

    @property
    def found(self) -> bool:
        return self.crash is not None and self.repeats >= 2

    def save(self, folder: Path) -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        data = vars(self) | {"found": self.found, "path": [action.to_json() for action in self.path]}
        data["crash"] = self.crash.to_json() if self.crash else None
        file = folder / "result.json"
        file.write_text(json.dumps(data, indent=1, ensure_ascii=False), "utf-8")
        return file

    @staticmethod
    def load(file: Path) -> "Result":
        data = json.loads(file.read_text("utf-8"))
        data.pop("found")
        data["path"] = tuple(Action.from_json(action) for action in data["path"])
        data["crash"] = Crash.from_json(data["crash"]) if data["crash"] else None
        return Result(**data)
