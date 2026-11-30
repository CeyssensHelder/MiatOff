// Every browser spec that needs the Designer server, run against its own loopback server and temporary library.
// visual.spec.mjs and the ui-*.png baselines of studio-ui.spec.mjs compare platform-dependent pixels and stay local.
import { defineConfig } from "@playwright/test";
import defaults from "./playwright.config.mjs";

process.env.METERS_DESIGNER_URL = "http://127.0.0.1:8898";
export default defineConfig({
  ...defaults,
  testMatch: ["builder.spec.mjs", "editor.spec.mjs", "custom-pages.spec.mjs", "first-run.spec.mjs", "studio-ui.spec.mjs"],
  webServer: {
    command: "node home-server.mjs",
    url: process.env.METERS_DESIGNER_URL + "/designer/index.html",
    reuseExistingServer: false,
    timeout: 30000,
  },
});
