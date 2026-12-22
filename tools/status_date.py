"""Status bar date (issue #57): the day and month under Mazda's status-bar clock.

On the car it is drawn by meters/js/miatoff-statusbar-date.js, a userscript that wraps Mazda's StatusBarCtrl at
runtime; no Mazda file is changed. It travels in the MiatOff app payload (miatoff-app/ on the stick, checked by
its MANIFEST), so the Meters install action installs, updates and removes it, like the Home menu.

Car file, below miatoff-app/ (none when the date is off):
    userjs/miatoff-statusbar-date.js   window.MiatOffStatusDate = {"format": ...}; then the runtime

SPDX-License-Identifier: GPL-3.0-or-later
"""
from pathlib import Path
import sys

# In the packaged app PyInstaller unpacks the files below sys._MEIPASS, in the same folders as in the repository.
ROOT = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
RUNTIME_REL = "userjs/miatoff-statusbar-date.js"
RUNTIME_SRC = ROOT / "meters" / "js" / "miatoff-statusbar-date.js"

OFF = "off"
# (key, label as the builder shows it). Keep the keys in step with FORMATS in the runtime.
FORMATS = (
    (OFF, "Off (time only)"),
    ("dm", "30/11 (day/month)"),
    ("wdm", "Mo 30/11 (weekday, day/month)"),
    ("md", "11/30 (month/day)"),
    ("wmd", "Mo 11/30 (weekday, month/day)"),
)
KEYS = tuple(key for key, _ in FORMATS)
LABELS = dict(FORMATS)


def valid(key) -> bool:
    return isinstance(key, str) and key in LABELS


def require(key) -> str:
    """A format key; None or "" is off."""
    if key is None or key == "":
        return OFF
    if not valid(key):
        raise ValueError(f"Unknown status bar date format: {key!r}")
    return key


def car_files(key) -> dict:
    """{payload path: bytes}: the userscript with the format in front of it, or nothing when the date is off."""
    key = require(key)
    if key == OFF:
        return {}
    head = ('/* MiatOff status bar date: the format chosen in the stick builder. */\n'
            f'window.MiatOffStatusDate = {{"format":"{key}"}};\n').encode("ascii")
    return {RUNTIME_REL: head + RUNTIME_SRC.read_bytes().replace(b"\r\n", b"\n")}


def line(key) -> str:
    """The summary line on Review and in the build prompt."""
    key = require(key)
    return "Status bar date: off" if key == OFF else f"Status bar date: {LABELS[key].split(' (')[0]}"
