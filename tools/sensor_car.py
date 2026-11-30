#!/usr/bin/env python3
"""Car outline colours for the semi-transparent parking sensor overlay (MiniView/Car_sm.png).

MZD-AIO ships one semi-transparent white car (vendor/mzd-aio/transparent-parking-sensor/MiniView/Car_sm.png,
left unmodified). For the other colours in COLORS this module tints its painted body panels in pure Python
(integer-only pixel math and a fixed-Huffman RFC 1951 DEFLATE encoder, so every OS and zlib version produces
the exact same bytes and sha256), while keeping its alpha channel, dark glass windows, shading and red tail
lamps intact. Every resulting sha256 is pinned in SENSOR_CAR_TABLE of aa-touch-stick/stick/aa-touch.sh.

    python tools/sensor_car.py      print SENSOR_CAR_TABLE for aa-touch.sh

SPDX-License-Identifier: GPL-3.0-or-later
"""
from functools import lru_cache
import hashlib
from pathlib import Path
import struct
import zlib

SENSOR_CAR_REL = "MiniView/Car_sm.png"
DEFAULT_COLOR = "white"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
CAR_WIDTH, CAR_HEIGHT = 84, 172

# (key, label, UI swatch hex, target RGB, tint strength out of 256)
COLORS = (
    ("white", "White", "#e8eef5", (255, 255, 255), 0),
    ("red", "Red", "#d93038", (225, 42, 48), 210),
    ("blue", "Blue", "#2e76eb", (46, 118, 235), 210),
    ("grey", "Grey", "#848c96", (132, 140, 150), 218),
    ("silver", "Silver", "#bcc4ce", (188, 196, 206), 205),
    ("black", "Black", "#464b53", (58, 62, 68), 225),
    ("yellow", "Yellow", "#f5ca24", (245, 202, 36), 210),
    ("orange", "Orange", "#f07020", (240, 112, 32), 215),
    ("green", "Green", "#269e56", (38, 158, 86), 210),
)
COLOR_KEYS = tuple(key for key, *_ in COLORS)
COLOR_LABELS = {key: label for key, label, *_ in COLORS}
COLOR_SWATCHES = {key: swatch for key, _label, swatch, *_ in COLORS}
_COLOR_SPEC = {key: (rgb, strength) for key, _label, _swatch, rgb, strength in COLORS}


def valid_color(color) -> bool:
    return isinstance(color, str) and color in _COLOR_SPEC


def require_color(color) -> str:
    if color is None or color == "":
        return DEFAULT_COLOR
    if not valid_color(color):
        raise ValueError(f"Unknown parking sensor car colour: {color!r}")
    return color


def decode_rgba_png(data: bytes) -> tuple:
    """Decode an 8-bit non-interlaced RGBA PNG into (width, height, [bytearray row, ...])."""
    if len(data) < 45 or data[:8] != PNG_SIGNATURE:
        raise ValueError("Not a PNG image")
    at = 8
    width = height = None
    idat = bytearray()
    seen_iend = False
    while at + 12 <= len(data):
        length = struct.unpack(">I", data[at:at + 4])[0]
        kind = data[at + 4:at + 8]
        body = data[at + 8:at + 8 + length]
        if len(body) != length:
            raise ValueError("Truncated PNG chunk")
        crc = struct.unpack(">I", data[at + 8 + length:at + 12 + length])[0]
        if (zlib.crc32(kind + body) & 0xFFFFFFFF) != crc:
            raise ValueError(f"Corrupt PNG chunk {kind!r}")
        at += 12 + length
        if kind == b"IHDR":
            if length != 13:
                raise ValueError("Invalid PNG IHDR length")
            width, height, depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", body)
            if (depth, color_type, comp, filt, interlace) != (8, 6, 0, 0, 0):
                raise ValueError("Expected 8-bit non-interlaced RGBA PNG")
        elif kind == b"IDAT":
            idat.extend(body)
        elif kind == b"IEND":
            seen_iend = True
            break
    if not seen_iend or width is None or at != len(data):
        raise ValueError("Incomplete PNG image")
    raw = zlib.decompress(bytes(idat))
    stride = width * 4
    if len(raw) != height * (1 + stride):
        raise ValueError("Unexpected PNG scanline length")
    rows, pos, prev = [], 0, bytearray(stride)
    for _ in range(height):
        mode = raw[pos]
        pos += 1
        row = bytearray(raw[pos:pos + stride])
        pos += stride
        if mode == 0:
            pass
        elif mode == 1:
            for x in range(4, stride):
                row[x] = (row[x] + row[x - 4]) & 0xFF
        elif mode == 2:
            for x in range(stride):
                row[x] = (row[x] + prev[x]) & 0xFF
        elif mode == 3:
            for x in range(stride):
                left = row[x - 4] if x >= 4 else 0
                row[x] = (row[x] + ((left + prev[x]) >> 1)) & 0xFF
        elif mode == 4:
            for x in range(stride):
                a = row[x - 4] if x >= 4 else 0
                b = prev[x]
                c = prev[x - 4] if x >= 4 else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                predictor = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[x] = (row[x] + predictor) & 0xFF
        else:
            raise ValueError(f"Unsupported PNG filter {mode}")
        rows.append(row)
        prev = row
    return width, height, rows


