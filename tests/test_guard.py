"""The most important rule: never touch a real phone."""

import re
from pathlib import Path

import pytest
from adbutils import AdbError
from PIL import Image

from works_on_my_phone.phone import adb
from works_on_my_phone.phone.adb import Adb, NotAVirtualPhone
from works_on_my_phone.phone.device import Phone

CODE = Path(adb.__file__).parents[1]


@pytest.mark.parametrize("real_phone", ["R58M123ABC", "192.168.1.20:5555", "00123emulator-5554", ""])
def test_real_phones_are_refused_before_any_command_runs(real_phone, monkeypatch):
    monkeypatch.setattr(adb.subprocess, "run", lambda *a, **k: pytest.fail("a command was sent to a real phone"))
    with pytest.raises(NotAVirtualPhone):
        Adb(real_phone)


def test_a_real_phone_with_a_faked_id_is_refused(monkeypatch):
    monkeypatch.setattr(Adb, "shell", lambda self, command: "")
    with pytest.raises(NotAVirtualPhone):
        Adb("emulator-5554")


def test_real_phones_are_left_out_of_the_list(monkeypatch):
    class Done:
        stdout = "List of devices attached\nR58M123ABC\tdevice\nemulator-5554\tdevice\nemulator-5556\toffline\n"

    monkeypatch.setattr(adb.subprocess, "run", lambda *a, **k: Done())
    assert adb.running_phones() == ["emulator-5554"]


def test_nothing_else_in_the_code_calls_adb():
    for file in CODE.rglob("*.py"):
        if file.name != "adb.py":
            assert not re.search(r"""["']adb["']|adb_path\(""", file.read_text("utf-8")), f"{file.name} must use Adb"


def test_apps_that_forbid_photos_give_a_black_photo(tmp_path):
    class NoPhotos:
        def screenshot(self):
            raise AdbError("No display found")

        def window_size(self):
            return 720, 1280

    phone = Phone.__new__(Phone)
    phone.ui = NoPhotos()
    phone.photo(tmp_path / "step-1.jpg")
    with Image.open(tmp_path / "step-1.jpg") as photo:
        assert photo.size == (720, 1280)
