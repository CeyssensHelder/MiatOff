"""Explains, in plain words, what happened when a MiatOff stick was used in the car.

The installer on the car (aa-touch-stick/stick/aa-touch.sh) leaves two files on the stick: `miatoff-aa-touch.log`
(every run appends to it) and `aa-touch-state.txt` (the unit's state after the last run). This reads them and says
what the last run did, whether the unit is in a good state, and what to do next. No widgets, nothing is changed.

SPDX-License-Identifier: GPL-3.0-or-later
"""
from pathlib import Path
import re

LOG_NAME = "miatoff-aa-touch.log"
STATE_NAME = "aa-touch-state.txt"
PLAN_NAME = "miatoff-plan.txt"
# A log that was never cleaned can be long; the last run is at its end.
MAX_BYTES = 400_000

RUN_START = re.compile(r"\[aa-touch [^\]]*\] === MiatOff AA-touch (\S+) started from (\S+) ===")
LINE = re.compile(r"^\[aa-touch [^\]]*\] (.*)$")

ACTIONS = {
    "install": "install touch in Android Auto",
    "remove": "restore everything to stock",
    "disable": "turn touch in Android Auto off",
    "enable": "turn touch in Android Auto on again",
    "tt_install": "install TouchTune (touch while driving)",
    "tt_remove": "remove TouchTune",
    "trim_on": "stop DVD, TV, SiriusXM, Pandora and Stitcher at boot",
    "trim_aha": "stop DVD, TV, SiriusXM, Pandora, Stitcher and Aha at boot",
    "trim_off": "restore the boot trim",
    "trim_plan": "change the boot trim",
    "plan_target_trim": "change the boot trim",
    "disc_off": "skip the startup warning",
    "disc_on": "show the startup warning again",
    "menu_on": "hide the trimmed items in the Entertainment menu",
    "menu_off": "show all sources in the Entertainment menu",
    "menu_target": "update the Entertainment menu",
    "delay_on": "shorten the list delay",
    "delay_off": "restore the list delay",
    "safety_on": "blank the camera safety text",
    "safety_off": "show the camera safety text again",
    "sensors_on": "install the parking sensor graphics",
    "sensors_off": "restore the parking sensor graphics",
    "meters_on": "install Meters",
    "meters_off": "remove Meters",
    "wireless_on": "turn on wireless CarPlay",
    "wireless_off": "turn off wireless CarPlay",
    "hub_on": "install the original-USB-hub library for wireless CarPlay",
    "hub_off": "remove the original-USB-hub library",
    "cancel": "do nothing (cancelled)",
}

# What an ERROR line means, first match wins. The groups of the pattern are not used; the text is fixed.
ERRORS = [
    (r"wireless CarPlay is the factory", "This unit already has wireless CarPlay from the factory, so there was nothing to turn on."),
    (r"original-hub library is on", "The original-USB-hub library is still installed. Remove it first: the plan does that by itself."),
    (r"needs wireless CarPlay", "The original-USB-hub library only works with wireless CarPlay. Turn wireless CarPlay on first."),
    (r"miatoff-hub\.so on the stick", "A file on the stick is missing or damaged. Make the install stick again."),
    (r"firmware .*this kit is for", "The unit runs another firmware than this kit was made for, so it refused to change anything."),
    (r"cannot read firmware", "The installer could not read the unit's firmware version, so it changed nothing."),
    (r"is not the analysed build", "A system file of the unit is not the one this kit was checked against, so it changed nothing."),
    (r"Service Manager is not running", "The unit's Service Manager uses a configuration this kit does not know, so it changed nothing."),
    (r"/data_persist is not", "The unit's data area was not writable as expected, so it changed nothing."),
    (r"shim on the stick|libpatch\.conf on the stick|miatoff-app on the stick|images on the stick", "A file on the stick is missing or damaged. Make the install stick again."),
    (r"TouchTune is not on this stick", "TouchTune is not on this stick. Make the install stick again."),
    (r"unknown state; refusing", "The unit's Android Auto files are not a version this kit knows, so it changed nothing."),
    (r"(is|are) not a known (variant|version)|images are not all|not the stock (file|set)|no verified (stock source|backup)",
     "A file on the unit is not a version this kit knows, or its stock backup is missing, so it left it alone."),
    (r"cannot (build|patch)|shim state|original-hub library state", "A file could not be prepared the way the kit expected, so it left the unit alone."),
    (r"failed verification|failed read-back|does not match its hash", "A file was checked after it was written and did not match. The kit stopped and rolled back."),
    (r"(?i)rollback incomplete|revert incomplete|restore incomplete", "Undoing a change did not fully finish. Run this stick again and choose the remove step."),
    (r"not allowed in state", "The chosen step does not fit the unit's current state, so it was refused."),
    (r"SafeReboot", "The unit did not accept the restart request. The changes are finished; switch the unit off and on."),
    (r"dialog failed", "The unit's pop-up did not show, so nothing was done."),
    (r"not writable|fsync is unavailable|remount root", "The unit's storage could not be written safely, so the run stopped."),
    (r"another run|cannot take guard", "Another run was already going, so this one stopped."),
    (r"final state is|ERROR: after ", "After the change the unit was not in the expected state, so the run stopped."),
    (r"watchdog|dbus-send|sha256 tool", "A tool the installer needs is missing or did not answer on this unit, so the run stopped."),
    (r"conflicting state|is not a file|is not a folder|holds other files|refusing to remove", "Something on the unit was not as expected, so the kit left it alone."),
]

