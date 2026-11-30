#!/usr/bin/env python3
"""Tests for the stick doctor (tools/stickdoctor.py): fabricated logs, no car, no drive.

    python tools/tests/test_stickdoctor.py

SPDX-License-Identifier: GPL-3.0-or-later
"""
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import stickdoctor  # noqa: E402

FAILURES = []


def check(ok: bool, name: str):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        FAILURES.append(name)


def log(*messages, version="1.8.0"):
    """A log as the car writes it: one run, every line with the uptime prefix."""
    lines = [f"[aa-touch 12.3] === MiatOff AA-touch {version} started from /tmp/mnt/sda1 ==="]
    lines += [f"[aa-touch {13 + i}.0] {m}" for i, m in enumerate(messages)]
    return "\n".join(lines) + "\n"


STATE = """MiatOff AA-touch 1.8.0, uptime 55.0 s
overall:      {overall}
firmware:     {firmware}
sm config:    stock (sm.conf)
"""


def state(overall="stock", firmware="74.00.324A (wanted 74.00.324A)"):
    return STATE.format(overall=overall, firmware=firmware)


def test_nothing():
    answer = stickdoctor.explain(None, None)
    check(answer["kind"] == "warn" and "Nothing to read" in answer["title"], "no files: says there is nothing to read")
    check(stickdoctor.explain("", "")["kind"] == "warn", "empty files: the same")


def test_finished():
    text = log("state stock, action meters_on", "done: meters_on, state stock; requesting SafeReboot")
    answer = stickdoctor.explain(text, state("stock"))
    check(answer["kind"] == "ok" and answer["title"] == "The last run finished", "a finished run is ok")
    check("install Meters" in answer["body"], "the finished run names the step in words")
    check(any("Remove the stick" in line for line in answer["next"]), "it says to remove the stick")
    more = log("state stock, action meters_on", "done: meters_on, state stock; requesting SafeReboot",
               "plan: next step after the restart: delay_on")
    check(any("one more step" in line for line in stickdoctor.explain(more, state())["next"]),
          "a plan with another step says to leave the stick in")


def test_cancel_and_plan():
    check(stickdoctor.explain(log("state stock, action cancel", "cancelled; nothing done"), state())["title"]
          == "The last run was cancelled", "a cancelled run is explained")
    check(stickdoctor.explain(log("plan: nothing left to do for state stock"), state())["kind"] == "ok",
          "a complete plan is ok")
    blocked = stickdoctor.explain(
        log("plan not finished: sm.conf is not a known version (boot trim).;opera.ini is not a known version (Meters)."),
        state("unknown"))
    check(blocked["kind"] == "warn" and len([f for f in blocked["findings"] if "known version" in f[1]]) == 2,
          "an unfinished plan lists each reason")


def test_failed():
    text = log("state stock, action install", "ERROR: staged /jci/x failed verification",
               "install failed in state stock; rolling back to stock", "FAILED (install); final state stock; no reboot")
    answer = stickdoctor.explain(text, state("stock"))
    check(answer["kind"] == "bad" and "install touch in Android Auto" in answer["body"],
          "a failed run is bad and names the step")
    check("rolled the change back" in answer["body"], "a rollback is mentioned")
    check(any("checked after it was written" in f[1] for f in answer["findings"]), "the error is in plain words")
    check(any("ERROR: staged" in line for line in answer["technical"]), "the technical line is kept")
    unknown = stickdoctor.explain(log("ERROR: something new happened"), state())
    check(unknown["kind"] == "bad" and any("no plain-words explanation" in f[1] for f in unknown["findings"]),
          "an error nobody wrote words for is still reported")


def test_review_cases():
    tt = stickdoctor.explain(log("state stock, action tt_install", "starting TouchTune (tt_install); see touchtune/touchtune.log",
                                 "TouchTune finished (tt_install, now installed); it requested the restart itself"), state())
    check(tt["kind"] == "ok" and "install TouchTune" in tt["body"], "a TouchTune success without a done line is a success")
    tt_failed = stickdoctor.explain(log("state stock, action tt_install", "FAILED: TouchTune tt_install (TouchTune now stock); see touchtune/touchtune.log"),
                                    state())
    check(tt_failed["kind"] == "bad", "a TouchTune failure is still a failure")
    reboot = stickdoctor.explain(log("state stock, action meters_on", "done: meters_on, state stock; requesting SafeReboot",
                                     "ERROR: SafeReboot failed: no reply"), state())
    check(reboot["kind"] == "warn" and "did not restart" in reboot["title"], "a failed restart request is not reported as plain success")
    check(any("did not accept the restart" in f[1] for f in reboot["findings"]), "the restart failure is among the findings")
    check(any("off and on" in line for line in reboot["next"]) and not any("Remove the stick when" in line for line in reboot["next"]),
          "the advice is to switch the car off and on")
    done_text = "install touch in Android Auto"
    check(done_text in reboot["body"] or "install Meters" in reboot["body"], "the completed change is still named")
    rolled = stickdoctor.explain(log("state stock, action install", "ERROR: staged x failed verification",
                                     "install failed in state partial; rolling back to stock",
                                     "FAILED (install); final state stock; no reboot"), state("stock"))
    check("rolled the change back to stock" in rolled["body"], "a rollback that ended in stock says so")
    half = stickdoctor.explain(log("state stock, action install", "ERROR: staged x failed verification",
                                   "install failed in state partial; rolling back to stock",
                                   "FAILED (install); final state partial; no reboot"), state("partial"))
    check("rolled the change back to stock" not in half["body"] and "undo is not complete" in half["body"],
          "a rollback that ended in partial does not claim stock")
    check(any("remove step" in line for line in half["next"]), "an incomplete undo says to run the remove step")


