#!/usr/bin/env python3
"""Check a MiatOff dump against the hashes the installer knows.

Reads the newest dump on a stick (or a dump folder), and says per component
whether it can be installed, is installed, or is blocked. It is deterministic:
the verdict depends only on the dump's files and on the hashes pinned in
aa-touch-stick/stick/aa-touch.sh, never on the time, the machine or the order
files are read in. The same dump always gives the same report, and the report
ends with a fingerprint of the evidence it used.

    python tools/check_dump.py E:\\                 newest dump on the stick
    python tools/check_dump.py path/to/NNN-full-...    one dump folder
    python tools/check_dump.py E:\\ --json --write     also CHECK-REPORT.txt in the dump

Exit status: 0 supported, 1 not supported, 2 incomplete or no dump found.

SPDX-License-Identifier: GPL-3.0-or-later
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import sys

ROOT = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "aa-touch-stick" / "stick" / "aa-touch.sh"
REPORT_NAME = "CHECK-REPORT.txt"

CFG_ATTRS = "775 1000 1000"          # the SM config, both AAP XMLs, List2Ctrl.js and the tweak images, as aa-touch.sh checks
OK_ATTRS = (CFG_ATTRS, "775 0 0")    # root-owned is accepted too: other tunes copy files in as root; our publish resets it
OURS_PRELOAD = ("/data_persist/oem-aa-mod/libpatch-blmjciaapa.so", "/data_persist/miatoff/hub/miatoff-hub.so")
DEVMGR_PATH = "/etc/devmgr_config_master.xml"
USBCLIENT_PATH = "/jci/lib/libjciusbmgr_client.so"
HUB_DIR = "/data_persist/miatoff/hub"

# Order the report lists components in.
COMPONENTS = [
    ("touchtune", "Touch while driving (TouchTune)"),
    ("aa_touch", "Touch in Android Auto"),
    ("trim_dvdtv", "Stop DVD and TV at boot"),
    ("trim_sirius", "Stop SiriusXM at boot"),
    ("trim_pandora", "Stop Pandora at boot"),
    ("trim_stitcher", "Stop Stitcher at boot"),
    ("trim_aha", "Stop Aha at boot"),
    ("warning", "Startup warning"),
    ("menu", "Hide trimmed sources in the Entertainment menu"),
    ("delay", "Shorter list delay"),
    ("safety", "Camera safety text"),
    ("sensors", "Parking sensor graphics"),
    ("meters", "Meters"),
    ("wireless", "Wireless CarPlay (experimental)"),
    ("old_hub", "Wireless CarPlay with the original USB hub (experimental)"),
]

TRIM_KEYS = ["trim_dvdtv", "trim_sirius", "trim_pandora", "trim_stitcher", "trim_aha"]  # bits 1, 2, 4, 8, 16
TRIM_DIGITS = "0123456789abcdefghijklmnopqrstuv"

# State words used in the report and by the GUI.
AVAILABLE, INSTALLED, PARTIAL, BLOCKED, UNCHECKED = "available", "installed", "partial", "blocked", "not checked"
NOT_NEEDED = "not needed"   # the unit already has what the tweak would do; nothing to install or remove


def pinned_constants(script: Path = SCRIPT) -> dict:
    """NAME -> 64-hex sha256 for every pinned constant, plus FW_WANTED."""
    text = script.read_text(encoding="utf-8")
    found = {m.group(1): m.group(2) for m in re.finditer(r"^([A-Z][A-Z0-9_]*)=([0-9a-f]{64})\b", text, re.M)}
    for name in ("SM_TABLE", "SM_WCP_TABLE", "SYS_TABLE", "SAFETY_TABLE", "SENSOR_TABLE", "SENSOR_CAR_TABLE"):
        table = re.search(rf"^{name}='(.*?)'$", text, re.M | re.S)
        if table:
            found[name] = table.group(1)
    fw = re.search(r"^FW_WANTED=(\S+)", text, re.M)
    if fw:
        found["FW_WANTED"] = fw.group(1)
    return found


# The configs the Service Manager may run on, and the pinned table of each.
SM_CONFIGS = {"/jci/sm/sm.conf": "SM_TABLE", "/jci/sm/sm_WCP.conf": "SM_WCP_TABLE"}


def sm_variants(pin: dict, table: str = "SM_TABLE") -> dict:
    """sha256 of the SM config -> (AA touch installed, trim mask: 1 DVD/TV, 2 SiriusXM, 4 Pandora, 8 Stitcher, 16 Aha,
    wireless char: 0 none, w wireless CarPlay, h wireless CarPlay with the original-hub library)."""
    out = {}
    for line in pin.get(table, "").splitlines():
        parts = line.split()
        if (len(parts) == 2 and len(parts[0]) in (2, 3) and parts[0][0] in "01" and parts[0][1] in TRIM_DIGITS
                and parts[0][2:] in ("", "w", "h")):
            out[parts[1]] = (parts[0][0] == "1", TRIM_DIGITS.index(parts[0][1]), parts[0][2:] or "0")
    return out


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump_number(path: Path) -> int:
    match = re.match(r"(\d+)", path.name)
    return int(match.group(1)) if match else -1


def latest_dump(where: Path):
    """The newest dump below `where` (a stick root, a miatoff-dumps folder or a dump), or None."""
    where = Path(where)
    if (where / "SUMMARY.txt").is_file():
        return where
    for base in (where / "miatoff-dumps", where):
        if base.is_dir():
            dumps = [d for d in base.iterdir() if d.is_dir() and (d / "SUMMARY.txt").is_file()]
            if dumps:
                return max(dumps, key=lambda d: (dump_number(d), d.name))
    return None


class Dump:
    """Read-only view of one dump folder."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.summary = self._summary()
        self.keyfiles = self._keyfiles()
        self.evidence = {}

    def _summary(self) -> dict:
        out = {}
        for line in (self.path / "SUMMARY.txt").read_text(encoding="utf-8", errors="replace").splitlines():
            match = re.match(r"^([A-Za-z][A-Za-z0-9_. ]*?):\s+(.*)$", line)
            if match and match.group(1) not in out:
                out[match.group(1)] = match.group(2).strip()
        return out

    def _keyfiles(self) -> dict:
        rows = {}
        table = self.path / "inventory" / "key-files.tsv"
        if table.is_file():
            for line in table.read_text(encoding="utf-8", errors="replace").splitlines()[1:]:
                cols = line.split("\t")
                if len(cols) >= 6 and cols[0].startswith("/"):
                    rows[cols[0]] = {"attrs": cols[2], "sha256": cols[5] if re.fullmatch(r"[0-9a-f]{64}", cols[5]) else None}
        return rows

    @property
    def full(self) -> bool:
        return self.summary.get("mode") == "full"

    def sha(self, unit_path: str):
        """sha256 of a file of the unit: from the copied file if present, else from key-files.tsv."""
        copy = self.path / "static" / "files" / unit_path.lstrip("/")
        if copy.is_file():
            digest = sha256_file(copy)
            self.evidence[unit_path] = digest
            return digest
        row = self.keyfiles.get(unit_path)
        if row and row["sha256"]:
            self.evidence[unit_path] = row["sha256"]
            return row["sha256"]
        return None

    def data(self, unit_path: str):
        """The bytes of a file of the unit when the dump copied it, else None."""
        copy = self.path / "static" / "files" / unit_path.lstrip("/")
        return copy.read_bytes() if copy.is_file() else None

    def attrs(self, unit_path: str):
        row = self.keyfiles.get(unit_path)
        return row["attrs"] if row else None

    def text(self, rel: str) -> str:
        path = self.path / rel
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