def _rev_bits(value: int, bits: int) -> int:
    out = 0
    for _ in range(bits):
        out = (out << 1) | (value & 1)
        value >>= 1
    return out


_LIT_CODE = tuple(
    (_rev_bits(0x30 + i, 8), 8) if i < 144 else
    (_rev_bits(0x190 + i - 144, 9), 9) if i < 256 else
    (_rev_bits(i - 256, 7), 7) if i < 280 else
    (_rev_bits(0xC0 + i - 280, 8), 8)
    for i in range(288)
)
_LEN_TABLE = (
    (3, 0), (4, 0), (5, 0), (6, 0), (7, 0), (8, 0), (9, 0), (10, 0),
    (11, 1), (13, 1), (15, 1), (17, 1), (19, 2), (23, 2), (27, 2), (31, 2),
    (35, 3), (43, 3), (51, 3), (59, 3), (67, 4), (83, 4), (99, 4), (115, 4),
    (131, 5), (163, 5), (195, 5), (227, 5), (258, 0),
)
_DIST_TABLE = (
    (1, 0), (2, 0), (3, 0), (4, 0), (5, 1), (7, 1), (9, 2), (13, 2), (17, 3), (25, 3),
    (33, 4), (49, 4), (65, 5), (97, 5), (129, 6), (193, 6), (257, 7), (385, 7),
    (513, 8), (769, 8), (1025, 9), (1537, 9), (2049, 10), (3073, 10), (4097, 11),
    (6145, 11), (8193, 12), (12289, 12), (16385, 13), (24577, 13),
)
_DIST_CODE = tuple(_rev_bits(i, 5) for i in range(30))


def _zlib_fixed(data: bytes) -> bytes:
    """Deterministic RFC 1950/1951 stream (fixed Huffman + hash-chain LZ77, independent of system zlib)."""
    buf, nbits, out = 0, 0, bytearray()

    def put(code: int, bits: int) -> None:
        nonlocal buf, nbits
        buf |= code << nbits
        nbits += bits
        while nbits >= 8:
            out.append(buf & 0xFF)
            buf >>= 8
            nbits -= 8

    put(0b011, 3)  # BFINAL=1, BTYPE=01 (fixed Huffman)
    size, head, i = len(data), {}, 0
    while i < size:
        best_len = best_dist = 0
        if i + 3 <= size:
            key = data[i:i + 3]
            prev = head.get(key, -1)
            head[key] = i
            if prev >= 0 and 0 < i - prev <= 32768:
                limit = min(258, size - i)
                length = 3
                while length < limit and data[prev + length] == data[i + length]:
                    length += 1
                best_len, best_dist = length, i - prev
        if best_len >= 3:
            for idx in range(len(_LEN_TABLE) - 1, -1, -1):
                base, extra = _LEN_TABLE[idx]
                if best_len >= base:
                    put(*_LIT_CODE[257 + idx])
                    if extra:
                        put(best_len - base, extra)
                    break
            for idx in range(len(_DIST_TABLE) - 1, -1, -1):
                base, extra = _DIST_TABLE[idx]
                if best_dist >= base:
                    put(_DIST_CODE[idx], 5)
                    if extra:
                        put(best_dist - base, extra)
                    break
            for step in range(1, best_len):
                if i + step + 3 <= size:
                    head[data[i + step:i + step + 3]] = i + step
            i += best_len
        else:
            put(*_LIT_CODE[data[i]])
            i += 1
    put(*_LIT_CODE[256])
    if nbits:
        out.append(buf & 0xFF)
    return b"\x78\x9c" + bytes(out) + struct.pack(">I", zlib.adler32(data) & 0xFFFFFFFF)


