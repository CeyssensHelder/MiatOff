// SPDX-License-Identifier: GPL-3.0-or-later
// Where the car's clock instrument gets its time: Mazda's status-bar time (framework.common.getCurrentTime() of the
// HMI around the page), with the browser's clock for the seconds in between and as fallback.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const read = (name) => readFileSync(new URL(`../../js/${name}`, import.meta.url), "utf8");
const SECOND = 1000, MINUTE = 60 * SECOND, HOUR = 60 * MINUTE;
const T0 = new Date(2026, 11, 19, 10, 8, 0).getTime();

// The Meters page with a browser clock that the test sets; `parent` is the HMI window around it.
function car(parent) {
  const clock = { own: T0 };
  class FakeDate extends Date {
    constructor(...args) { super(...(args.length ? args : [clock.own])); }
    static now() { return clock.own; }
  }
  const window = {}, document = { createElement: () => ({ getContext: () => ({}) }) };
  window.parent = parent === undefined ? window : parent;
  window.MeterCustomPages = [{ name: "T", style: {}, vehicle: {}, background: { kind: "solid" },
    widgets: [{ type: "clock", variant: "modern", x: 20, y: 20, w: 300, h: 140, size: 60 }] }];
  window.MeterCustomImages = {};
  const context = vm.createContext({ window, document, Date: FakeDate, Image: function () {} });
  vm.runInContext(read("units.js"), context);
  vm.runInContext(read("custom.js"), context);
  const [page] = window.MeterSets.custom({ v: {}, felt: true, dyno: { live: {} }, sess: { start: 1, laps: 0 }, gear: () => null });
  return { wall(own) { clock.own = own; return page.state(own).wall; } };
}
function hmi(sent = 0) {
  const w = { sent, framework: { common: { getCurrentTime: () => w.sent } } };
  return w;
}

test("the clock shows Mazda's time, not the browser's", () => {
  const w = hmi(T0 + 2 * HOUR), c = car(w);
  assert.equal(c.wall(T0), T0 + 2 * HOUR);
  assert.equal(c.wall(T0 + 5 * SECOND), T0 + 2 * HOUR + 5 * SECOND, "the seconds run on between messages");
});

test("opened between two messages: right seconds at once for equal clocks and whole-hour differences", () => {
  for (const diff of [0, HOUR, -HOUR, 5.5 * HOUR]) {
    const c = car(hmi(T0 + diff));
    assert.equal(c.wall(T0 + 40 * SECOND), T0 + diff + 40 * SECOND, String(diff));
  }
});

test("a clock set by hand: the status bar's minute at once, exact from the next message", () => {
  const diff = 7 * MINUTE + 20 * SECOND, w = hmi(T0 + diff), c = car(w);
  assert.equal(c.wall(T0 + 40 * SECOND), T0 + diff);
  c.wall(T0 + MINUTE - 50);
  w.sent = T0 + diff + MINUTE;
  assert.equal(c.wall(T0 + MINUTE), T0 + diff + MINUTE);
  assert.equal(c.wall(T0 + MINUTE + 30 * SECOND), T0 + diff + MINUTE + 30 * SECOND);
});

test("the driver changes the clock while the page is open", () => {
  const w = hmi(T0), c = car(w);
  assert.equal(c.wall(T0), T0);
  c.wall(T0 + 10 * SECOND - 50);
  w.sent = T0 - 3 * HOUR - 4 * MINUTE;
  assert.equal(c.wall(T0 + 10 * SECOND), T0 - 3 * HOUR - 4 * MINUTE);
});

test("without a time from Mazda the browser's clock is used", () => {
  const unreachable = { get framework() { throw new Error("SecurityError"); } };
  for (const [name, parent] of [["no HMI", undefined], ["nothing sent yet", hmi(0)], ["not a number", hmi(NaN)],
    ["no getCurrentTime", { framework: { common: {} } }], ["unreachable parent", unreachable]])
    assert.equal(car(parent).wall(T0 + 3 * SECOND), T0 + 3 * SECOND, name);
  const w = hmi(0), c = car(w);
  assert.equal(c.wall(T0), T0);
  w.sent = T0 + 2 * HOUR;
  assert.equal(c.wall(T0 + SECOND), T0 + 2 * HOUR + SECOND, "Mazda's time as soon as it arrives");
});
