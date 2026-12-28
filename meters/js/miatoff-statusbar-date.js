/*
 * MiatOff status bar date: the day and month under Mazda's status-bar clock on Mazda Connect 74.00.324
 * (issue #57). The format comes from window.MiatOffStatusDate = { format: "..." }, which the stick builder writes
 * in front of this file.
 *
 * Opera runs every userscript in its userjs folder in every page. In the HMI this one waits for the framework,
 * then wraps StatusBarCtrl (common/controls/StatusBar) when that control registers. Mazda's own updateClock and
 * _updateClock run first and write the time as before; afterwards the clock box (114 x 62 px at the right of the
 * bar) shows that time a little smaller with the date below it. The date comes from the same value the time does
 * (the unit's clock as MMUI sends it), so the two always agree. Where Mazda hides the clock (Android Auto and
 * CarPlay), the date is hidden too.
 *
 * Nothing changes when the format is missing or unknown, or when the control is not as expected; an error while
 * drawing leaves Mazda's clock as Mazda wrote it. No Mazda file is changed. ES5 only (Opera Presto).
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
(function (W) {
    var DAYS = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];
    // Keep in step with FORMATS in tools/status_date.py.
    var FORMATS = { dm: "D/M", wdm: "W D/M", md: "M/D", wmd: "W M/D" };
    var METHODS = ["updateClock", "_updateClock"];
    var CLASS = "MiatOffDate";
    var STYLE_ID = "miatoff-statusbar-date-style";
    // Inside Mazda's .StatusBarCtrlClock box (right 12px, top 1px, 114 x 62, 40px Tipperary, right-aligned).
    var STYLE =
        ".StatusBarCtrlClock." + CLASS + " { line-height: normal; }\n" +
        "." + CLASS + "Time { position: absolute; right: 0; top: 2px; width: 114px; height: 36px; line-height: 36px;" +
        " font-size: 34px; text-align: right; white-space: nowrap; }\n" +
        "." + CLASS + "Day { position: absolute; right: 0; top: 39px; width: 114px; height: 22px; line-height: 22px;" +
        " font-size: 20px; text-align: right; white-space: nowrap; }\n";
    var state = { hooked: false };

    function warn(text) {
        try {
            if (W.log && typeof W.log.error === "function") {
                W.log.error("[miatoff-statusbar-date] " + text);
            }
        } catch (e) {
        }
    }

    function format() {
        var c = W.MiatOffStatusDate;
        return c && typeof c === "object" && typeof c.format === "string" && FORMATS.hasOwnProperty(c.format) ?
            c.format : null;
    }

    function two(n) {
        return n > 9 ? String(n) : "0" + n;
    }

    // The date text for a time (a Date or milliseconds since 1970), or "" when the time is unreadable, as Mazda's
    // clock treats it (NaN, negative or the Unix epoch).
    function text(time, key) {
        var d, pattern = FORMATS[key], out = "", i, ch;
        if (!pattern) {
            return "";
        }
        if (typeof time === "number") {
            d = new Date(time);
        } else if (time instanceof Date) {
            d = time;
        } else {
            return "";
        }
        if (isNaN(d.getTime()) || d.getTime() <= 0) {
            return "";
        }
        for (i = 0; i < pattern.length; i++) {
            ch = pattern.charAt(i);
            out += ch === "W" ? DAYS[d.getDay()] : ch === "D" ? two(d.getDate()) : ch === "M" ? two(d.getMonth() + 1) : ch;
        }
        return out;
    }

    function addStyle() {
        var doc = W.document, el, head;
        if (!doc || doc.getElementById(STYLE_ID)) {
            return;
        }
        el = doc.createElement("style");
        el.id = STYLE_ID;
        el.type = "text/css";
        el.appendChild(doc.createTextNode(STYLE));
        head = doc.getElementsByTagName("head")[0] || doc.body || doc.documentElement;
        head.appendChild(el);
    }

    function line(doc, name, value) {
        var el = doc.createElement("div");
        el.className = CLASS + name;
        el.appendChild(doc.createTextNode(value));
        return el;
    }

    function plain(clock) {
        clock.className = clock.className.replace(new RegExp("(^|\\s)" + CLASS + "(?=\\s|$)", "g"), "");
    }

    // After Mazda wrote the time: the time and the date as two lines in the clock box, or Mazda's clock alone.
    function draw(ctrl, time) {
        var clock = ctrl.clock, doc = W.document, shown, date, key = format();
        if (!clock || !doc || !key) {
            return;
        }
        shown = clock.textContent;
        date = shown ? text(time, key) : "";
        if (!date) {
            plain(clock);
            return;
        }
        addStyle();
        while (clock.firstChild) {
            clock.removeChild(clock.firstChild);
        }
        clock.appendChild(line(doc, "Time", shown));
        clock.appendChild(line(doc, "Day", date));
        if ((" " + clock.className + " ").indexOf(" " + CLASS + " ") < 0) {
            clock.className += " " + CLASS;
        }
    }

    function patch(Ctrl) {
        var P = Ctrl && Ctrl.prototype, original = {}, i;
        if (!P || P.miatoffDate) {
            return false;
        }
        for (i = 0; i < METHODS.length; i++) {
            if (typeof P[METHODS[i]] !== "function") {
                warn("StatusBarCtrl." + METHODS[i] + " is missing; Mazda's clock stays");
                return false;
            }
            original[METHODS[i]] = P[METHODS[i]];
        }
        P.miatoffDate = true;
        P.updateClock = function (currentTime) {
            var result = original.updateClock.apply(this, arguments);
            try {
                draw(this, currentTime);
            } catch (e) {
                warn("updateClock: " + e);
            }
            return result;
        };
        P._updateClock = function () {
            var result = original._updateClock.apply(this, arguments);
            try {
                draw(this, new Date());
            } catch (e) {
                warn("_updateClock: " + e);
            }
            return result;
        };
        return true;
    }

    // A status bar made before the hook: draw it now from the time MMUI last sent, if there is one.
    function redraw() {
        var common = W.framework && W.framework.common, bar = common && common.statusBar, time;
        if (!bar || !bar.clock || typeof common.getCurrentTime !== "function") {
            return;
        }
        time = common.getCurrentTime();
        if (typeof time === "number" && time > 0) {
            draw(bar, time);
        }
    }

    function tryPatch() {
        try {
            return patch(W.StatusBarCtrl);
        } catch (e) {
            warn("patch: " + e);
            return false;
        }
    }
    function tryRedraw() {
        try {
            redraw();
        } catch (e) {
            warn("redraw: " + e);
        }
    }

    function tryHook() {
        var fw = W.framework, orig;
        try {
            if (state.hooked || !fw || typeof fw.registerCtrlLoaded !== "function") {
                return;
            }
            state.hooked = true;
            if (!format()) {
                return;
            }
            orig = fw.registerCtrlLoaded;
            // Patched before the framework hears of the control, so a status bar it makes then has the date from
            // its first clock update.
            fw.registerCtrlLoaded = function (name) {
                var patched = name === "StatusBarCtrl" && tryPatch(), result = orig.apply(this, arguments);
                if (patched) {
                    tryRedraw();
                }
                return result;
            };
            if (typeof W.StatusBarCtrl === "function" && tryPatch()) {
                tryRedraw();
            }
        } catch (e) {
            warn("hook: " + e);
        }
    }

    W.MiatOffStatusDateRuntime = { hook: tryHook, text: text };
    if (W.opera && typeof W.opera.addEventListener === "function") {
        W.opera.addEventListener("AfterEvent.load", tryHook, false);
    }
    tryHook();
})(typeof window !== "undefined" ? window : this);