# opera.ini: the two flag lines Meters writes (Kansei Link writes the same bytes). The patched file has no pin of its own:
# as in aa-touch.sh (opera_flags_ok) it is the stock file with those lines, so it is recognised by undoing them.
OPERA_PATH = "/jci/opera/opera_home/opera.ini"
OPERA_JS_OFF, OPERA_JS_ON, OPERA_XHR = b"User JavaScript=0", b"User JavaScript=1", b"Allow File XMLHttpRequest=1"
OPERA_DIR_OURS = b"User JavaScript File=/jci/opera/opera_dir/userjs-miatoff/"   # Meters 1.0 only


def opera_flags_ok(data: bytes, stock_sha: str) -> bool:
    """`data` is exactly the stock opera.ini (sha256 `stock_sha`) with the two flag lines."""
    lines = data.split(b"\n")
    if lines.count(OPERA_JS_ON) != 1 or lines.count(OPERA_XHR) != 1 or OPERA_JS_OFF in lines or OPERA_DIR_OURS in lines:
        return False
    i = lines.index(OPERA_JS_ON)
    if i + 1 >= len(lines) or lines[i + 1] != OPERA_XHR:
        return False
    return bool(stock_sha) and hashlib.sha256(b"\n".join(lines[:i] + [OPERA_JS_OFF] + lines[i + 2:])).hexdigest() == stock_sha