STATE_TEXT = {
    "stock": ("ok", "Android Auto touch is not installed (stock)."),
    "installed": ("ok", "Touch in Android Auto is installed."),
    "disabled": ("ok", "Touch in Android Auto is installed but switched off."),
    "partial": ("warn", "Touch in Android Auto is only partly installed. Run the stick again."),
    "unknown": ("bad", "The unit's Android Auto files are not a version this kit knows."),
}


def read_stick(root) -> dict:
    """The files the car left at the root of a stick: {'log', 'state', 'plan'} (None for one that is not there)."""
    root = Path(root)
    out = {}
    for key, name in (("log", LOG_NAME), ("state", STATE_NAME), ("plan", PLAN_NAME)):
        path = root / name
        try:
            with open(path, "rb") as handle:
                size = path.stat().st_size
                if key == "log" and size > MAX_BYTES:
                    handle.seek(size - MAX_BYTES)
                out[key] = handle.read(MAX_BYTES).decode("utf-8", "replace").replace("\r\n", "\n")
        except OSError:
            out[key] = None
    return out


def parse_runs(log: str) -> list:
    """Each run in the log: {'version', 'usb', 'lines'} with the log text of that run (the prefix cut off)."""
    runs = []
    for raw in (log or "").split("\n"):
        start = RUN_START.match(raw)
        if start:
            runs.append({"version": start.group(1), "usb": start.group(2), "lines": []})
            continue
        if not runs:
            runs.append({"version": "?", "usb": "?", "lines": []})
        match = LINE.match(raw)
        text = match.group(1) if match else raw.strip()
        if text:
            runs[-1]["lines"].append(text)
    return [run for run in runs if run["lines"] or run["version"] != "?"]


def parse_state(text: str) -> dict:
    """The unit's state report as {label: value}; notes the installer added are under 'notes'."""
    out, notes = {}, []
    for raw in (text or "").split("\n"):
        if raw.startswith("NOTE:"):
            notes.append(raw[5:].strip())
        elif raw.startswith("              ") and notes:
            notes.append(raw.strip())
        elif ":" in raw and not raw.startswith(" "):
            label, _sep, value = raw.partition(":")
            out.setdefault(label.strip(), value.strip())
    if notes:
        out["notes"] = " ".join(notes)
    return out


def _action_text(action: str) -> str:
    return ACTIONS.get(action, f"run the step “{action}”")


def _error_words(line: str) -> str:
    for pattern, words in ERRORS:
        if re.search(pattern, line):
            return words
    return "The installer stopped with a message that has no plain-words explanation yet."


def _find(lines, pattern):
    for line in lines:
        match = re.match(pattern, line)
        if match:
            return match
    return None


