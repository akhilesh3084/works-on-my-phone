"""One guess about how a crash happens. The planner writes these, the search follows them."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Idea:
    steps: tuple[str, ...]
    texts: tuple[str, ...] = ("test",)  # what to type into text boxes
