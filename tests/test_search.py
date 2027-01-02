"""The whole search, on a pretend phone with planted bugs."""

import random

from tests.fake_phone import EMPTY, EXPORT, LICENCES, TURNED, FakePhone, WordChooser
from works_on_my_phone.crash.match import same_crash
from works_on_my_phone.crash.shorten import keep_last_disturbance, shorten
from works_on_my_phone.phone.actions import Action
from works_on_my_phone.phone.adb import PhoneError
from works_on_my_phone.phone.device import NotOnScreen
from works_on_my_phone.search.explorer import Budget, Explorer
from works_on_my_phone.search.idea import Idea
from works_on_my_phone.search.random_taps import tap_randomly
from works_on_my_phone.search.replay import count_repeats, crashes_again
from works_on_my_phone.search.variations import variations


def find(wanted, *ideas, choices=60, **settings):
    phone, chooser = FakePhone(), WordChooser()
    explorer = Explorer(phone, chooser, lambda crash: same_crash(crash, wanted), Budget(choices=choices), **settings)
    found = next(explorer.find("It crashes", [Idea(steps) for steps in ideas]), None)
    return found, phone, chooser


def tap(label):
    return Action("tap", ("button", label, "", 0))


def test_finds_a_crash_when_the_steps_are_clear():
    (path, crash), _, chooser = find(EXPORT, ("Tap Settings", "Tap Export notes"))
    assert path == (tap("Settings"), tap("Export notes"))
    assert crash == EXPORT
    assert chooser.asked == 2


def test_finds_a_crash_that_needs_the_phone_to_be_turned_though_nobody_said_so():
    (path, crash), _, _ = find(TURNED, ("Tap Search", "Tap Find"))
    assert crash == TURNED
    assert Action("turn") in path


def test_finds_a_crash_that_needs_an_empty_text_box_though_nobody_said_so():
    (path, crash), _, _ = find(EMPTY, ("Tap Add note", "Type test in Title", "Tap Save"))
    assert crash == EMPTY
    assert Action("type", ("text box", "Title", "", 0), "") in path


def test_goes_back_when_the_first_step_was_wrong():
    (path, crash), phone, _ = find(EXPORT, ("Tap Help", "Tap Export notes"))  # Export is not in Help
    assert crash == EXPORT
    assert tap("Help") not in path
    assert phone.clean_starts > 2


def test_the_simple_version_never_goes_back():
    found, phone, _ = find(EXPORT, ("Tap Help", "Tap Export notes"), go_back=False, vary=False)
    assert found is None
    assert phone.clean_starts == 2  # one when the phone is made, one at the start


def test_uses_the_second_idea_when_the_first_leads_nowhere():
    (path, crash), _, _ = find(EXPORT, ("Tap Help", "Tap Contact us"), ("Tap Settings", "Tap Export notes"))
    assert crash == EXPORT


def test_a_different_crash_does_not_end_the_search():
    steps = ("Tap Settings", "Tap About", "Tap Licences"), ("Tap Settings", "Tap Export notes")
    (_, crash), _, _ = find(EXPORT, *steps)
    assert crash == EXPORT


def test_stops_when_the_choices_run_out():
    found, _, chooser = find(LICENCES, ("Tap Help",), choices=3)
    assert found is None
    assert chooser.asked <= 3


def test_random_taps_find_an_easy_crash():
    found = tap_randomly(FakePhone(), lambda c: c == EXPORT, Budget(seconds=2), random.Random(1))
    assert found[1] == EXPORT


def test_random_taps_go_on_when_the_phone_freezes_for_a_moment():
    phone = FakePhone()
    look, calls = phone.look, iter(range(1_000_000))

    def look_or_freeze():
        if next(calls) == 2:
            raise PhoneError("frozen")
        return look()

    phone.look = look_or_freeze
    assert tap_randomly(phone, lambda c: c == EXPORT, Budget(seconds=2), random.Random(1))
    assert phone.clean_starts > 2  # one when it was made, one for the search, and one after the freeze


def test_a_second_idea_may_repeat_the_first_steps_of_another_idea():
    wrong = ("Tap Search", "Tap Export notes")  # there is no Export in Search
    right = ("Tap Search", "Turn the phone sideways", "Tap Find")
    (path, _), _, _ = find(TURNED, wrong, right, vary=False)
    assert path == (tap("Search"), Action("turn"), tap("Find"))


def test_the_search_starts_over_when_a_crash_does_not_repeat():
    explorer = Explorer(FakePhone(), WordChooser(), lambda crash: crash == EXPORT, Budget(choices=6))
    paths = [path for path, _ in explorer.find("It crashes", [Idea(("Tap Settings", "Tap Export notes"))])]
    assert paths == [(tap("Settings"), tap("Export notes"))] * 3  # two choices each, and 6 choices in all


def test_shortening_keeps_only_what_the_crash_needs():
    long_path = (tap("Add note"), Action("back"), tap("Search"), Action("back"), tap("Settings"), tap("Dark theme"))
    long_path += (Action("volume up"), tap("Export notes"))
    assert shorten(FakePhone(), long_path, EXPORT) == (tap("Settings"), tap("Export notes"))


def test_shortening_removes_two_steps_that_undo_each_other():
    class PhoneWithMenu(FakePhone):
        menu_is_open = False

        def start_clean(self):
            super().start_clean()
            self.menu_is_open = False

        def do(self, action, screen=None):
            if action.do == "menu":
                self.menu_is_open = not self.menu_is_open
            elif self.menu_is_open:
                raise NotOnScreen("The menu is in front of it")
            else:
                super().do(action, screen)

    menu, turn = Action("menu"), Action("turn")
    path = (tap("Search"), menu, menu, turn, tap("Find"))
    assert shorten(PhoneWithMenu(), path, TURNED) == (tap("Search"), turn, tap("Find"))


def test_shortening_keeps_the_detail_that_matters():
    path = (tap("Add note"), Action("back"), tap("Search"), Action("turn"), Action("turn"), tap("Find"))
    assert shorten(FakePhone(), path, TURNED) == (tap("Search"), Action("turn"), tap("Find"))


def test_only_the_last_disturbance_is_kept():
    turn = Action("turn")
    path = (tap("Search"), turn, turn, tap("Words"), turn, turn, tap("Find"))
    assert keep_last_disturbance(path) == (tap("Search"), tap("Words"), turn, turn, tap("Find"))
    assert keep_last_disturbance((tap("Search"),)) == (tap("Search"),)


def test_a_path_that_crashes_differently_is_not_a_repeat():
    path = (tap("Settings"), tap("Export notes"))
    assert count_repeats(FakePhone(), path, EXPORT) == 3
    assert not crashes_again(FakePhone(), path, TURNED)
    assert not crashes_again(FakePhone(), (tap("Not there"),), EXPORT)


def test_variations_put_the_disturbance_after_every_step():
    path = (tap("Search"), tap("Find"))
    turned = next(variations(path))
    assert [a.do for a in turned] == ["tap", "turn", "turn", "tap", "turn", "turn"]
