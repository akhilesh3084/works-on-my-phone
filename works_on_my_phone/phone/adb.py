"""Runs adb, Android's command-line tool. Every phone command in this project goes through here.

This project wipes the phone before each try, so it must never touch a real phone.
Adb refuses to start unless the phone is virtual, and nothing else in the code calls adb.
"""

import os
import shutil
import subprocess
from pathlib import Path


class PhoneError(Exception):
    """The phone did not do what we asked."""


class NotAVirtualPhone(PhoneError):
    """Someone pointed this tool at a real phone."""


def sdk_folder() -> Path:
    """Find the Android SDK, the folder that holds adb and the virtual phones."""
    guesses = [
        os.environ.get("ANDROID_HOME"),
        os.environ.get("ANDROID_SDK_ROOT"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk",
        Path.home() / "Library" / "Android" / "sdk",
        Path.home() / "Android" / "Sdk",
    ]
    for guess in guesses:
        if guess and Path(guess, "platform-tools").is_dir():
            return Path(guess)
    raise PhoneError("Android SDK not found. Install Android Studio, or set ANDROID_HOME.")


def adb_path() -> str:
    return shutil.which("adb") or str(sdk_folder() / "platform-tools" / "adb")


def running_phones() -> list[str]:
    """IDs of the virtual phones that are switched on. Real phones are left out."""
    done = subprocess.run([adb_path(), "devices"], capture_output=True, text=True, timeout=30)
    rows = [line.split() for line in done.stdout.splitlines()[1:]]
    return [row[0] for row in rows if len(row) == 2 and row[1] == "device" and is_virtual_id(row[0])]


def is_virtual_id(phone_id: str) -> bool:
    return phone_id.startswith("emulator-")


class Adb:
    """adb, tied to one virtual phone."""

    def __init__(self, phone_id: str):
        if not is_virtual_id(phone_id):
            raise NotAVirtualPhone(f"{phone_id} looks like a real phone. This tool wipes phones, so it stops here.")
        self.phone_id = phone_id
        # The ID alone could be faked, so also ask the phone itself.
        if "1" not in (self.shell("getprop ro.kernel.qemu"), self.shell("getprop ro.boot.qemu")):
            raise NotAVirtualPhone(f"{phone_id} does not say it is virtual, so it stops here.")

    def run(self, *args: str, timeout: float = 30) -> str:
        """Run one adb command and return what it printed."""
        command = [adb_path(), "-s", self.phone_id, *args]
        try:
            done = subprocess.run(command, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired as error:
            raise PhoneError(f"No answer after {timeout:.0f} seconds: adb {' '.join(args)}") from error
        output = done.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
        if done.returncode != 0:
            problem = done.stderr.decode("utf-8", errors="replace").strip() or output.strip()
            raise PhoneError(f"adb {' '.join(args)} failed: {problem}")
        return output

    def shell(self, command: str, timeout: float = 30) -> str:
        """Run a command inside the phone."""
        return self.run("shell", command, timeout=timeout).strip()