def opera_state(dump, pin: dict):
    """stock | patched (the two flags, stock folder) | legacy (Meters 1.0, own folder) | unknown | not checked."""
    digest = dump.sha(OPERA_PATH)
    if digest is None:
        return UNCHECKED
    if digest == pin.get("OPERA_STOCK"):
        return "stock"
    if digest == pin.get("OPERA_LEGACY"):
        return "legacy"
    data = dump.data(OPERA_PATH)
    if data is not None and opera_flags_ok(data, pin.get("OPERA_STOCK", "")):
        return "patched"
    return "unknown"


# Hub schemes as the USB manager (svcjciusbmgr.so, CUsbMgrUSBLogicalDeviceRoot::InitScheme) works them out from a
# fixed table of hub IDs and the USB bus. A scheme 2 hub wins, then 4, then 1. The table also maps any other 0424 hub
# (device class 09) on bus 2 to 1; the dump has no device class, so that row is left out here.
HUB_SCHEMES = {("0424:2640", "2"): 1, ("0424:4501", "1"): 2, ("0508:b000", "2"): 4, ("0508:b001", "2"): 4,
               ("0424:4504", "1"): 4, ("0508:b000", "1"): 4, ("0508:b002", "1"): 4}


def hub_scheme(usb_devices: str):
    """(scheme, "vid:pid on bus N") for the hub in runtime/usb-devices.tsv, or (None, "") if no hub from the table
    is listed (or the dump has no list)."""
    found = {}
    for line in usb_devices.splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) < 2 or "-" not in cols[0]:
            continue
        bus, ids = cols[0].split("-", 1)[0], cols[1].strip().lower()
        if (ids, bus) in HUB_SCHEMES:
            found.setdefault(HUB_SCHEMES[(ids, bus)], f"{ids} on bus {bus}")
    return next(((n, found[n]) for n in (2, 4, 1) if n in found), (None, ""))


def state_of(digest, stock: str, patched: str):
    if digest is None:
        return UNCHECKED
    if digest == stock:
        return "stock"
    if digest == patched:
        return "patched"
    return "unknown"