def _chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def encode_rgba_png(width: int, height: int, rows: list) -> bytes:
    """Encode 8-bit RGBA scanlines deterministically using PNG Sub filtering."""
    stride = width * 4
    filtered = bytearray()
    for row in rows:
        filtered.append(1)  # Sub filter
        for x in range(stride):
            left = row[x - 4] if x >= 4 else 0
            filtered.append((row[x] - left) & 0xFF)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return PNG_SIGNATURE + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", _zlib_fixed(bytes(filtered))) + _chunk(b"IEND", b"")


def _tint_rows(width: int, rows: list, rgb: tuple, strength: int) -> list:
    tr, tg, tb = rgb
    out = []
    for y, row in enumerate(rows):
        tinted = bytearray(len(row))
        for x in range(width):
            at = x * 4
            r, g, b, a = row[at], row[at + 1], row[at + 2], row[at + 3]
            if a == 0:
                continue
            redness = r - (g if g >= b else b)
            keep_tail = min(256, (redness - 12) * 256 // 24) if (y >= 125 and redness > 12) else 0
            lum = (299 * r + 587 * g + 114 * b + 500) // 1000
            # Dark glass (lum <= 46) stays dark neutral; painted panels take the car colour; highlights keep sheen.
            body = min(256, max(0, (lum - 46) * 256 // 71)) * (256 - keep_tail) // 256
            spec = max(0, (lum - 224) * 72 // 31)
            mix = (strength * body + 128) // 256
            for ch, src_c, target_c in ((0, r, tr), (1, g, tg), (2, b, tb)):
                base_c = (lum * target_c + 127) // 255
                lit_c = base_c + ((255 - base_c) * spec + 128) // 256
                tinted[at + ch] = max(0, min(255, (src_c * (256 - mix) + lit_c * mix + 128) // 256))
            tinted[at + 3] = a
        out.append(tinted)
    return out


@lru_cache(maxsize=None)
def car_png(base_png: bytes, color: str = DEFAULT_COLOR) -> bytes:
    """Return MiniView/Car_sm.png for `color`. White is MZD-AIO's unmodified file."""
    color = require_color(color)
    width, height, rows = decode_rgba_png(base_png)
    if (width, height) != (CAR_WIDTH, CAR_HEIGHT):
        raise ValueError(f"Expected {CAR_WIDTH}x{CAR_HEIGHT} Car_sm.png, got {width}x{height}")
    if color == DEFAULT_COLOR:
        return base_png
    rgb, strength = _COLOR_SPEC[color]
    return encode_rgba_png(width, height, _tint_rows(width, rows, rgb, strength))


def car_table(base_png: bytes) -> dict:
    """color -> sha256 for every colour in COLORS."""
    return {key: hashlib.sha256(car_png(base_png, key)).hexdigest() for key in COLOR_KEYS}


if __name__ == "__main__":
    source = Path(__file__).resolve().parents[1] / "vendor/mzd-aio/transparent-parking-sensor" / SENSOR_CAR_REL
    for name, digest in car_table(source.read_bytes()).items():
        print(f"{name} {digest}")
