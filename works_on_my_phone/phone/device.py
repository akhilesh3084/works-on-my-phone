"""One virtual phone with one app on it: start clean, look, act, and check for a crash."""

import re
import time
from pathlib import Path

import uiautomator2
from adbutils import AdbError
from PIL import Image

from works_on_my_phone.crash.log import Crash, read_crashes
from works_on_my_phone.phone.actions import Action, find
from works_on_my_phone.phone.adb import Adb, PhoneError
from works_on_my_phone.phone.screen import HOME, Screen, read_screen

# What the storage of a used phone looks like: the normal folders, and folders that other apps left behind.
FOLDERS = "Alarms DCIM Download Movies Music Notifications Pictures Podcasts Ringtones"
FOLDERS += " Android Android/data Android/data/com.android.browser Android/data/com.android.music"
# Newer phones do not allow deleting the folder Android itself, so only what the apps put inside it goes.
WIPE = "cd /sdcard || exit 1; rm -rf Android/*/*; "
WIPE += 'for f in * .[!.]*; do [ "$f" = Android ] || rm -rf "$f" || exit 1; done'
BUTTONS = {"back": "back", "enter": "enter", "menu": "menu", "volume up": "volume_up", "volume down": "volume_down"}
WAIT = "aerr_wait"  # Android's "the app isn't responding: close it or wait". Slow phones show it, it is not the app


class NotOnScreen(PhoneError):
    """The element we wanted to use is not there."""