def check(dump_path: Path, pinned: dict = None) -> dict:
    """The full verdict for one dump, as plain data."""
    pin = pinned if pinned is not None else pinned_constants()
    dump = Dump(dump_path)
    gates, comps = [], {}

    def gate(name, ok, detail):
        gates.append({"name": name, "ok": ok, "detail": detail})

    # --- gates: the installer refuses the whole run if one of these fails
    fw = dump.summary.get("firmware")
    base = lambda v: re.sub(r"(?<=\d)[A-Z]$", "", v or "")   # 74.00.324A and 74.00.324 are the same firmware
    gate("firmware", None if fw is None else base(fw) == base(pin.get("FW_WANTED")),
         f"{fw or '?'} (need {pin.get('FW_WANTED')})")
    for key, path, name in (("BLM_SHA256", "/jci/aapa/blmjciaapa.so", "Android Auto library"),
                            ("AAP_SHA256", "/usr/bin/aap_service", "Android Auto service")):
        digest = dump.sha(path)
        gate(name, None if digest is None else digest == pin.get(key),
             "known build" if digest == pin.get(key) else ("not in this dump" if digest is None else f"unknown build {digest[:12]}"))
    ps = dump.text("runtime/ps.txt") + dump.text("runtime/ps-w.txt")
    active = re.search(r"/jci/sm/sm -f (\S+)", ps)
    sm_path = active.group(1) if active else None
    gate("service manager config", None if not active else sm_path in SM_CONFIGS,
         sm_path or "not in this dump")
    mounts = dump.text("runtime/proc-mounts.txt")
    persist = next((l for l in mounts.splitlines() if "/data_persist" in l), None)
    gate("/data_persist writable", None if persist is None else bool(re.search(r"\brw\b|[ ,]rw[ ,]", persist)),
         "rw" if persist and re.search(r"[ ,]rw[ ,]", persist) else ("read-only" if persist else "not in this dump"))
    tools = dump.summary.get("hash tools", "")
    gate("sha256 tool on the unit", None if not tools else "sha256=none" not in tools, tools or "not in this dump")
    foreign = [l for l in dump.text("runtime/ld_preload.tsv").splitlines()
               if l.strip() and not any(ours in l for ours in OURS_PRELOAD)]
    gate("no foreign LD_PRELOAD", not foreign, "none" if not foreign else f"{len(foreign)} other")

    blocked = [g for g in gates if g["ok"] is False]

    # --- components
    def result(state, detail):
        return {"state": BLOCKED if blocked and state in (AVAILABLE,) else state, "detail": detail}

    common = state_of(dump.sha("/jci/gui/common/js/Common.js"), pin.get("COMMON_STOCK"), pin.get("COMMON_PATCHED"))
    comps["touchtune"] = result({"stock": AVAILABLE, "patched": INSTALLED, "unknown": BLOCKED}.get(common, UNCHECKED),
                                {"stock": "Common.js is stock", "patched": "Common.js has the TouchTune edit",
                                 "unknown": "Common.js is an unknown version"}.get(common, "Common.js not in this dump"))

    # The installer only changes the config the Service Manager runs on.
    sm_path = sm_path if sm_path in SM_CONFIGS else "/jci/sm/sm.conf"
    sm_name = sm_path.rsplit("/", 1)[1]
    sm_digest = dump.sha(sm_path)
    variant = sm_variants(pin, SM_CONFIGS[sm_path]).get(sm_digest) if sm_digest else None
    xml = state_of(dump.sha("/etc/aap_system_attributes.xml"), pin.get("XML_STOCK"), pin.get("XML_PATCHED"))
    ucp = state_of(dump.sha("/etc/aap_system_attributes_UCP.xml"), pin.get("UCP_STOCK"), pin.get("UCP_PATCHED"))
    if sm_digest is None or UNCHECKED in (xml, ucp):
        comps["aa_touch"] = {"state": UNCHECKED, "detail": "needs a FULL dump"}
        for key in TRIM_KEYS:
            comps[key] = {"state": UNCHECKED, "detail": "needs a FULL dump"}
    elif variant is None or "unknown" in (xml, ucp):
        comps["aa_touch"] = {"state": BLOCKED, "detail": f"{sm_name} or an AAP XML is not a known version"}
        for key in TRIM_KEYS:
            comps[key] = {"state": BLOCKED, "detail": f"{sm_name} is not a known version"}
    else:
        aa_on, mask, _ = variant
        parts = [aa_on, xml == "patched", ucp == "patched"]
        listing = dump.text("runtime/data_persist-ls.txt")
        if all(parts):
            shim = "libpatch-blmjciaapa.so.off" in listing and "libpatch-blmjciaapa.so\n" not in listing
            comps["aa_touch"] = result(INSTALLED, "installed, switched off" if shim else "installed")
        elif not any(parts):
            comps["aa_touch"] = result(AVAILABLE, "all three files are stock")
        else:
            comps["aa_touch"] = {"state": PARTIAL, "detail": "some files patched, some stock: run the stick's REMOVE/FINISH"}
        for bit, key in zip((1, 2, 4, 8, 16), TRIM_KEYS):
            on = bool(mask & bit)
            comps[key] = result(INSTALLED if on else AVAILABLE, "off at boot" if on else "starts as usual")
    for key in ("aa_touch", *TRIM_KEYS):
        if comps[key]["state"] in (AVAILABLE, INSTALLED, PARTIAL):
            for path in (sm_path, "/etc/aap_system_attributes.xml", "/etc/aap_system_attributes_UCP.xml"):
                attrs = dump.attrs(path)
                if attrs is not None and attrs not in OK_ATTRS:
                    comps[key] = {"state": BLOCKED, "detail": f"{path} has unexpected permissions ({attrs})"}
                    break

    # systemApp.js has 66 known files: the warning edit (first char 0/1) and the hidden Entertainment sources
    # (second char, the menu code: 0 = off, w = on and nothing hidden, else the trim char of the groups hidden).
    sys_digest = dump.sha("/jci/gui/apps/system/js/systemApp.js")
    sys_codes = {}
    for line in pin.get("SYS_TABLE", "").splitlines():
        if len(line.split()) == 2:
            sys_codes[line.split()[1]] = line.split()[0]
    if sys_digest is None:
        warn = menu = UNCHECKED
    elif sys_digest in sys_codes:
        warn = "patched" if sys_codes[sys_digest].startswith("1") else "stock"
        menu = "stock" if sys_codes[sys_digest].endswith("0") else "patched"
    else:
        warn = menu = "unknown"
    comps["warning"] = result({"stock": AVAILABLE, "patched": INSTALLED, "unknown": BLOCKED}.get(warn, UNCHECKED),
                              {"stock": "systemApp.js is stock", "patched": "warning is skipped",
                               "unknown": "systemApp.js is an unknown version"}.get(warn, "needs a FULL dump"))

    comps["menu"] = result({"stock": AVAILABLE, "patched": INSTALLED, "unknown": BLOCKED}.get(menu, UNCHECKED),
                           {"stock": "all sources are listed", "patched": "the sources you stop at boot are hidden",
                            "unknown": "systemApp.js is an unknown version"}.get(menu, "needs a FULL dump"))

    delay = state_of(dump.sha("/jci/gui/common/controls/List2/js/List2Ctrl.js"), pin.get("LIST_STOCK"), pin.get("LIST_PATCHED"))
    comps["delay"] = result({"stock": AVAILABLE, "patched": INSTALLED, "unknown": BLOCKED}.get(delay, UNCHECKED),
                            {"stock": "List2Ctrl.js is stock", "patched": "the delay is shorter",
                             "unknown": "List2Ctrl.js is an unknown version"}.get(delay, "needs a FULL dump"))
    list_attrs = dump.attrs("/jci/gui/common/controls/List2/js/List2Ctrl.js")
    if comps["delay"]["state"] in (AVAILABLE, INSTALLED) and list_attrs not in (None, *OK_ATTRS):
        comps["delay"] = {"state": BLOCKED, "detail": f"List2Ctrl.js has unexpected permissions ({list_attrs})"}

    # Image sets (dumps from 1.4.0 on hash the images): every image stock or new.
    sensor_car_rel = "MiniView/Car_sm.png"
    car_colors = {parts[1]: parts[0] for line in pin.get("SENSOR_CAR_TABLE", "").splitlines()
                  if len(parts := line.split()) == 2}
    for key, table, what, done in (("safety", "SAFETY_TABLE", "SafetyText image", "the safety text is blank"),
                                   ("sensors", "SENSOR_TABLE", "parking sensor image", "semi-transparent")):
        rows = [line.split() for line in pin.get(table, "").splitlines() if len(line.split()) == 3]
        images = [(row, dump.sha("/jci/nativegui/images/" + row[0])) for row in rows]
        is_new = lambda row, d, k=key: d == row[2] or (k == "sensors" and row[0] == sensor_car_rel and d in car_colors)
        if not rows or any(digest is None for _, digest in images):
            comps[key] = {"state": UNCHECKED, "detail": "needs a FULL dump from MiatOff dump 1.4.0 or later"}
        elif any(digest != row[1] and not is_new(row, digest) for row, digest in images):
            comps[key] = {"state": BLOCKED, "detail": f"a {what} is an unknown version"}
        elif any(dump.attrs("/jci/nativegui/images/" + row[0]) not in (None, *OK_ATTRS) for row in rows):
            comps[key] = {"state": BLOCKED, "detail": f"a {what} has unexpected permissions"}
        elif all(digest == row[1] for row, digest in images):
            comps[key] = result(AVAILABLE, f"all {len(rows)} {what}s are stock")
        elif all(is_new(row, digest) for row, digest in images):
            car_digest = next((d for r, d in images if key == "sensors" and r[0] == sensor_car_rel), None)
            color = car_colors.get(car_digest, "white")
            comps[key] = result(INSTALLED, f"{done} ({color} car)" if color != "white" else done)
        else:
            comps[key] = {"state": PARTIAL, "detail": "some images replaced, some stock: run the stick's CAMERA again"}

    # Wireless CarPlay: the wireless lines in the SM config and both @board@ values of the Device Manager master
    # set to TRUE; sm_WCP.conf has it from the factory. The original-hub library: preloaded by the SM config (h)
    # and active in /data_persist/miatoff/hub (the dump lists /data_persist).
    devmgr = state_of(dump.sha(DEVMGR_PATH), pin.get("DEVMGR_STOCK"), pin.get("DEVMGR_PATCHED"))
    usbclient = dump.sha(USBCLIENT_PATH)
    wl = variant[2] if variant else None
    native = sm_path.endswith("/sm_WCP.conf")
    listing = dump.text("runtime/data_persist-ls.txt")
    hub_on = "miatoff-hub.so\n" in listing or listing.rstrip().endswith("miatoff-hub.so")
    hub_any = hub_on or "miatoff-hub.so.off" in listing or "/miatoff/hub:" in listing
    scheme, hub_ids = hub_scheme(dump.text("runtime/usb-devices.tsv"))
    if wl is None or devmgr == UNCHECKED:
        comps["wireless"] = {"state": UNCHECKED if sm_digest is None or devmgr == UNCHECKED else BLOCKED,
                             "detail": "needs a FULL dump" if sm_digest is None or devmgr == UNCHECKED
                             else f"{sm_name} is not a known version"}
    elif devmgr == "unknown":
        comps["wireless"] = {"state": BLOCKED, "detail": "devmgr_config_master.xml is an unknown version"}
    elif native:
        # Nothing to install or remove: the car refuses both steps on a unit that runs sm_WCP.conf.
        comps["wireless"] = ({"state": NOT_NEEDED, "detail": "already on in the software from the factory (the board makes the unit run sm_WCP.conf)"}
                             if devmgr == "stock" else
                             {"state": PARTIAL, "detail": "devmgr_config_master.xml edited on a unit that runs sm_WCP.conf"})
    elif wl == "0" and devmgr == "stock":
        comps["wireless"] = result(AVAILABLE, "sm.conf and devmgr_config_master.xml are stock")
    elif wl != "0" and devmgr == "patched":
        comps["wireless"] = result(INSTALLED, "on")
    else:
        comps["wireless"] = {"state": PARTIAL, "detail": "half installed: run the stick's wireless CarPlay step again"}
    if comps["wireless"]["state"] == UNCHECKED:
        comps["old_hub"] = {"state": UNCHECKED, "detail": comps["wireless"]["detail"]}
    elif usbclient is None:
        comps["old_hub"] = {"state": UNCHECKED, "detail": "needs a dump from MiatOff dump 1.6.0 or later"}
    elif usbclient != pin.get("USBCLIENT_SHA256"):
        comps["old_hub"] = {"state": BLOCKED, "detail": f"libjciusbmgr_client.so is an unknown build {usbclient[:12]}"}
    elif wl == "h" and hub_on:
        comps["old_hub"] = result(INSTALLED, "on")
    elif wl != "h" and not hub_any and scheme == 4:
        comps["old_hub"] = {"state": NOT_NEEDED, "detail": f"the hub already reports scheme 4 ({hub_ids})"}
    elif wl != "h" and not hub_any:
        hub_note = f"; original hub {hub_ids}, scheme {scheme}" if scheme else ""
        comps["old_hub"] = result(AVAILABLE, ("off" if native or comps["wireless"]["state"] == INSTALLED
                                              else "off (needs wireless CarPlay on)") + hub_note)
    else:
        comps["old_hub"] = {"state": PARTIAL, "detail": "half installed or switched off by MIATOFF-RESTORE: "
                                                        "run the stick's original-hub step again"}

    opera = opera_state(dump, pin)
    gap2 = state_of(dump.sha("/jci/scripts/stage_gap2.sh"), pin.get("GAP2_STOCK"), pin.get("GAP2_PATCHED"))
    if UNCHECKED in (opera, gap2):
        comps["meters"] = {"state": UNCHECKED, "detail": "needs a FULL dump"}
    elif "unknown" in (opera, gap2):
        comps["meters"] = {"state": BLOCKED, "detail": "opera.ini or stage_gap2.sh is not a known version"}
    elif opera == gap2 == "stock":
        comps["meters"] = result(AVAILABLE, "opera.ini and stage_gap2.sh are stock")
    elif gap2 == "stock" and opera == "patched":
        comps["meters"] = result(AVAILABLE, "user scripts are already on (another tool, such as Kansei Link, uses them)")
    elif gap2 == "patched" and opera == "patched":
        comps["meters"] = result(INSTALLED, "installed")
    elif gap2 == "patched" and opera == "legacy":
        comps["meters"] = result(INSTALLED, "installed (the Meters 1.0 layout: installing again moves it to the "
                                            "shared userjs folder)")
    else:
        comps["meters"] = {"state": PARTIAL, "detail": "half installed: run the stick's REPAIR/REMOVE"}

    if not blocked and all(g["ok"] for g in gates) and all(c["state"] != UNCHECKED for c in comps.values()):
        overall = "supported"
    elif blocked:
        overall = "not supported"
    else:
        overall = "incomplete"
    fingerprint = hashlib.sha256("".join(f"{k} {v}\n" for k, v in sorted(dump.evidence.items())).encode()).hexdigest()
    return {"dump": dump.path.name, "mode": dump.summary.get("mode", "?"), "overall": overall,
            "gates": gates, "components": {k: comps[k] for k, _ in COMPONENTS}, "fingerprint": fingerprint}


