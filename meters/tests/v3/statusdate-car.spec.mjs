// SPDX-License-Identifier: GPL-3.0-or-later
// The car's status bar date script (meters/js/miatoff-statusbar-date.js) in Chromium, against a fake HMI with the
// shapes of Mazda Connect 74.00.324. The status bar is a stand-in written for this test: nothing here is Mazda's
// code, and the spec never reads a dump.
import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";

const SCRIPT = readFileSync(new URL("../../js/miatoff-statusbar-date.js", import.meta.url), "utf8");

// Mon 30 Nov 2026, 09:05 local time.
const MONDAY = "new Date(2026, 10, 30, 9, 5).getTime()";

// A fake framework: what the status bar asks of it, and Common's way of feeding it the time (updateSbClock).
const FAKE_HMI = `
window.log = { error: (t) => (window.lastError = t), warn() {}, info() {}, debug() {}, addSrcFile() {} };
window.utility = { toType: (v) => Object.prototype.toString.call(v).slice(8, -1).toLowerCase() };
window.framework = {
  ctxt: "HomeScreen",
  registerCtrlLoaded(name) { (window.registered = window.registered || []).push(name); },
  instantiateControl() { return { cleanUp() {}, setEnabled() {} }; },
  localize: { getTimeFormat: () => "24hrs", getLocStr: (app, id) => id },
  getCurrentApp: () => "system",
  getCurrCtxtId() { return this.ctxt; },
  common: {
    _cachedTime: 0,
    statusBar: null,
    getCurrentTime() { return this._cachedTime; },
    addControls() {
      if (this.statusBar) { this.statusBar._refresh(); return; }
      this.statusBar = new window.StatusBarCtrl("common", document.body, "StatusBar", {});
    },
    updateSbClock(ms) { this._cachedTime = ms; this.statusBar.updateClock(ms); },
  },
};
`;
// A stand-in with the control's clock box, constructor order and clock methods (not Mazda's code).
const STAND_IN = {
  css: `.StatusBarCtrl { position: absolute; left: 0; top: 0; width: 800px; height: 64px; color: white; background: #222; }
.StatusBarCtrlClock { position: absolute; right: 12px; top: 1px; height: 62px; width: 114px; line-height: 62px;
  font-size: 40px; text-align: right; }`,
  js: `
window.StatusBarCtrl = function (uiaId, parentDiv, controlId, properties) {
  this.divElt = document.createElement("div"); this.divElt.className = "StatusBarCtrl";
  this.clock = document.createElement("div"); this.clock.className = "StatusBarCtrlClock";
  this._updateClock(); this.clockIntId = setInterval(this._updateClock.bind(this), 60000);
  this.divElt.appendChild(this.clock); parentDiv.appendChild(this.divElt);
};
window.StatusBarCtrl.prototype._show = function (d) {
  var h = d.getHours(), m = d.getMinutes(), t = (h > 9 ? h : "0" + h) + ":" + (m > 9 ? m : "0" + m);
  var c = framework.getCurrCtxtId();
  this.clock.innerText = c === "AndroidAutoUI" || c === "CarPlayUI" ? "" : t;
};
window.StatusBarCtrl.prototype._updateClock = function () { this._show(new Date()); };
window.StatusBarCtrl.prototype.updateClock = function (t) { clearInterval(this.clockIntId); this._show(new Date(t)); };
window.StatusBarCtrl.prototype._refresh = function () { this.updateClock(framework.common.getCurrentTime()); };
framework.registerCtrlLoaded("StatusBarCtrl");
`,
};

async function open(page, { format = "wdm", order = "script first" } = {}) {
  await page.goto("about:blank"); // a fresh window: nothing left from an earlier open
  await page.setViewportSize({ width: 800, height: 480 });
  await page.setContent(`<!doctype html><html><head><style>${STAND_IN.css}</style></head><body style="margin:0;background:#000"></body></html>`);
  await page.addScriptTag({ content: FAKE_HMI });
  if (format) await page.evaluate((f) => (window.MiatOffStatusDate = { format: f }), format);
  if (order === "script first") {
    await page.addScriptTag({ content: SCRIPT });
    await page.addScriptTag({ content: STAND_IN.js });
    await page.evaluate(() => framework.common.addControls());
  } else {
    // The status bar exists and MMUI has sent the time before the userscript runs.
    await page.addScriptTag({ content: STAND_IN.js });
    await page.evaluate(`framework.common.addControls(); framework.common.updateSbClock(${MONDAY});`);
    await page.addScriptTag({ content: SCRIPT });
  }
}

