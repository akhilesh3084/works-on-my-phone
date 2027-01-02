"""Uses the app until it crashes the way the complaint says.

At every screen the chooser gives each option a probability. We take the best one and keep the others in a
"try later" list. One rule decides when to go back: every option has a value, and when something in the list is
worth clearly more than what is in front of us, we start clean and replay the path to it.
"""

import heapq
import itertools
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

from works_on_my_phone.brain.choosers import Chooser, Situation
from works_on_my_phone.crash.log import Crash
from works_on_my_phone.crash.match import same_crash
from works_on_my_phone.phone.actions import Action, possible_actions
from works_on_my_phone.phone.adb import PhoneError
from works_on_my_phone.phone.device import NotOnScreen, Phone
from works_on_my_phone.phone.screen import Screen
from works_on_my_phone.search.idea import Idea
from works_on_my_phone.search.replay import Path
from works_on_my_phone.search.variations import try_path, variations

PROGRESS = 0.2  # each finished step makes a place more valuable
WANDERING = 0.05  # each action since the last finished step makes it less valuable
GOING_BACK = 0.3  # starting again costs time, so the other option must be this much better
WORTH_KEEPING = 0.03  # options below this probability are forgotten
HICCUPS = 5  # give up when the phone fails this often in one try
EXTRA_STEP = "All steps are done, but it has not crashed yet. Try nearby things until it crashes as the user says."


@dataclass
class Budget:
    """A try ends after this much time or this many choices, whichever comes first."""

    seconds: float = 600
    choices: float = 100
    waited: Callable[[], float] = lambda: 0.0  # time spent waiting for the free AI limit does not count
    _began: float = field(default_factory=time.monotonic)

    def used(self) -> float:
        return time.monotonic() - self._began - self.waited()

    def is_empty(self) -> bool:
        return self.choices <= 0 or self.used() > self.seconds


@dataclass(frozen=True)
class Place:
    """Where we are: which idea we follow, how we got here, and how far along the checklist we are."""

    idea: int
    path: Path = ()
    step: int = 0
    wandering: int = 0  # actions since the last finished step

    def value(self, probability: float) -> float:
        return probability + PROGRESS * self.step - WANDERING * self.wandering


