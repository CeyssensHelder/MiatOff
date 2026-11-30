#!/usr/bin/env python3
"""Tests for tools/sensor_car.py, SENSOR_CAR_TABLE in aa-touch.sh, and colored sensor stick builds.

    python tools/tests/test_sensor_car.py

SPDX-License-Identifier: GPL-3.0-or-later
"""
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "aa-touch-stick"))
import build_stick as bs  # noqa: E402
import kits  # noqa: E402
import sensor_car  # noqa: E402
from stickkit import StickError  # noqa: E402

FAILURES = []


def check(ok: bool, name: str):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        FAILURES.append(name)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main():
    aio_dir = ROOT / "vendor" / "mzd-aio"
    base_path = aio_dir / "transparent-parking-sensor" / sensor_car.SENSOR_CAR_REL
    base_bytes = base_path.read_bytes()

    # vendor/mzd-aio stays completely unmodified.
    sums = dict(reversed(line.split()) for line in (aio_dir / "SHA256SUMS").read_text().splitlines() if line.strip())
    check(all(sha((aio_dir / rel).read_bytes()) == digest for rel, digest in sums.items()),
          "vendor/mzd-aio files match vendor/mzd-aio/SHA256SUMS")

    pinned = kits.sensor_car_table()
    generated = sensor_car.car_table(base_bytes)
    check(list(pinned.items()) == list(generated.items()) and tuple(pinned) == sensor_car.COLOR_KEYS,
          "SENSOR_CAR_TABLE in aa-touch.sh matches tools/sensor_car.py in order and sha256")
    check(sensor_car.car_png(base_bytes, "white") == base_bytes,
          "white returns MZD-AIO's unmodified MiniView/Car_sm.png bytes")
    check(len(set(generated.values())) == len(sensor_car.COLORS), "every car colour produces a distinct PNG")

    w0, h0, rows0 = sensor_car.decode_rgba_png(base_bytes)
    check((w0, h0) == (sensor_car.CAR_WIDTH, sensor_car.CAR_HEIGHT), "base Car_sm.png is 84x172")

    decoded = {}
    alpha_ok = glass_ok = tail_ok = True
    for key in sensor_car.COLOR_KEYS:
        png = sensor_car.car_png(base_bytes, key)
        w, h, rows = sensor_car.decode_rgba_png(png)
        decoded[key] = rows
        if (w, h) != (w0, h0):
            alpha_ok = False
        for y in range(h0):
            r0, r1 = rows0[y], rows[y]
            for x in range(w0):
                at = x * 4
                sr, sg, sb, sa = r0[at], r0[at + 1], r0[at + 2], r0[at + 3]
                tr, tg, tb, ta = r1[at], r1[at + 1], r1[at + 2], r1[at + 3]
                if sa != ta:
                    alpha_ok = False
                if sa == 0:
                    continue
                lum = (299 * sr + 587 * sg + 114 * sb + 500) // 1000
                if lum <= 46 and max(abs(tr - sr), abs(tg - sg), abs(tb - sb)) > 1:
                    glass_ok = False
                if y >= 125 and sr - max(sg, sb) >= 36 and not (tr > tg + 30 and tr > tb + 30):
                    tail_ok = False
    check(alpha_ok, "every colour preserves 84x172 dimensions and exact per-pixel alpha")
    check(glass_ok, "dark glass windows stay dark neutral across all colours")
    check(tail_ok, "red tail lamps stay red even on blue, green and yellow cars")

    # Check a sunlit painted hood pixel (x=30, y=28) actually takes the chosen hue.
    hood = lambda key: tuple(decoded[key][28][30 * 4:30 * 4 + 3])
    rr, rg, rb = hood("red")
    br, bg_, bb = hood("blue")
    gr, gg, gb = hood("green")
    kr, kg, kb = hood("black")
    wr, wg, wb = hood("white")
    check(rr > rg + 80 and rr > rb + 80 and bb > br + 80 and gg > gr + 50 and kr < wr - 100,
          "painted body panels take red, blue, green and black tints")

    # Validation and corrupt input rejection.
    for bad in ("purple", "RED", 123):
        try:
            sensor_car.require_color(bad)
            check(False, f"invalid colour {bad!r} rejected")
        except ValueError:
            check(True, f"invalid colour {bad!r} rejected")
    try:
        kits.install_kit(sensor_color="purple")
        check(False, "kits.install_kit rejects an unknown sensor colour")
    except StickError:
        check(True, "kits.install_kit rejects an unknown sensor colour")
    try:
        sensor_car.decode_rgba_png(base_bytes[:-8] + b"\x00" * 8)
        check(False, "corrupt PNG CRC rejected")
    except ValueError:
        check(True, "corrupt PNG CRC rejected")
    tiny = sensor_car.encode_rgba_png(2, 2, [bytearray(8), bytearray(8)])
    try:
        sensor_car.car_png(tiny, "red")
        check(False, "unexpected PNG dimensions rejected")
    except ValueError:
        check(True, "unexpected PNG dimensions rejected")

    # Install kit & CLI builder integration: only Car_sm.png (and PAYLOAD.SHA256) changes; Car_Ds_sm.png stays grey.
    white_payload = kits.install_kit().payload()
    red_payload = kits.install_kit(sensor_color="red").payload()
    changed = sorted(k for k in white_payload if white_payload[k] != red_payload.get(k))
    check(changed == ["PAYLOAD.SHA256", "images/sensors/MiniView/Car_sm.png"]
          and sha(red_payload["images/sensors/MiniView/Car_sm.png"]) == pinned["red"],
          "red install kit changes only MiniView/Car_sm.png and PAYLOAD.SHA256 (Car_Ds_sm.png stays stock MZD-AIO grey)")

    stick_dir = Path(tempfile.mkdtemp(prefix="mo-sensor-stick-"))
    try:
        bs.build(stick_dir, sensor_color="red")
        check(bs.check(stick_dir, sensor_color="red") and not bs.check(stick_dir, sensor_color="white"),
              "build_stick check verifies the chosen sensor colour and catches a different one")
    finally:
        shutil.rmtree(stick_dir, ignore_errors=True)

    print()
    print(f"{len(FAILURES)} failure(s)" if FAILURES else "All tests passed.")
    sys.exit(1 if FAILURES else 0)


if __name__ == "__main__":
    main()
