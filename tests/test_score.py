"""Adding up the final test."""

from pathlib import Path

from bugs.fetch import all_bugs
from evaluate.score import add_up, chance_of_luck, readme_table


def tries(bug: str, way: str, *right: bool) -> list[dict]:
    return [{"bug": bug, "way": way, "try": n, "right": r, "answered": r} for n, r in enumerate(right, 1)]


def test_a_bug_counts_only_when_two_of_three_tries_find_it():
    result = add_up(tries("a", "full", True, True, False) + tries("b", "full", True, False, False))
    assert result["found"]["full"] == 1
    assert result["found_at_least_once"]["full"] == 2


def test_an_answer_with_another_crash_is_a_wrong_answer():
    one = {"bug": "a", "way": "full", "try": 1, "right": False, "answered": True}
    assert add_up([one])["wrong_answers"]["full"] == 1


def test_the_readme_shows_the_numbers_of_the_results_file():
    table = readme_table({"final": add_up(tries("a", "full", True, True, True) + tries("b", "full", False, False))})
    assert "| 2 | **1** | 0 | 0 |" in table


def test_chance_of_luck():
    assert chance_of_luck(0, 0) == 1
    assert round(chance_of_luck(6, 0), 3) == 0.031  # six more and none lost: hard to explain with luck
    assert chance_of_luck(5, 0) > 0.05
    assert chance_of_luck(3, 3) == 1


def test_the_tool_does_not_know_the_apps_it_is_tested_with():
    """A tool that knows its exam questions proves nothing, so no app name may appear in its code."""
    names = {bug["app"].lower() for bug in all_bugs()} | {"amaze", "ankidroid", "anki", "openlauncher"}
    code = "\n".join(f.read_text("utf-8").lower() for f in Path("works_on_my_phone").rglob("*.py"))
    assert [name for name in names if name in code] == []