@dataclass
class Explorer:
    phone: Phone
    chooser: Chooser
    fits: Callable[[Crash], bool]  # is this the crash the user means?
    budget: Budget
    go_back: bool = True  # the simple AI in our comparison never goes back
    vary: bool = True  # and never tries variations
    log: Callable[[str], None] = lambda line: None

    def find(self, complaint: str, ideas: list[Idea]) -> Iterator[tuple[Path, Crash]]:
        """Paths to the crash, until the budget runs out. Ask for the next one if a path does not repeat."""
        self.complaint, self.ideas = complaint, ideas
        self.order = itertools.count()
        self.asked = 0  # how often we asked the chooser
        self.judged: list[tuple[Crash, bool]] = []  # crashes we saw, and whether each is the one the user means
        self._start_over()

        place, screen = None, None
        hiccups = 0
        while not self.budget.is_empty():
            try:
                if place is None:
                    place, screen, crash = self._next_from_list()
                    if place is None:
                        return  # nothing left to try
                else:
                    place, screen, crash = self._one_step(place, screen)
            except PhoneError as problem:  # phones freeze sometimes, and a clean start helps
                self.log(f"  phone problem: {problem}")
                hiccups += 1
                if hiccups == HICCUPS:
                    raise
                place, crash = None, None
            if crash:
                if self._is_the_one(crash):
                    yield self.crash_path, crash
                    self._start_over()  # we are asked to go on, so something unusual was in that path
                place = None

    def _start_over(self) -> None:
        self.later: list = []  # "try later": (-value, tie breaker, place, action)
        self.tried: set[tuple] = set()
        self.varied: set[Path] = set()
        for number in range(len(self.ideas)):
            self._keep(Place(number), None, 0.6 - 0.2 * number)

    def _one_step(self, place: Place, screen: Screen) -> tuple[Place | None, Screen | None, Crash | None]:
        """Ask the chooser, then do the best action. Returns the new place, or None if we should go back."""
        idea = self.ideas[place.idea]
        steps = (*idea.steps, EXTRA_STEP)
        options = [
            (action, words)
            for action, words in possible_actions(screen, idea.texts)
            if (place.idea, place.step, screen.id, action) not in self.tried
        ]
        if not options:
            return None, None, None
        self.budget.choices -= 1
        self.asked += 1
        choice = self.chooser.choose(
            Situation(
                complaint=self.complaint,
                steps=steps,
                step=place.step,
                done=tuple(action.words() for action in place.path),
                screen=screen,
                options=tuple(words for _, words in options),
            )
        )
        scores = choice.now
        if choice.step_done >= 0.5 and place.step < len(steps) - 1:
            scores = choice.after
            place = Place(place.idea, place.path, place.step + 1)
            self.log(f"  step {place.step} of {len(idea.steps)} is done")
            if place.step == len(idea.steps) and self.vary and place.path not in self.varied:
                self.varied.add(place.path)
                return self._try_variations(place)

        ranked = sorted(zip(scores, (action for action, _ in options), strict=True), key=lambda pair: -pair[0])
        best_score, best = ranked[0]
        self.log("  best: " + ", ".join(f"{action.words()} ({score:.0%})" for score, action in ranked[:3]))
        for score, action in ranked[1:]:
            if score >= WORTH_KEEPING:
                self._keep(place, action, score)
        if self.later and -self.later[0][0] > place.value(best_score) + GOING_BACK:
            self._keep(place, best, best_score)
            return None, None, None
        return self._act(place, screen, best)

    def _act(self, place: Place, screen: Screen, action: Action) -> tuple[Place, Screen | None, Crash | None]:
        self.tried.add((place.idea, place.step, screen.id, action))
        self.log(f"  {action.words()}")
        try:
            self.phone.do(action, screen)
        except NotOnScreen:
            return place, self.phone.look(), None
        place = Place(place.idea, (*place.path, action), place.step, place.wandering + 1)
        if crash := self.phone.crash():
            self.crash_path = place.path
            return place, None, crash
        return place, self.phone.look(), None

    def _next_from_list(self) -> tuple[Place | None, Screen | None, Crash | None]:
        """Start clean and go to the most valuable thing we have not tried yet."""
        while self.later and not self.budget.is_empty():
            _, _, place, action = heapq.heappop(self.later)
            self.log(f"clean start, then {len(place.path)} known actions")
            done, crash = try_path(self.phone, place.path)
            if crash:
                self.crash_path = done
                return place, None, crash
            if len(done) < len(place.path):
                continue  # the app behaved differently this time
            screen = self.phone.look()
            if action is None:
                return place, screen, None
            if (place.idea, place.step, screen.id, action) not in self.tried:
                return self._act(place, screen, action)
        return None, None, None

    def _try_variations(self, place: Place) -> tuple[Place | None, Screen | None, Crash | None]:
        """The path is complete but nothing crashed, so look for a detail that the report left out."""
        for path in variations(place.path):
            if self.budget.is_empty():
                break
            self.log(f"  variation with {len(path)} actions")
            done, crash = try_path(self.phone, path)
            if crash and self._is_the_one(crash):
                self.crash_path = done
                return place, None, crash
        self._keep(place, None, 0.5)  # afterwards, look around from the end of the path
        return None, None, None

    def _keep(self, place: Place, action: Action | None, probability: float) -> None:
        if action is not None and not self.go_back:
            return
        heapq.heappush(self.later, (-place.value(probability), next(self.order), place, action))

    def _is_the_one(self, crash: Crash) -> bool:
        for seen, answer in self.judged:
            if same_crash(crash, seen):
                return answer
        answer = self.fits(crash)
        self.judged.append((crash, answer))
        self.log(f"  {'the crash we look for' if answer else 'a different crash'}: {crash.short}")
        return answer
