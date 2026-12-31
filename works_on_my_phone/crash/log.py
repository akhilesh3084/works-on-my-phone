"""Reads crashes out of text: the phone's log, or a bug report that somebody wrote.

A crash is printed as an error, followed by the places in the code that led to it, nearest first:

    java.lang.RuntimeException: Unable to start screen
        at android.app.ActivityThread.performLaunchActivity(ActivityThread.java:2659)
    Caused by: java.lang.NullPointerException: name is null
        at com.example.notes.EditScreen.onCreate(EditScreen.java:41)

The last "Caused by" is the real reason, so that is the part we keep and compare.
"""

import re
from dataclasses import asdict, dataclass

_ERROR = re.compile(r"(Caused by: )?\b((?:[A-Za-z_][\w$]*\.)+[\w$]*(?:Exception|Error|Throwable))(?::\s*(.*))?$")
_PLACE = re.compile(r"\bat ((?:[\w$\-]+\.)+[\w$<>\-]+)\([^()]*\)")

# Code that belongs to Android, Java or Kotlin, not to the app.
_NOT_APP_CODE = re.compile(
    r"(android|androidx|java|javax|kotlin|kotlinx|dalvik|libcore|sun|com\.android|com\.google\.android)\."
)

# One line of the phone's log: date, time, process number, thread number, level, tag, message.
_LOG_LINE = re.compile(r"[\d-]+ [\d:.]+ +(\d+) +\d+ ([VDIWEF]) (.*?) *: (.*)")
_STARTED = re.compile(r"Start proc (\d+):(([\w.]+)[^/\s]*)")  # an app can have more processes: com.example.notes:sync
_STOPPED = re.compile(r"Killing (\d+):")
_CRASHED = re.compile(r"FATAL EXCEPTION|ACRA caught a ")  # written by Android, or by ACRA, a crash library in many apps
_DIED = re.compile(r"Process ([\w.]+)\S* \(pid (\d+)\) has died")


@dataclass(frozen=True)
class Crash:
    error: str  # the real reason, such as java.lang.NullPointerException
    message: str
    places: tuple[str, ...]  # where in the code, nearest first, such as com.example.notes.EditScreen.onCreate
    text: str  # the whole crash record, for people

    @property
    def app_places(self) -> tuple[str, ...]:
        """Only the places in the app's own code and the libraries it brought along."""
        return tuple(place for place in self.places if not _NOT_APP_CODE.match(place))

    @property
    def short(self) -> str:
        """One line for people: 'NullPointerException in EditScreen.onCreate'."""
        where = (self.app_places or self.places or ("an unknown place",))[0]
        return f"{self.error.split('.')[-1]} in {'.'.join(where.split('.')[-2:])}"

    def to_json(self) -> dict:
        return asdict(self) | {"places": list(self.places)}

    @staticmethod
    def from_json(data: dict) -> "Crash":
        return Crash(data["error"], data["message"], tuple(data["places"]), data["text"])


def read_trace(text: str) -> Crash | None:
    """The first crash printed in a piece of text."""
    return next(iter(read_traces(text)), None)


def read_traces(text: str) -> list[Crash]:
    """Every crash printed in a piece of text, whatever a log tool put in front of each line."""
    found: list[Crash] = []
    causes: list[tuple[str, str, list[str]]] = []  # each error with its message and places
    kept: list[str] = []
    for line in text.splitlines():
        if place := _PLACE.search(line):
            if causes:
                causes[-1][2].append(place[1])
                kept.append(f"    {place[0]}")
        elif error := _ERROR.search(line):
            if causes and causes[-1][2] and not error[1]:  # the next crash starts here
                found.append(_put_together(causes, kept))
                causes, kept = [], []
            if not causes or error[1]:
                causes.append((error[2], error[3] or "", []))
                kept.append(error[0])
    return [*found, _put_together(causes, kept)] if causes else found


def _put_together(causes: list[tuple[str, str, list[str]]], kept: list[str]) -> Crash:
    error_name, message, places = causes[-1]
    # Some reasons hold only Android's own code, so add the places of the outer errors after them.
    places += [place for _, _, outer in reversed(causes[:-1]) for place in outer]
    return Crash(error_name, message, tuple(places), "\n".join(kept))


def read_crashes(log: str, package: str) -> list[Crash]:
    """Every crash of this app in the phone's log.

    Normally Android writes FATAL EXCEPTION, or the crash library ACRA writes that it caught one. Other apps catch
    their own crashes to show a nicer page, and then nothing says so. For those we look for a process that printed
    an error and then died, or that was replaced by a new one although nobody stopped it.
    """
    crashes: list[Crash] = []
    ours: set[str] = set()  # process numbers that belong to the app
    running: dict[str, str] = {}  # process name -> its number
    replaced: set[str] = set()  # new processes that took the place of one that died silently
    errors: dict[str, list[tuple[str, str]]] = {}  # process number -> error lines as (tag, message)
    for line in log.splitlines():
        match = _LOG_LINE.match(line)
        if not match:
            continue
        pid, level, tag, message = match.groups()
        if tag == "ActivityManager" and (started := _STARTED.match(message)) and started[3] == package:
            pid, name = started[1], started[2]
            if name in running:
                crashes += (known := _reason(errors.pop(running[name], [])))
                replaced |= set() if known else {pid}
            ours.add(pid)
            running[name] = pid
        elif tag == "ActivityManager" and (stopped := _STOPPED.match(message)):
            running = {name: number for name, number in running.items() if number != stopped[1]}
        elif tag == "ActivityManager" and (died := _DIED.match(message)) and died[1] == package:
            crashes += _reason(errors.pop(died[2], []))
            running = {name: number for name, number in running.items() if number != died[2]}
        elif level in "EF" and pid in ours:
            errors.setdefault(pid, []).append((tag, message))
    for pid, lines in errors.items():
        if pid in replaced:
            crashes += _reason(lines, first=True)
        # A process can still be alive after a crash, because the phone is showing "the app has stopped".
        elif any(_CRASHED.match(message) for _, message in lines):
            crashes += _reason(lines)
    return crashes


def _reason(lines: list[tuple[str, str]], first: bool = False) -> list[Crash]:
    """The last error a process printed before it died, or the first one it printed."""
    fatal = [i for i, (_, message) in enumerate(lines) if _CRASHED.match(message)]
    if fatal:
        lines = [line for line in lines[fatal[0] :] if line[0] == lines[fatal[0]][0]]
        return [crash] if (crash := read_trace("\n".join(message for _, message in lines))) else []
    starts = [
        i
        for i, (tag, message) in enumerate(lines)
        if _ERROR.search(message) and not message.startswith("Caused by") and (i == 0 or not _PLACE.search(message))
    ]
    for start in starts if first else reversed(starts):
        tag = lines[start][0]
        crash = read_trace("\n".join(message for other, message in lines[start:] if other == tag))
        if crash and crash.places:
            return [crash]
    return []
