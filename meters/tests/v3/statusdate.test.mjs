// SPDX-License-Identifier: GPL-3.0-or-later
// The status bar date's text (meters/js/miatoff-statusbar-date.js), outside a browser: every format, zero padding,
// the weekday, and the times Mazda's clock treats as unreadable. The drawing is checked in Chromium by
// statusdate-car.spec.mjs.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../../js/miatoff-statusbar-date.js", import.meta.url), "utf8");

function runtime(extra = {}) {
  const window = { ...extra };
  vm.runInNewContext(source, { window, Date, String, isNaN, RegExp });
  return window;
}

test("every format, with the weekday and two-digit day and month", () => {
  const { text } = runtime().MiatOffStatusDateRuntime;
  const monday = new Date(2026, 10, 30, 9, 5).getTime();
  assert.equal(text(monday, "dm"), "30/11");
  assert.equal(text(monday, "wdm"), "Mo 30/11");
  assert.equal(text(monday, "md"), "11/30");
  assert.equal(text(monday, "wmd"), "Mo 11/30");
  const sunday = new Date(2027, 0, 3, 23, 59);
  assert.equal(text(sunday, "wdm"), "Su 03/01");
  assert.equal(text(sunday.getTime(), "md"), "01/03");
});

test("no date for an unknown format or a time Mazda's clock cannot read", () => {
  const { text } = runtime().MiatOffStatusDateRuntime;
  const t = new Date(2026, 10, 30).getTime();
  assert.equal(text(t, "yyyy"), "");
  assert.equal(text(t, undefined), "");
  for (const bad of [0, -5, NaN, "1764460800000", null, undefined, new Date(NaN)]) assert.equal(text(bad, "dm"), "");
});

test("without the framework nothing is hooked; a format alone changes nothing", () => {
  const w = runtime({ MiatOffStatusDate: { format: "dm" } });
  assert.equal(typeof w.MiatOffStatusDateRuntime.hook, "function");
  assert.equal(w.framework, undefined);
});
