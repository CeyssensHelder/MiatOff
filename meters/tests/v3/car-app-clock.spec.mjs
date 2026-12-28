// SPDX-License-Identifier: GPL-3.0-or-later
// The clock on a custom page in the real Meters page, inside an iframe of a stand-in HMI whose time differs from the
// browser's: it must show the HMI's time, as Mazda's status bar does. Chromium only; not a test on the car.
import { test, expect } from "@playwright/test";
import { serveMeters } from "./car-fixture.mjs";

const PAGES = [{ name: "CLOCK", style: {}, vehicle: {}, background: { kind: "solid" },
  widgets: [{ type: "clock", variant: "modern", x: 40, y: 40, w: 500, h: 250, size: 90, clockDate: "both" }] }];
let served;
test.beforeAll(async () => {
  served = await serveMeters({
    "/js/custom-pages.js": `window.MeterCustomPages = ${JSON.stringify(PAGES)}; window.MeterCustomImages = {};`,
    "/hmi.html": `<!doctype html><body style="margin:0"><script>
        var sent = 0, framework = { common: { getCurrentTime: function () { return sent; } } };
      </script><iframe src="about:blank" style="border:0;width:800px;height:480px"></iframe>`,
  });
});
test.afterAll(() => served?.close());

test("the clock follows the head unit's time and date", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.setViewportSize({ width: 800, height: 480 });
  // Every text the page draws, newest last.
  await page.addInitScript(() => {
    const draw = CanvasRenderingContext2D.prototype.fillText;
    window.drawn = [];
    CanvasRenderingContext2D.prototype.fillText = function (text) { window.drawn.push(String(text)); return draw.apply(this, arguments); };
  });
  await page.goto(served.url + "/hmi.html");
  await page.evaluate(() => {
    window.sent = new Date(2026, 10, 30, 21, 37).getTime();
    document.querySelector("iframe").src = "/index.html?src=sim&set=custom";
  });
  const frame = () => page.frames().find((f) => f.url().includes("/index.html"));
  await expect.poll(() => frame()?.evaluate(() => document.querySelector("#stage")?.className)).toBe("set-custom");
  const last = (pattern) => frame().evaluate((p) => window.drawn.filter((t) => new RegExp(p).test(t)).pop(), pattern);
  await expect.poll(() => last("^\\d\\d:\\d\\d$")).toBe("21:37");
  await expect.poll(() => last("^[A-Z]{3} \\d\\d/\\d\\d$")).toBe("MON 30/11");
  await page.evaluate(() => { window.sent = new Date(2026, 11, 1, 6, 5).getTime(); }); // the next message, or a changed clock
  await expect.poll(() => last("^\\d\\d:\\d\\d$")).toBe("06:05");
  await expect.poll(() => last("^[A-Z]{3} \\d\\d/\\d\\d$")).toBe("TUE 01/12");
  expect(errors).toEqual([]);
});
