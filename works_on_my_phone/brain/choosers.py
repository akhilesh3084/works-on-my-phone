"""The question we ask at every step.

The search does not care who answers. The AI (gemini.py) and the scripted choosers in our tests both fit here.
"""

from dataclasses import dataclass
from typing import Protocol

from works_on_my_phone.phone.screen import Screen


@dataclass(frozen=True)
class Situation:
    """Everything needed to choose the next action."""

    complaint: str  # what the user wrote
    steps: tuple[str, ...]  # the checklist
    step: int  # which step we are working on, 0 is the first
    done: tuple[str, ...]  # what we did since the clean start, in words
    screen: Screen
    options: tuple[str, ...]  # what we can do now, in words


@dataclass(frozen=True)
class Choice:
    """Probabilities between 0 and 1."""

    step_done: float  # is the current step finished?
    now: tuple[float, ...]  # for each option: is it the right one for the current step?
    after: tuple[float, ...]  # the same, in case the current step is finished and we move to the next one


class Chooser(Protocol):
    def choose(self, situation: Situation) -> Choice: ...
