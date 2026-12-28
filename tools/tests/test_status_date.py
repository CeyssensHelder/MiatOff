#!/usr/bin/env python3
"""Tests for the status bar date (tools/status_date.py) and how it travels in the Meters payload.

    python tools/tests/test_status_date.py

The car side (meters/js/miatoff-statusbar-date.js) is tested in Chromium by meters/tests/v3/statusdate-car.spec.mjs
and in Node by meters/tests/v3/statusdate.test.mjs.

SPDX-License-Identifier: GPL-3.0-or-later
"""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import kits  # noqa: E402
import status_date as sd  # noqa: E402
from stickkit import StickError, sha256  # noqa: E402

PREFIX = "miatoff-app/"


class StatusDateTests(unittest.TestCase):
    def test_formats_are_in_step_with_the_runtime(self):
        source = sd.RUNTIME_SRC.read_text(encoding="utf-8")
        runtime = re.search(r"var FORMATS = \{([^}]*)\}", source).group(1)
        self.assertEqual(sorted(re.findall(r"(\w+):", runtime)), sorted(k for k in sd.KEYS if k != sd.OFF))
        self.assertEqual(sd.KEYS[0], sd.OFF)

    def test_require(self):
        self.assertEqual(sd.require(None), sd.OFF)
        self.assertEqual(sd.require(""), sd.OFF)
        self.assertEqual(sd.require("wmd"), "wmd")
        for bad in ("yyyy", "DM", 3, [], "dm "):
            with self.assertRaises(ValueError):
                sd.require(bad)

    def test_off_puts_nothing_on_the_car(self):
        self.assertEqual(sd.car_files(None), {})
        self.assertEqual(sd.car_files(sd.OFF), {})

    def test_car_file_is_the_format_then_the_runtime(self):
        files = sd.car_files("wdm")
        self.assertEqual(list(files), [sd.RUNTIME_REL])
        data = files[sd.RUNTIME_REL]
        self.assertEqual(data, sd.car_files("wdm")[sd.RUNTIME_REL])
        self.assertTrue(data.isascii() and b"\r" not in data)
        head, rest = data.split(b"\n", 2)[1], data.split(b"\n", 2)[2]
        self.assertEqual(head, b'window.MiatOffStatusDate = {"format":"wdm"};')
        self.assertEqual(rest, sd.RUNTIME_SRC.read_bytes().replace(b"\r\n", b"\n"))
        self.assertNotEqual(data, sd.car_files("dm")[sd.RUNTIME_REL])
        # The installer takes only userjs/miatoff-?*.js from the payload (aa-touch.sh, manifest_ok).
        self.assertRegex(sd.RUNTIME_REL, r"^userjs/miatoff-[^/]+\.js$")

    def test_meters_payload_carries_it_in_the_manifest(self):
        plain = kits.install_kit().payload()
        dated = kits.install_kit(date="md").payload()
        rel = sd.RUNTIME_REL
        self.assertNotIn(PREFIX + rel, plain)
        self.assertIs(kits.install_kit(date=sd.OFF), kits.install_kit())  # off is the default stick
        self.assertEqual(dated[PREFIX + rel], sd.car_files("md")[rel])
        manifest = dated[PREFIX + "MANIFEST"].decode("ascii").splitlines()
        self.assertIn(f"{sha256(dated[PREFIX + rel])}  {rel}", manifest)
        self.assertEqual(set(dated) - set(plain), {PREFIX + rel})
        listings = (PREFIX + "MANIFEST", "PAYLOAD.SHA256", PREFIX + rel)   # the only files that change
        self.assertEqual({k: v for k, v in dated.items() if k not in listings},
                         {k: v for k, v in plain.items() if k not in listings})
        with self.assertRaises(StickError):
            kits.install_kit(date="yyyy")

    def test_the_packaged_app_has_the_runtime(self):
        self.assertIn("meters/js/miatoff-statusbar-date.js", kits.bundle_sources())


if __name__ == "__main__":
    unittest.main()
