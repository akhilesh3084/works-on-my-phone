"""The only file that talks to Google's AI.

Two kinds of question go out:
  decide  picks from a list and gives a probability for every option (Gemini Decision 2)
  write   returns data in a fixed shape (a Gemini Flash model)
"""

import os
from collections.abc import Callable
from pathlib import Path

from google import genai

from works_on_my_phone.brain.limits import MinuteLimit
from works_on_my_phone.brain.saved import SavedAnswers

DECIDER = "gemini-decision-2"
WRITER = "gemini-3.5-flash-lite"
WAITS = (5, 15, 30, 60, 60)  # seconds before each new attempt when Google is busy
ANSWER_TIME = 30  # seconds we wait for one answer. Without a limit, a lost connection would hang forever
BUSY = (408, 429, 500, 502, 503, 504)  # the codes that mean "try again later"


class OutOfFreeCalls(Exception):
    """Today's free calls are used up. Saved answers stay, so running again tomorrow continues from here."""


class Blocked(Exception):
    """Google refused to read this text."""


class Gemini:
    def __init__(self, saved: SavedAnswers, share: float = 1.0, client: genai.Client | None = None):
        """share: which part of the free limit we may use, when several phones work at the same time."""
        self.saved = saved
        options = {"api_version": "v1beta", "timeout": int(ANSWER_TIME * 1000)}
        self.client = client or genai.Client(api_key=read_key(), http_options=options)
        self.limits = {
            DECIDER: MinuteLimit(int(180 * share), int(45_000 * share)),  # Google allows 200 and 50,000
            WRITER: MinuteLimit(max(1, int(10 * share)), int(200_000 * share)),
        }
        self.calls = 0

    @property
    def waited(self) -> float:
        return sum(limit.waited for limit in self.limits.values())

    def decide(self, text: str, questions: dict) -> dict:
        """Answers by question name: a probability for yes/no, or a probability per option for a choice."""

        def send() -> dict:
            result = self.client.decisions.create(model=DECIDER, input=text, questions=questions)
            return {
                name: answer.noul if answer.type == "noul" else dict(answer.probabilities)
                for name, answer in result.answers.items()
            }

        return self._ask(DECIDER, {"input": text, "questions": questions}, send)

    def write(self, prompt: str, shape: dict) -> dict:
        """An answer in the given shape (a JSON schema)."""

        def send() -> dict:
            form = {"type": "text", "mime_type": "application/json", "schema": shape}
            result = self.client.interactions.create(model=WRITER, input=prompt, response_format=form)
            return {"text": result.output_text}

        return self._ask(WRITER, {"input": prompt, "shape": shape}, send)

    def _ask(self, model: str, request: dict, send: Callable[[], dict]) -> dict:
        request = {"model": model} | request
        if (answer := self.saved.get(request)) is not None:
            return answer
        limit = self.limits[model]
        for wait in (*WAITS, None):
            limit.wait_for(len(str(request)) // 4)  # one token is about 4 letters
            try:
                answer = send()
            except Exception as error:
                code = getattr(error, "status_code", None) or getattr(error, "code", None)
                text = str(error).lower()
                if code == 400 and any(word in text for word in ("safety", "prohibited", "blocklist", "blocked")):
                    raise Blocked(str(error)) from error
                if code == 429 and (wait is None or "perday" in text or "per day" in text):
                    raise OutOfFreeCalls(str(error)) from error
                name = type(error).__name__.lower()
                no_answer = code is None and ("connect" in name or "timeout" in name)
                if wait is None or not (code in BUSY or no_answer):
                    raise
                limit.pause(wait)
            else:
                self.calls += 1
                self.saved.put(request, answer)
                return answer
        raise AssertionError("not reachable")


def read_key() -> str:
    """The key comes from the environment or from the .env file. It is never printed or saved elsewhere."""
    if key := os.environ.get("GEMINI_API_KEY"):
        return key
    file = Path(".env")
    for line in file.read_text("utf-8").splitlines() if file.exists() else []:
        name, _, value = line.partition("=")
        if name.strip() == "GEMINI_API_KEY" and value.strip():
            return value.strip().strip("\"'")
    raise SystemExit("No Gemini key. Make a free one at https://aistudio.google.com/apikey and put it in .env")