def format_report(verdict: dict) -> str:
    out = [f"MiatOff check of {verdict['dump']} ({verdict['mode']} dump)", "", "Unit"]
    for g in verdict["gates"]:
        mark = {True: "OK     ", False: "FAILED ", None: "?      "}[g["ok"]]
        out.append(f"  {mark}{g['name']}: {g['detail']}")
    out += ["", "Components"]
    for key, title in COMPONENTS:
        c = verdict["components"][key]
        out.append(f"  {title:<34}{c['state'].upper():<14}{c['detail']}")
    out.append("")
    notes = {"supported": "SUPPORTED: every check passed on a known firmware.",
             "not supported": "NOT SUPPORTED: the installer would refuse to change this unit (see FAILED above).",
             "incomplete": "INCOMPLETE: some checks need a FULL dump. Run the dump stick in FULL mode."}
    out.append("Result: " + notes[verdict["overall"]])
    out.append(f"Evidence fingerprint: {verdict['fingerprint']}")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("where", help="stick root, miatoff-dumps folder or one dump folder")
    parser.add_argument("--json", action="store_true", help="print the verdict as JSON")
    parser.add_argument("--write", action="store_true", help=f"also write {REPORT_NAME} into the dump folder")
    args = parser.parse_args(argv)
    dump = latest_dump(Path(args.where))
    if dump is None:
        print(f"No dump found in {args.where}. Run the 'Check my car' stick in the car first.", file=sys.stderr)
        return 2
    verdict = check(dump)
    text = json.dumps(verdict, indent=2, sort_keys=True) + "\n" if args.json else format_report(verdict)
    print(text, end="")
    if args.write:
        (dump / REPORT_NAME).write_text(format_report(verdict), encoding="utf-8", newline="\n")
    return {"supported": 0, "not supported": 1}.get(verdict["overall"], 2)


if __name__ == "__main__":
    sys.exit(main())