def test_firmware_and_state():
    wrong = log("state stock, action install", "ERROR: firmware 74.00.999Z, this kit is for 74.00.324A only")
    answer = stickdoctor.explain(wrong, state("stock", "74.00.999Z (wanted 74.00.324A)"))
    check(answer["kind"] == "bad" and any("other firmware" in f[1] for f in answer["findings"]),
          "wrong firmware is explained")
    check(any("74.00.999Z" in f[1] and "74.00.324A" in f[1] for f in answer["findings"]), "both firmware versions are named")
    partial = stickdoctor.explain(
        log("state partial, action install", "done: install, state installed; requesting SafeReboot"), state("partial"))
    check(partial["kind"] == "warn" and any("partly installed" in f[1] for f in partial["findings"]),
          "a partial state turns an ok run into a warning")
    note = state() + "NOTE:         the backup was made while the unit ran sm.conf; it now runs sm_WCP.conf.\n" \
                     "              Nothing is changed.\n"
    check(stickdoctor.parse_state(note)["notes"].startswith("the backup was made"), "NOTE lines of the state report are kept")


def test_interrupted():
    ends = log("state stock, action meters_on", "published sm.conf variant 3")
    answer = stickdoctor.explain(ends, state("partial"))
    check(answer["kind"] == "warn" and "ends without a result" in answer["body"], "a log that just stops is a warning")
    check(any("carries on from where it is" in line for line in answer["next"]), "it says it is safe to run again")
    removed = stickdoctor.explain(log("USB removed before the action; nothing done"), state())
    check(removed["kind"] == "warn" and "taken out" in removed["body"], "a pulled stick is explained")
    stale = stickdoctor.explain(log("stale guard (pid 77 gone); taking over", "state stock, action install",
                                    "done: install, state installed; requesting SafeReboot"), state("installed"))
    check(any("cut off" in f[1] for f in stale["findings"]), "a stale guard is reported")


def test_runs():
    two = log("done: install, state installed; requesting SafeReboot") + \
        log("state installed, action remove", "ERROR: backup in x is not the stock set")
    answer = stickdoctor.explain(two, state("installed"))
    check(answer["kind"] == "bad", "the last run decides")
    check(any("2 runs" in f[1] for f in answer["findings"]), "several runs are counted")
    check(len(stickdoctor.parse_runs(two)) == 2, "parse_runs splits the log into runs")


def test_every_error_has_words():
    """A new ERROR message in the installer that nobody wrote words for is found here."""
    script = (ROOT / "aa-touch-stick/stick/aa-touch.sh").read_text(encoding="utf-8")
    script = re.sub(r"\$\{[^}]*\}", "$x", script)    # ${live#"$R"} holds quotes of its own
    messages = sorted({m.group(1) for m in re.finditer(r'log "ERROR: (.*?)"(?=\s*(?:>&2)?\s*(?:[;&|})]|$))', script, re.M)})
    missing = []
    for message in messages:
        text = re.sub(r"\$\{[^}]*\}|\$\([^)]*\)|\$\w+", "x", message)
        if "no plain-words explanation" in stickdoctor._error_words("ERROR: " + text):
            missing.append(message)
    check(len(messages) > 50, f"found the installer's ERROR messages ({len(messages)})")
    check(not missing, "every ERROR message of the installer has plain words" + (": " + "; ".join(missing) if missing else ""))


def test_read_stick():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        check(stickdoctor.read_stick(root) == {"log": None, "state": None, "plan": None}, "an empty stick has no files")
        (root / stickdoctor.LOG_NAME).write_bytes(
            log("done: remove, state stock; requesting SafeReboot").replace("\n", "\r\n").encode())
        (root / stickdoctor.STATE_NAME).write_text(state("stock"), encoding="utf-8")
        answer = stickdoctor.explain_stick(root)
        check(answer["kind"] == "ok" and "restore everything to stock" in answer["body"], "a stick is read and explained")
        (root / stickdoctor.LOG_NAME).write_bytes(
            b"x" * (stickdoctor.MAX_BYTES + 5000) + b"\n" + log("cancelled; nothing done").encode())
        check(stickdoctor.explain_stick(root)["title"] == "The last run was cancelled", "a huge log is read from its end")
        text = stickdoctor.format_text(answer)
        check(text.startswith("The last run finished") and "What to do:" in text, "the answer can be copied as text")


if __name__ == "__main__":
    for name, function in sorted(globals().items()):
        if name.startswith("test_") and callable(function):
            function()
    print(f"\n{len(FAILURES)} failure(s)")
    sys.exit(1 if FAILURES else 0)
