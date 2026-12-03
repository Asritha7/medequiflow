import { defineConfig } from "playwright/test";

export default defineConfig({
  testDir: "./e2e",
  workers: 1, // The API admits one heavy operation at a time.
  retries: 0,
  timeout: 180_000,
  expect: { timeout: 10_000, toHaveScreenshot: { animations: "disabled", maxDiffPixels: 0 } },
  use: {
    baseURL: "http://127.0.0.1:5173",
    channel: "chrome", viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1,
    actionTimeout: 12_000, colorScheme: "light", contextOptions: { reducedMotion: "reduce" }, locale: "en-US", timezoneId: "UTC"
  },
  snapshotPathTemplate: "{testDir}/visual/{platform}/{arg}{ext}"
});
