// The car keeps the session peaks every frame, also while another set or the menu is on screen, and clears them with the
// session. The custom set is built the way app.js builds it (against a stand-in for the app), ticked with readings
// and drawn: a peak that was reached while the page was not shown must still be marked when it comes back.
import { test, expect } from "@playwright/test";
import { carPages, serveMeters, matrixProjects } from "./car-fixture.mjs";

const PAGE = `<!doctype html><meta charset="utf-8"><body style="margin:0;background:#000"></body>`;
let served, data;
test.beforeAll(async () => {
  const projects = matrixProjects();
  const names = projects.map((p) => p.themes[0].pages[0].name);
  const one = projects[names.indexOf("radial arc peak rpm")];
  data = await carPages([one]);
  served = await serveMeters({ "/peak.html": PAGE });
});
test.afterAll(async () => {
  await served?.close();
});

test("peaks reached while the custom set is not drawn are marked, and a new session clears them", async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.goto(served.url + "/peak.html");
  await page.addScriptTag({ content: data.script });
  await page.addScriptTag({ url: "/js/units.js" });
  await page.addScriptTag({ url: "/js/custom.js" });
  const result = await page.evaluate(() => {
    const make = (rpmSequence) => {
      const A = {
        v: { rpm: 0, speed: 0 },
        sess: { start: 1, lap() {}, stop() {}, maxSpeed: 0, maxRpm: 0, laps: 0, lapStart: 0, last: null, best: null, delta: null },
        dyno: { live: {} },
        gear: () => 3,
        felt: true,
        fmtLap: () => "",
        fmtDelta: () => "",
      };
      const set = window.MeterSets.custom(A);
      rpmSequence.forEach((rpm, i) => {
        A.v.rpm = rpm;
        set.tick(1000 + i * 200); // only the tick runs: no page is drawn
      });
      return { A, set };
    };
    const draw = ({ set }) => {
      const canvas = document.createElement("canvas");
      canvas.width = 800;
      canvas.height = 480;
      const c = canvas.getContext("2d", { willReadFrequently: true });
      set[0].draw(c, 5000);
      return c.getImageData(0, 0, 800, 480).data;
    };
    const differs = (a, b) => {
      let n = 0;
      for (let k = 0; k < a.length; k += 4) if (Math.abs(a[k] - b[k]) + Math.abs(a[k + 1] - b[k + 1]) + Math.abs(a[k + 2] - b[k + 2]) > 60) n++;
      return n;
    };
    const away = make([1000, 7000, 2000]), plain = make([1000, 2000]), same = make([1000, 7000, 2000]);
    const withAway = draw(away), without = draw(plain), again = draw(same);
    // A new session (the app's reset) clears the peak.
    const reset = make([1000, 7000, 2000]);
    reset.A.sess.start = 2;
    reset.set.tick(9000);
    return { marked: differs(withAway, without), repeat: differs(withAway, again), cleared: differs(draw(reset), without) };
  });
  expect(result.marked).toBeGreaterThan(20); // the 7000 rpm peak is there although the page was not drawn at the time
  expect(result.repeat).toBe(0);
  expect(result.cleared).toBeLessThan(10); // after the reset the marker follows the current 2000 rpm again
  expect(errors).toEqual([]);
});
