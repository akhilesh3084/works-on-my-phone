"""The whole job: a complaint goes in, the steps that cause the crash come out."""

import time
from collections.abc import Callable

from works_on_my_phone.brain.choosers import AIChooser
from works_on_my_phone.brain.gemini import Gemini
from works_on_my_phone.brain.judge import Judge
from works_on_my_phone.brain.planner import make_plan
from works_on_my_phone.crash.shorten import shorten
from works_on_my_phone.phone.device import Phone
from works_on_my_phone.report.result import Result
from works_on_my_phone.search.explorer import Budget, Explorer
from works_on_my_phone.search.replay import count_repeats


def solve(
    phone: Phone, gemini: Gemini, title: str, report: str, full: bool = True, log: Callable[[str], None] = print
) -> Result:
    """Find the steps. 'full' is off only for the simple AI in our comparison."""
    began, complaint = time.monotonic(), f"{title}\n\n{report}"
    result = Result(phone.package)

    def note(line: str) -> None:
        log(line)
        result.tried.append(line.strip())

    plan = make_plan(gemini, title, report)
    result.question, result.needs = plan.question, plan.needs
    for number, idea in enumerate(plan.ideas, 1):
        log(f"idea {number}: " + " > ".join(idea.steps))

    before = gemini.waited
    budget = Budget(waited=lambda: gemini.waited - before)
    explorer = Explorer(phone, AIChooser(gemini), Judge(gemini, complaint).fits, budget, full, full, note)
    for path, crash in explorer.find(complaint, list(plan.ideas if full else plan.ideas[:1])):
        result.path, result.crash = path, crash
        result.repeats = count_repeats(phone, path, crash, result.tries)
        if result.found:
            result.path = shorten(phone, path, crash)
            break
        note(f"  it came back in only {result.repeats} of {result.tries} clean tries")
    result.choices = explorer.asked
    result.other_crashes = [crash.short for crash, is_it in explorer.judged if not is_it]
    result.seconds = round(time.monotonic() - began - gemini.waited)
    return result