class Phone:
    def __init__(self, phone_id: str, files: dict[str, Path] | None = None):
        self.adb = Adb(phone_id)  # refuses real phones
        self.ui = uiautomator2.connect(phone_id)
        self.files = files or {}  # files the app needs before it opens: place on the phone -> file
        self.package = ""
        self._permissions: list[str] = []
        self._all_files = False  # does the app ask for the special permission that file managers need?
        self._first_screen: str | None = None
        self._sideways = False
        home = self.adb.shell("cmd package resolve-activity --brief -c android.intent.category.HOME")
        self._home = home.splitlines()[-1].split("/")[0]
        for scale in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
            self.adb.shell(f"settings put global {scale} 0")
        self.adb.shell("svc power stayon true")
        self._go_offline()
        self.ui.screen_on()

    def _go_offline(self) -> None:
        """Every try must run under the same conditions, so no internet. Older phones only allow this as root (su)."""
        self.adb.shell("svc data disable; svc wifi disable || su 0 svc wifi disable")
        for _ in range(20):
            if "Active default network: none" in self.adb.shell("dumpsys connectivity"):
                return
            time.sleep(0.5)
        raise PhoneError("Could not switch off the internet of the phone.")

    def install(self, app_file: Path) -> str:
        """Install the app and return its package name, the app's unique ID on the phone."""
        # Every install gets a new folder, so the changed line is our app, even if an older copy was there.
        before = set(self.adb.shell("pm list packages -3 -f").splitlines())
        # -g gives all permissions, -t allows test builds, and old phones often hang without --no-streaming.
        self.adb.run("install", "-r", "-g", "-t", "--no-streaming", str(app_file), timeout=180)
        new = set(self.adb.shell("pm list packages -3 -f").splitlines()) - before
        if len(new) != 1:
            raise PhoneError("Could not tell which app was installed.")
        self.use(new.pop().rpartition("=")[2])
        return self.package

    def use(self, package: str) -> None:
        """Work with an app that is already installed."""
        self.package = package
        # Wiping an app also takes its permissions away, so remember which ones to give back.
        about = self.adb.shell(f"dumpsys package {package}")
        self._permissions = sorted(set(re.findall(r"([\w.]+): granted=", about.partition("runtime permissions:")[2])))
        self._all_files = "android.permission.MANAGE_EXTERNAL_STORAGE" in about
        self._first_screen = self._find_first_screen()

    def _find_first_screen(self) -> str | None:
        """What the app's icon opens. Test versions of apps can have a second icon, for a tool called LeakCanary."""
        found = self.adb.shell(
            f"cmd package query-activities --brief -a android.intent.action.MAIN"
            f" -c android.intent.category.LAUNCHER {self.package}"
        )
        icons = re.findall(rf"{re.escape(self.package)}/([\w.$]+)", found)
        return next((icon for icon in icons if "leakcanary" not in icon), None)

    def remove(self) -> None:
        if self.package:
            self.adb.run("uninstall", self.package, timeout=60)
            self.package = ""

    def start_clean(self) -> None:
        """Put the phone back to how it was before the first try, then open the app."""
        grants = "; ".join(f"pm grant {self.package} {name}" for name in self._permissions)
        self.adb.shell(f"am force-stop {self.package}; pm clear {self.package}; {grants}", timeout=60)
        if self._all_files:
            self.adb.shell(f"appops set {self.package} MANAGE_EXTERNAL_STORAGE allow")
        self.adb.shell(f"{WIPE}; mkdir -p {FOLDERS}")
        for place, file in self.files.items():
            self.adb.run("push", str(file), place, timeout=120)
            self.adb.shell(f"am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file://{place}")
        self._set_sideways(False)
        self.adb.shell("logcat -b main -b system -b crash -c")
        self.open_app()

    def open_app(self) -> None:
        self.ui.app_start(self.package, self._first_screen)
        for _ in range(20):
            if self.crash():
                return
            if self.ui.app_current()["package"] == self.package:
                self.look(patience=10)  # the first page can take a while to appear
                return
            time.sleep(0.25)

    def look(self, patience: float = 3) -> Screen:
        """Read the screen once it has stopped changing and there is something to use on it."""
        last, deadline = None, time.monotonic() + patience
        while True:
            now = self.ui.app_current()
            if now["package"] == self._home:
                return Screen(HOME, "", (), (), (0, 0))
            screen = read_screen(self._describe(), now["activity"])
            if time.monotonic() > deadline:
                return screen
            if wait := next((element for element in screen.elements if element.name == WAIT), None):
                self.ui.click(*wait.middle)
            elif last and last.id == screen.id and screen.elements:
                return screen
            last = screen
            time.sleep(0.2)

    def _describe(self) -> str:
        """Android's description of the screen. It can fail while the screen is changing, so try three times."""
        for wait in (0.5, 2, None):
            try:
                return self.ui.dump_hierarchy()
            except uiautomator2.exceptions.BaseException as error:
                if wait is None:
                    raise PhoneError(f"Cannot read the screen: {error}") from error
                time.sleep(wait)
        raise AssertionError("not reachable")

    def do(self, action: Action, screen: Screen | None = None) -> None:
        """Perform one action. Raises NotOnScreen if its element is missing."""
        try:
            self._do(action, screen)
        except uiautomator2.exceptions.UiObjectNotFoundError as error:
            raise NotOnScreen(f"It disappeared: {action.words()}") from error
        except uiautomator2.exceptions.BaseException as error:
            raise PhoneError(f"The phone did not react: {action.words()}: {error}") from error
        time.sleep(0.3)

    def _do(self, action: Action, screen: Screen | None) -> None:
        if action.do == "enter" and self.ui(focused=True, className="android.widget.EditText").exists:
            self.ui.send_action()  # what the big key does depends on the text box: search, next, or a new line
            self.ui.set_input_ime(False)
        elif action.do in BUTTONS:
            self.ui.press(BUTTONS[action.do])
        elif action.do == "turn":
            self._set_sideways(not self._sideways)
        elif action.do == "open":
            self.open_app()
        elif action.do == "restart":
            self.adb.shell(f"am force-stop {self.package}")
            self.open_app()
        elif action.do == "leave and return":
            self.ui.press("home")
            time.sleep(0.8)
            self.open_app()
        else:
            self._use_element(action, screen or self.look())

    def _use_element(self, action: Action, screen: Screen) -> None:
        element, deadline = find(screen, action), time.monotonic() + 2
        while element is None:  # some lists need a moment to load
            if time.monotonic() > deadline:
                raise NotOnScreen(f"Not on the screen: {action.words()}")
            element = find(self.look(), action)
        x, y = element.middle
        if action.do == "tap":
            self.ui.click(x, y)
        elif action.do == "tap twice":
            self.adb.shell(f"input tap {x} {y} & input tap {x} {y}")
        elif action.do == "hold":
            self.ui.long_click(x, y, 1.0)
        elif action.do == "type":
            self._type(x, y, action.text)
        else:
            self._drag(action.do, element.box)

    def _drag(self, how: str, box: tuple[int, int, int, int]) -> None:
        """Scrolling down means the finger moves up, and the same idea holds for pages side by side."""
        left, top, right, bottom = box
        x, y = (left + right) // 2, (top + bottom) // 2
        a_bit_x, a_bit_y = (right - left) // 3, (bottom - top) // 3
        ends = {
            "scroll down": (x, y + a_bit_y, x, y - a_bit_y),
            "scroll up": (x, y - a_bit_y, x, y + a_bit_y),
            "next page": (x + a_bit_x, y, x - a_bit_x, y),
            "previous page": (x - a_bit_x, y, x + a_bit_x, y),
        }
        self.ui.swipe(*ends[how], 0.2)

    def _type(self, x: int, y: int, text: str) -> None:
        """Put the text straight into the box. Going through the on-screen keyboard would be slow and shaky."""
        self.ui.click(x, y)
        time.sleep(0.3)
        box = self.ui(focused=True)
        if not box.exists:
            raise NotOnScreen("The text box did not open for typing")
        box.set_text(text)

    def _set_sideways(self, sideways: bool) -> None:
        self.ui.set_orientation("left" if sideways else "natural")
        self._sideways = sideways

    def crash(self) -> Crash | None:
        """The first crash of our app since the last clean start, if there is one."""
        if not read_crashes(self.log(), self.package):
            return None
        time.sleep(0.5)  # the phone may still be writing it down
        return read_crashes(self.log(), self.package)[0]

    def log(self) -> str:
        """What Android and the apps wrote down since the last clean start: all errors, and which apps started."""
        return self.adb.shell("logcat -b main -b system -b crash -d -v threadtime ActivityManager:I '*:E'")

    def photo(self, file: Path) -> None:
        """Save a photo of the screen. Some apps forbid it, as banks do, and then the photo is black."""
        try:
            photo = self.ui.screenshot().convert("RGB")
        except (AdbError, uiautomator2.exceptions.BaseException):
            photo = Image.new("RGB", self.ui.window_size())
        photo.save(file, quality=70)
