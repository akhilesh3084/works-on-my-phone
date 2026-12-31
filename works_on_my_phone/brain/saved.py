"""Saves every AI answer in a file, so the same question is never paid for twice.

The try number is part of the question. Otherwise the second and third try of a test would only copy the first.
"""

import hashlib
import json
from pathlib import Path


class SavedAnswers:
    def __init__(self, folder: Path, try_number: int = 1):
        self.folder, self.try_number = folder, try_number

    def get(self, request: dict) -> dict | None:
        file = self._file(request)
        return json.loads(file.read_text("utf-8")) if file.exists() else None

    def put(self, request: dict, answer: dict) -> None:
        file = self._file(request)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(answer), "utf-8")

    def _file(self, request: dict) -> Path:
        question = json.dumps([request, self.try_number], sort_keys=True)
        return self.folder / f"{hashlib.sha256(question.encode()).hexdigest()}.json"
