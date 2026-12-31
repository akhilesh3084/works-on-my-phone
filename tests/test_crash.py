"""Reading crashes and comparing them."""

from works_on_my_phone.crash.log import Crash, read_crashes, read_trace
from works_on_my_phone.crash.match import same_crash

TRACE = """java.lang.RuntimeException: Unable to start activity ComponentInfo{com.example.notes/.EditScreen}
	at android.app.ActivityThread.performLaunchActivity(ActivityThread.java:2659)
Caused by: java.lang.NullPointerException: Attempt to invoke virtual method on a null object
	at com.example.notes.EditScreen.open(EditScreen.java:41)
	at com.example.notes.EditScreen.onCreate(EditScreen.java:20)
	... 9 more"""


def phone_log(pid: str, tag: str, text: str) -> str:
    return "\n".join(f"12-31 16:55:04.123  {pid}  {pid} E {tag}: {line}" for line in text.splitlines())


STARTED = "12-31 16:55:01.000  1500  1600 I ActivityManager: Start proc 4279:com.example.notes/u0a64 for activity x\n"
DIED = "\n12-31 16:55:05.000  1500  1600 I ActivityManager: Process com.example.notes (pid 4279) has died\n"


def crash(error: str, *places: str) -> Crash:
    return Crash(error, "", places, "")


def test_the_last_cause_is_the_real_reason():
    found = read_trace(TRACE)
    assert found.error == "java.lang.NullPointerException"
    assert found.app_places == ("com.example.notes.EditScreen.open", "com.example.notes.EditScreen.onCreate")
    assert found.short == "NullPointerException in EditScreen.open"


def test_a_crash_inside_a_bug_report_is_found():
    report = "Hi, it crashes when I save!\n\n```\nE/AndroidRuntime( 88): " + TRACE + "\n```\nPlease fix it."
    assert read_trace(report).error == "java.lang.NullPointerException"


def test_text_without_a_crash_has_none():
    assert read_trace("The app closes at once (every time). Error: it is annoying.") is None


def test_only_the_first_of_two_crashes_is_read():
    second = "java.lang.IllegalStateException: other\n\tat com.example.Other.run(Other.java:1)"
    assert read_trace(TRACE + "\n" + second).error == "java.lang.NullPointerException"


def test_a_screen_called_error_activity_is_not_an_error():
    line = "E/com.example.ErrorActivity: java.lang.NullPointerException: x\n\tat com.example.A.b(A.java:1)"
    assert read_trace(line).error == "java.lang.NullPointerException"


def test_a_normal_crash_is_found_even_while_the_app_is_still_on_the_screen():
    log = STARTED + phone_log(
        "4279", "AndroidRuntime", "FATAL EXCEPTION: main\nProcess: com.example.notes, PID: 4279\n" + TRACE
    )
    assert [c.short for c in read_crashes(log, "com.example.notes")] == ["NullPointerException in EditScreen.open"]


def test_a_crash_that_the_library_acra_caught_is_noticed_at_once():
    log = STARTED + phone_log("4279", "ACRA", "ACRA caught a RuntimeException for com.example.notes\n" + TRACE)
    assert [c.short for c in read_crashes(log, "com.example.notes")] == ["NullPointerException in EditScreen.open"]


def test_an_app_that_catches_its_own_crash_is_noticed_when_it_dies():
    log = STARTED + phone_log("4279", "Notes", "Something went wrong\n" + TRACE)
    assert read_crashes(log, "com.example.notes") == []  # an error alone is not a crash
    assert len(read_crashes(log + DIED, "com.example.notes")) == 1


def test_an_app_that_shows_its_crash_in_a_new_process_is_noticed():
    new = STARTED.replace("4279", "5310")
    page = phone_log("5310", "ErrorPage", TRACE)
    assert len(read_crashes(STARTED + new + page, "com.example.notes")) == 1
    stopped = STARTED.replace("Start proc 4279:", "Killing 4279:")
    assert read_crashes(STARTED + stopped + new + page, "com.example.notes") == []  # we closed it


def test_a_second_process_of_the_same_app_is_not_a_crash():
    second = STARTED.replace("4279:com.example.notes", "5310:com.example.notes:sync")
    assert read_crashes(STARTED + second + phone_log("5310", "Sync", TRACE), "com.example.notes") == []


def test_crashes_of_other_apps_do_not_count():
    log = STARTED.replace("com.example.notes", "com.other.app") + phone_log(
        "4279", "AndroidRuntime", "FATAL EXCEPTION: main\n" + TRACE
    )
    assert read_crashes(log, "com.example.notes") == []


def test_an_app_that_died_without_an_error_did_not_crash():
    assert read_crashes(STARTED + DIED, "com.example.notes") == []


def test_same_crash_needs_the_same_error_and_the_same_place():
    one = crash("java.lang.NullPointerException", "android.view.View.draw", "com.a.Edit.save", "com.a.Edit.click")
    assert same_crash(one, crash("java.lang.NullPointerException", "com.a.Edit.save"))
    assert not same_crash(one, crash("java.lang.IllegalStateException", "com.a.Edit.save"))
    assert not same_crash(one, crash("java.lang.NullPointerException", "com.a.Edit.click"))
    assert same_crash(one, crash("java.lang.NullPointerException", "com.a.Edit.click"), nearest=3)


def test_numbers_that_the_compiler_makes_are_ignored():
    one = crash("java.lang.IllegalArgumentException", "com.a.Search.lambda$show$1")
    assert same_crash(one, crash("java.lang.IllegalArgumentException", "com.a.Search.lambda$show$4"))
    assert not same_crash(one, crash("java.lang.IllegalArgumentException", "com.a.Search.lambda$hide$1"))


def test_a_crash_survives_saving():
    found = read_trace(TRACE)
    assert Crash.from_json(found.to_json()) == found