def explain(log, state=None, plan=None) -> dict:
    """What happened, from the log (and the state report). Returns kind (ok | warn | bad), title, body, findings
    (list of (kind, text)), next (list of advice lines) and technical (the lines the answer rests on)."""
    findings, advice, technical = [], [], []
    runs = parse_runs(log or "")
    report = parse_state(state or "")

    if not runs and not report:
        return {"kind": "warn", "title": "Nothing to read on this stick",
                "body": "This stick has no MiatOff log or state report. It has not been used in the car yet, or it is not the "
                        "stick that was used.",
                "findings": [], "next": ["Put the stick in the car's USB port and follow the prompts, then plug it in here again."],
                "technical": []}

    last = runs[-1]["lines"] if runs else []
    version = runs[-1]["version"] if runs else report.get("MiatOff AA-touch", "?")
    action = None
    chosen = _find(last, r"state (\S+), action (\S+)")
    if chosen:
        action = chosen.group(2)
    errors = [line for line in last if line.startswith("ERROR:")]
    warnings = [line for line in last if line.startswith("WARNING:")]
    done = _find(last, r"done: (\S+), state (\S+);")
    failed = _find(last, r"FAILED \((\S+)\); final state (\S+);") or _find(last, r"FAILED: TouchTune (\S+)")
    # TouchTune requests the restart itself: its success has no "done:" line, only this one.
    touchtune = _find(last, r"TouchTune finished \((\S+), now (\S+)\)")
    restart_failed = [line for line in errors if "SafeReboot" in line]
    technical.extend(errors[:4] + warnings[:3])

    if touchtune and not failed:
        kind, title = "ok", "The last run finished"
        body = (f"The installer managed to {_action_text(touchtune.group(1))}. TouchTune showed its own result and "
                "restarted the unit itself.")
        advice.append("Remove the stick when the unit has restarted, or leave it in if your plan has another step.")
    elif failed or (errors and not done):
        kind, title = "bad", "The last run did not finish"
        what = _action_text(action) if action else "make a change"
        body = f"The installer tried to {what} but stopped."
        if _find(last, r"install failed in state \S+; rolling back to stock"):
            final = re.match(r"FAILED \(\S+\); final state (\S+);", failed.group(0)) if failed else None
            if final and final.group(1) == "stock":
                body += " It rolled the change back to stock."
            else:
                body += (" It tried to roll the change back, but the unit ended in the state "
                         f"“{final.group(1) if final else 'unknown'}”, not stock, so the undo is not complete.")
                advice.append("Run this stick again and choose the remove step to finish the undo.")
        for line in errors[:3]:
            findings.append(("bad", _error_words(line)))
        if not errors:
            findings.append(("bad", "The installer reported a failure without an error line."))
        advice.append("Nothing is left half-done on purpose: every step is checked and the unit still starts. "
                      "If the unit runs normally, you can try the stick again.")
        advice.append("If it fails again, send the two files below (log and state) when you ask for help.")
    elif done:
        kind, title = "ok", "The last run finished"
        body = f"The installer managed to {_action_text(done.group(1))}. The unit was asked to restart."
        more = _find(last, r"plan: next step after the restart: (.*)")
        if restart_failed:
            # The change itself is complete; only the restart request failed.
            kind, title = "warn", "The change finished, but the unit did not restart"
            body = f"The installer managed to {_action_text(done.group(1))}, but the unit did not accept the restart request."
            findings.append(("warn", _error_words(restart_failed[0])))
            advice.append("Switch the car off and on again, then remove the stick.")
        elif more:
            advice.append("Your plan has one more step. Leave the stick in the car while it restarts and the next step runs.")
        else:
            advice.append("Remove the stick when the unit has restarted.")
    elif _find(last, r"cancelled; nothing done"):
        kind, title = "ok", "The last run was cancelled"
        body = "You cancelled in the car, so nothing was changed."
    elif _find(last, r"plan: nothing left to do"):
        kind, title = "ok", "Your plan was already complete"
        body = "Everything in the plan was already done, so nothing was changed."
    elif _find(last, r"plan not finished: (.*)"):
        kind, title = "warn", "Your plan could not be finished"
        reason = _find(last, r"plan not finished: (.*)").group(1)
        body = "The plan has a step that cannot run on this unit, so nothing was changed."
        findings.extend(("warn", part.strip()) for part in reason.split(";") if part.strip())
        advice.append("Choose that tweak as Leave as-is, or make the stick again after checking the unit.")
    elif _find(last, r"(USB removed.*|another run is active.*)"):
        kind, title = "warn", "The run was interrupted"
        removed = _find(last, r"USB removed.*")
        body = ("The stick was taken out before the installer could do its work, so nothing was changed." if removed
                else "Another run was already active, so this one stopped without changing anything.")
        advice.append("Run the stick again and leave it in until the unit restarts.")
    else:
        kind, title = "warn", "The last run stopped before it ended"
        body = ("The log ends without a result. The unit may have restarted, lost power, or the stick was pulled "
                "during the run.")
        advice.append("Run the stick again: it reads the unit's state first and carries on from where it is, "
                      "and it never changes a file it does not recognise.")

    if _find(last, r"stale guard"):
        findings.append(("warn", "An earlier run was cut off; this run took over after it."))
    for line in warnings:
        findings.append(("warn", line[len("WARNING:"):].strip()))

    firmware = report.get("firmware", "")
    mismatch = re.match(r"(\S+) \(wanted (\S+)\)", firmware)
    if mismatch and mismatch.group(1) != mismatch.group(2) and mismatch.group(1) != "unreadable":
        findings.append(("bad", f"The unit reports firmware {mismatch.group(1)}; this kit is made for {mismatch.group(2)}."))
        if kind == "ok":
            kind = "warn"
    overall = report.get("overall", "")
    if overall in STATE_TEXT:
        level, words = STATE_TEXT[overall]
        findings.append((level, words))
        if level == "bad" and kind == "ok":
            kind = "warn"
        if level == "warn" and kind == "ok":
            kind = "warn"
    if report.get("notes"):
        findings.append(("warn", report["notes"]))

    if len(runs) > 1:
        findings.append(("info", f"The log holds {len(runs)} runs; this is about the last one (installer {version})."))
    return {"kind": kind, "title": title, "body": body, "findings": findings, "next": advice, "technical": technical}


def explain_stick(root) -> dict:
    """read_stick() then explain()."""
    files = read_stick(root)
    return explain(files["log"], files["state"], files["plan"])


def format_text(answer: dict) -> str:
    """The answer as plain text, for copying into a message."""
    lines = [answer["title"], "", answer["body"]]
    for _kind, text in answer["findings"]:
        lines.append(f"- {text}")
    if answer["next"]:
        lines += ["", "What to do:"] + [f"- {text}" for text in answer["next"]]
    return "\n".join(lines) + "\n"
