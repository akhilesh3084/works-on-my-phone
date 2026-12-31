"""The answer: saved, written as a comment, and safe to post."""

from works_on_my_phone.crash.log import Crash
from works_on_my_phone.phone.actions import Action
from works_on_my_phone.report.reply import write_reply
from works_on_my_phone.report.result import Result
from works_on_my_phone.report.words import plain_steps

CRASH = Crash(
    "java.lang.NullPointerException", "x", ("com.example.Notes.save",), "java.lang.NullPointerException\n  at x"
)
PATH = (Action("tap", ("button", "Search", "", 0)), Action("turn"), Action("turn"))


def test_a_result_survives_saving(tmp_path):
    result = Result("com.example", PATH, CRASH, 3, tried=["Tap"])
    assert Result.load(result.save(tmp_path)) == result


def test_one_lucky_crash_is_not_an_answer():
    assert not Result("com.example", PATH, CRASH, repeats=1).found
    assert Result("com.example", PATH, CRASH, repeats=2).found


def test_steps_say_which_way_the_phone_turns():
    assert plain_steps(PATH) == [
        "Install the app fresh and open it",
        'Tap "Search"',
        "Turn the phone sideways",
        "Turn the phone back upright",
    ]


def test_the_reply_lists_the_steps_and_how_often_it_crashed():
    reply = write_reply(Result("com.example", PATH, CRASH, 3))
    assert '2. Tap "Search"' in reply
    assert "3 of 3 tries" in reply


def test_text_from_strangers_cannot_do_anything_in_the_reply():
    evil = '@everyone <img src="https://evil.example/x.png"> [click](https://evil.example)'
    path = (Action("tap", ("button", evil, "", 0)),)
    crash = Crash("java.lang.Error", "", ("a.B.c",), "java.lang.Error: ```\n@everyone")
    for reply in (
        write_reply(Result("com.example", path, crash, 3)),
        write_reply(Result("com.example", question=evil)),
    ):
        outside_code = reply.replace("```\njava.lang.Error: '''\n@everyone\n```", "")
        assert "@everyone" not in outside_code
        assert "<img" not in outside_code.replace("\\<img", "")
        assert "https://evil.example" not in outside_code


def test_a_missing_answer_asks_the_reporter():
    reply = write_reply(Result("com.example", question="Which folder did you open?", needs="login"))
    assert "could not" in reply
    assert "an account" in reply
    assert "Which folder did you open?" in reply
