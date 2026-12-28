#!/usr/bin/env python3
"""Build the MiatOff AA-touch stick (touch in Android Auto via oem-aa-mod).

Usage:
    python build_stick.py E:\\            write the payload to the root of a FAT32 stick
    python build_stick.py --check E:\\    verify an existing stick
    python build_stick.py --print-launcher
    python build_stick.py --custom-pages FILE E:\\   also put the designer pages of FILE (a selection exported
                                                from the builder's Meters Designer tab) in the Meters payload;
                                                use the same flag with --check
    python build_stick.py --sensor-color COLOR E:\\  car outline colour for parking sensors (white, red, blue,
                                                grey, silver, black, yellow, orange, green); use with --check too
    python build_stick.py --status-date FORMAT E:\\  the date under the status-bar clock, in the Meters payload
                                                (off, dm, wdm, md, wmd); use with --check too

The kit itself (what goes on the stick and how each file is checked) is defined
in tools/kits.py.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import kits  # noqa: E402
from kits import (CUSTOM_PAGES_LIMIT, INSTALL_STICK as STICK, car_profile_js, custom_pages_from_setups, custom_pages_js,  # noqa: E402,F401
                  pinned)  # (re-exported for tests)
import stickkit  # noqa: E402,F401
from stickkit import StickError, long_path, posix_cksum, sha256  # noqa: E402,F401  (re-exported for tests)


def __getattr__(name):
    if name == "KIT":  # on demand: a problem with a payload must not stop the import
        return kits.install_kit()
    raise AttributeError(name)


def launcher_name() -> str:
    return kits.install_kit().launcher_name()


def kit_for(custom=None, home=None, car=None, sensor_color=None, date=None) -> stickkit.Kit:
    return kits.install_kit(custom, home, car, sensor_color, date)


def payload(custom=None, home=None, car=None, sensor_color=None, date=None) -> dict:
    return kit_for(custom, home, car, sensor_color, date).payload()


def check(target: Path, custom=None, home=None, car=None, sensor_color=None, date=None) -> bool:
    return kit_for(custom, home, car, sensor_color, date).check(Path(target))


def build(target: Path, custom=None, home=None, car=None, sensor_color=None, date=None) -> None:
    kit_for(custom, home, car, sensor_color, date).build(Path(target))


def load_selection(path: str) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit(f"ERROR: cannot read the custom pages file {path}: {error}")


def main(argv: list) -> None:
    custom = None
    sensor_color = None
    date = None
    while True:
        if "--custom-pages" in argv:
            at = argv.index("--custom-pages")
            if at + 1 >= len(argv):
                raise SystemExit(__doc__)
            custom = load_selection(argv[at + 1])
            argv = argv[:at] + argv[at + 2:]
        elif "--sensor-color" in argv:
            at = argv.index("--sensor-color")
            if at + 1 >= len(argv):
                raise SystemExit(__doc__)
            sensor_color = argv[at + 1]
            argv = argv[:at] + argv[at + 2:]
        elif "--status-date" in argv:
            at = argv.index("--status-date")
            if at + 1 >= len(argv):
                raise SystemExit(__doc__)
            date = argv[at + 1]
            argv = argv[:at] + argv[at + 2:]
        else:
            break
    kits.run_builder(lambda: kits.install_kit(custom, sensor_color=sensor_color, date=date), __doc__, argv)


if __name__ == "__main__":
    main(sys.argv[1:])