const clock = (page) =>
  page.evaluate(() => {
    const c = framework.common.statusBar.clock;
    const box = (el) => { const r = el.getBoundingClientRect(); return { left: r.left, right: r.right, top: r.top, bottom: r.bottom }; };
    const t = c.querySelector(".MiatOffDateTime"), d = c.querySelector(".MiatOffDateDay");
    return {
      text: c.textContent, classes: c.className, children: c.children.length,
      time: t && t.textContent, date: d && d.textContent,
      box: box(c), timeBox: t && box(t), dateBox: d && box(d), error: window.lastError || null,
    };
  });

test("the date sits under the time, inside Mazda's clock box", async ({ page }) => {
  await open(page);
  await page.evaluate(`framework.common.updateSbClock(${MONDAY})`);
  const c = await clock(page);
  expect(c.error).toBeNull();
  expect([c.time, c.date, c.children]).toEqual(["09:05", "Mo 30/11", 2]);
  expect(c.classes).toContain("MiatOffDate");
  for (const b of [c.timeBox, c.dateBox]) {
    expect(b.left).toBeGreaterThanOrEqual(c.box.left - 0.5);
    expect(b.right).toBeLessThanOrEqual(c.box.right + 0.5);
    expect(b.top).toBeGreaterThanOrEqual(c.box.top - 0.5);
    expect(b.bottom).toBeLessThanOrEqual(c.box.bottom + 0.5);
  }
  expect(c.dateBox.top).toBeGreaterThanOrEqual(c.timeBox.bottom - 0.5);
  expect(c.box.bottom).toBeLessThanOrEqual(64);
});

test("every clock update redraws once: no doubled lines, the new day", async ({ page }) => {
  await open(page, { format: "dm" });
  await page.evaluate(`framework.common.updateSbClock(${MONDAY})`);
  await page.evaluate(() => framework.common.addControls()); // a language change refreshes the bar
  await page.evaluate(() => framework.common.updateSbClock(new Date(2026, 11, 1, 0, 0)));
  const c = await clock(page);
  expect([c.time, c.date, c.children]).toEqual(["00:00", "01/12", 2]);
});

test("a status bar made before the script gets the date at once", async ({ page }) => {
  await open(page, { order: "bar first" });
  const c = await clock(page);
  expect([c.time, c.date]).toEqual(["09:05", "Mo 30/11"]);
});

test("where Mazda hides the clock (Android Auto), the date is hidden too", async ({ page }) => {
  await open(page);
  await page.evaluate(`framework.common.updateSbClock(${MONDAY})`);
  await page.evaluate(() => (framework.ctxt = "AndroidAutoUI"));
  await page.evaluate(`framework.common.updateSbClock(${MONDAY})`);
  let c = await clock(page);
  expect([c.text, c.children]).toEqual(["", 0]);
  expect(c.classes).not.toContain("MiatOffDate");
  await page.evaluate(() => (framework.ctxt = "HomeScreen"));
  await page.evaluate(`framework.common.updateSbClock(${MONDAY})`);
  c = await clock(page);
  expect([c.time, c.date]).toEqual(["09:05", "Mo 30/11"]);
});

test("without a format (or an unknown one) Mazda's clock is left alone", async ({ page }) => {
  for (const format of [null, "yyyy"]) {
    await open(page, { format });
    await page.evaluate(`framework.common.updateSbClock(${MONDAY})`);
    const c = await clock(page);
    expect([c.text, c.children, c.classes]).toEqual(["09:05", 0, "StatusBarCtrlClock"]);
  }
});
