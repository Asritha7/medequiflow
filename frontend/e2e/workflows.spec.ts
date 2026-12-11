import { expect, test, type Page, type Response } from "playwright/test";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import * as wire from "../src/api/types";
import { checkContrast, visualMatrix } from "./appearance";

function button(page: Page, name: string) { return page.getByRole("button", { name, exact: true }); }
async function compute(page: Page, path: string, action: string) {
  const [response] = await Promise.all([page.waitForResponse(r => r.url().endsWith("/api/" + path) && r.request().method() === "POST"), button(page, action).click()]);
  expect(response.status(), response.ok() ? "" : (await response.text()).slice(0, 400)).toBe(200);
  return response;
}
async function selectProfile(page: Page, profile: string) {
  const select = page.getByRole("combobox", { name: "Synthetic profile", exact: true });
  const option = select.getByRole("option", { name: new RegExp("^" + profile + " ·") });
  await select.selectOption({ label: await option.innerText() });
}
async function downloaded(page: Page, response: Response, ref: wire.PlanRef, format: "json" | "summary") {
  expect(response.request().postDataJSON()).toEqual({ plan_ref: ref, format });
  const link = page.getByRole("link", { name: format === "json" ? /^Download JSON/ : /^Download text/ });
  const [file] = await Promise.all([page.waitForEvent("download"), link.click()]);
  const bytes = await readFile((await file.path())!);
  expect(file.suggestedFilename()).toBe([ref.profile, ref.revision, ref.decision_digest, "full-suite"].join("_") + (format === "json" ? ".json" : ".txt"));
  expect(bytes.equals(await response.body())).toBe(true);
  if (format === "json") {
    const packet = wire.EvidenceEnvelope(JSON.parse(bytes.toString()));
    const text = bytes.toString();
    const digest = createHash("sha256").update(text.slice(text.indexOf(',"payload":') + 11, text.lastIndexOf(',"summary":'))).digest("hex");
    expect(digest).toBe(packet.content_digest);
    expect(digest).toBe("69928c5df9cb0ba032a527337a5350ccebbfe32a94a443e0d977f1d358f3c316");
    expect(createHash("sha256").update(bytes).digest("hex")).toBe("630da3a939591fdee4b30c1684df1f1424f799e5506da84705eded0b624d85de");
    await expect(page.locator(".delivered")).toContainText(digest);
    console.log("Signature canonical payload", digest);
  } else {
    expect(bytes.length).toBe(ref.profile === "signature" ? 1433 : 1453);
    await expect(page.locator(".report-summary")).toHaveText(bytes.toString());
  }
}

for (const profile of ["signature", "development"] as const) {
  test(profile + " · five-screen judge journey", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", e => errors.push(e.message));
    const heavy: string[] = [];
    page.on("request", r => { if (r.method() === "POST") heavy.push(new URL(r.url()).pathname); });
    await page.goto("/");
    await selectProfile(page, profile);
    const signature = profile === "signature";
    await page.getByRole("combobox", { name: "Facility", exact: true }).selectOption("F03");
    await page.getByRole("combobox", { name: "Medicine", exact: true }).selectOption("S01");
    const lot = page.locator("tbody tr").first();
    await expect(lot).toContainText("F03-S01");
    await lot.locator("summary").click();
    await expect(lot).toContainText("tablet");
    if (signature) await visualMatrix(page, "command-centre");
    await lot.getByRole("link", { name: "Open Shortage Radar" }).click();
    if (signature) {
      await expect(page.getByRole("heading", { name: "Signature uses authored demand" })).toBeVisible();
      await page.getByRole("link", { name: "Open Continuity Planner →", exact: true }).click();
    } else {
      await expect(page.getByRole("combobox", { name: "Facility", exact: true })).toHaveValue("F03");
      const response = await compute(page, "forecast", "Run forecast");
      const forecast = wire.ForecastResult(await response.json());
      await page.getByText("Daily forecast and inventory table", { exact: true }).click();
      const days = page.locator(".radar-scroll tbody tr");
      await expect(days).toHaveCount(forecast.projections.flatMap(p => p.days).length);
      expect(await days.allTextContents()).toEqual(forecast.projections.flatMap(p => p.days.map(d => [d.day, d.demand, d.unmet, d.closing, d.closing_usable, d.reserve_shortfall].join(""))));
      await visualMatrix(page, "shortage-radar");
      await page.getByRole("link", { name: /Open Continuity Planner for F03/ }).click();
      await page.getByText("Opening stock and route envelope", { exact: true }).click();
      await expect(page.getByRole("combobox", { name: "Opening facility", exact: true })).toHaveValue("F03");
      await page.getByRole("combobox", { name: "Envelope destination", exact: true }).selectOption("F01");
      const envelope = wire.ForecastResult(await (await compute(page, "forecast", "Assess route envelope")).json()).envelope!;
      await expect(page.locator(".maximum")).toContainText(String(envelope.maximum_units) + " tablet");
    }
    const solve = await compute(page, "optimize", "Generate candidate");
    const plan = wire.PlanResult(await solve.json()), ref = plan.plan_ref!;
    expect(ref).toBeTruthy(); expect(solve.request().postDataJSON()).toEqual({ profile, revision: ref.revision });
    await expect(page.locator(".assessed")).toHaveCount(0);
    let deliver!: () => void;
    if (signature) {
      const gate = new Promise<void>(resolve => { deliver = resolve; });
      await page.route("**/api/validate", async route => {
        const response = await route.fetch();
        await gate;
        await route.fulfill({ response });
      }, { times: 1 });
    }
    const verification = compute(page, "validate", "Check this decision");
    if (signature) {
      try {
        await expect(button(page, "Cancel")).toBeVisible();
        await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
        await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
        await expect(page.getByText("Decision reference · " + ref.decision_digest.slice(0, 12))).toBeVisible();
        await expect(button(page, "Check this decision")).toBeDisabled();
      } finally { deliver(); }
    }
    const check = await verification;
    expect(check.request().postDataJSON()).toEqual({ plan_ref: ref });
    const required = wire.ValidationResult(await check.json()).required;
    expect(required.status).toBe("passed_modeled_checks");
    const caseId = signature ? "delayed" : "stress";
    await page.getByRole("combobox", { name: "Required case", exact: true }).selectOption(caseId);
    const pair = required.daily.filter(d => d.case === caseId && d.baseline.sku === "S01");
    for (const [i, arm] of (["baseline", "candidate"] as const).entries())
      await expect(page.locator(".assessed .case-grid strong").nth(i)).toContainText(String(pair.reduce((n, d) => n + d[arm].unmet, 0)) + " ");
    for (const donor of [...new Set(plan.allocations.filter(a => a.sku === "S01").map(a => a.source))]) {
      await page.getByRole("combobox", { name: "Donor facility", exact: true }).selectOption(donor);
      const ledger = page.locator("table").filter({ has: page.locator("caption", { hasText: "Transfer-induced donor shortfalls in tablets" }) });
      expect(await ledger.locator("tbody tr").allTextContents()).toEqual(pair.filter(d => d.baseline.facility === donor).map(d => [d.baseline.day, d.incremental_unmet, d.incremental_reserve].join("")));
    }
    if (signature) await visualMatrix(page, "continuity-planner");
    await page.getByRole("link", { name: /Examine residual risk/ }).click();
    const scenario = signature ? "closed" : "receipt";
    await page.getByRole("combobox", { name: "Exploratory scenario", exact: true }).selectOption(scenario);
    const single = await compute(page, "simulate", "Run simulation");
    expect(single.request().postDataJSON()).toEqual({ plan_ref: ref, challenge_id: scenario });
    const first = wire.SimulationResult(await single.json()).exploratory[0];
    await expect(page.locator(".lab-case .badge")).toHaveText(new RegExp(first.status));
    if (signature) {
      await expect(page.locator(".lab-case")).toContainText(first.blocked[0].allocation.batch);
      await expect(page.locator(".lab-case .case-grid strong").nth(1)).toHaveText("Unavailable");
      await page.getByRole("combobox", { name: "Exploratory scenario", exact: true }).selectOption("");
      const suite = await compute(page, "simulate", "Run simulation");
      expect(suite.request().postDataJSON()).toEqual({ plan_ref: ref });
      const risk = wire.SimulationResult(await suite.json()).exploratory.find(c => c.id === "combined")!;
      await expect(page.locator(".lab-case .case-grid strong")).toHaveText([String(risk.baseline_unmet_units), String(risk.candidate_unmet_units)]);
      await visualMatrix(page, "scenario-laboratory");
    }
    await page.getByRole("link", { name: /Open Impact & Evidence for this scope/ }).click();
    await expect(page.getByRole("combobox", { name: "Report scope", exact: true })).toHaveValue(signature ? "" : "receipt");
    await page.getByRole("combobox", { name: "Report scope", exact: true }).selectOption("");
    await expect(page.locator(".benchmarks")).toContainText("Held-out");
    await expect(page.locator(".impact .planner-hero")).toContainText("Pending · simulated");
    const summary = await compute(page, "reports", "Prepare numerical summary");
    await downloaded(page, summary, ref, "summary");
    if (signature) {
      const json = await compute(page, "reports", "Prepare canonical JSON");
      await downloaded(page, json, ref, "json");
      await visualMatrix(page, "impact-evidence");
    } else {
      const [limit] = await Promise.all([page.waitForResponse(r => r.url().endsWith("/reports")), button(page, "Prepare canonical JSON").click()]);
      expect(limit.request().postDataJSON()).toEqual({ plan_ref: ref, format: "json" });
      expect(limit.status()).toBe(500); expect((await limit.json()).error.code).toBe("output_limit");
      await expect(page.getByRole("link", { name: /Download text/ })).toBeVisible();
    }
    console.log(profile, ref.revision, ref.decision_digest, "summary bytes", (await summary.body()).length);
    expect(heavy.filter(p => p === "/api/optimize")).toHaveLength(1);
    await selectProfile(page, signature ? "development" : "signature");
    await expect(page.locator("a[download],.export-panel,.impact-arms")).toHaveCount(0);
    await page.goBack(); await expect(page.getByText("Fixed decision needed")).toBeVisible();
    await page.goForward(); await page.reload(); await expect(page.locator(".benchmarks")).toBeVisible();
    await expect(page.locator(".export-panel")).toHaveCount(0);
    expect(errors).toEqual([]);
  });
}

test("backend discovery failure, keyboard recovery and persistent deep links", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 900 });
  await page.route("**/api/scenarios", route => route.abort("connectionrefused"), { times: 1 });
  await page.goto("/#/shortage-radar");
  await expect(page.getByRole("alert")).toContainText("Connection failed");
  const skip = page.getByRole("link", { name: "Skip to content" });
  await expect(skip).toHaveCSS("clip-path", "inset(50%)");
  await page.keyboard.press("Tab"); await expect(skip).toBeFocused();
  await expect(skip).toHaveCSS("clip-path", "none");
  await page.keyboard.press("Enter"); await expect(page.locator("h1")).toBeFocused();
  await page.keyboard.press("Shift+Tab"); await expect(page.getByRole("combobox", { name: "Theme" })).toBeFocused();
  await page.keyboard.press("d"); await page.keyboard.press("i"); await page.keyboard.press("Enter");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dim");
  await page.keyboard.press("Shift+Tab"); await expect(button(page, "Retry")).toBeFocused();
  await page.keyboard.press("Enter"); await expect(page.locator(".signature-radar")).toBeVisible();
  await page.reload(); await expect(page.locator("html")).toHaveAttribute("data-theme", "dim");
  await page.keyboard.press("Tab"); await page.keyboard.press("Tab");
  await expect(button(page, "Menu")).toBeFocused(); await page.keyboard.press("Enter"); await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Command Centre", exact: true })).toBeFocused();
  await page.keyboard.press("Enter"); await expect(page.locator("h1")).toBeFocused();
  await expect(page.locator("tbody tr").first()).toBeVisible();
  await expect(button(page, "Menu")).toHaveAttribute("aria-expanded", "false");
  await page.goBack(); await expect(page.locator(".signature-radar")).toBeVisible();
  await expect(page.locator("h1")).toBeFocused();
});

test("late actual forecast, System changes, cancellation and a fresh retry", async ({ page, context }) => {
  // Hold an actual response after delivery; intentionally let it return after cancellation.
  await page.addInitScript(() => {
    const original = window.fetch.bind(window);
    let hold = true;
    window.addEventListener("hold-forecast", () => { hold = true; });
    window.fetch = async (input, init) => {
      const response = await original(input, init);
      if (String(input) === "/api/forecast" && hold) {
        hold = false;
        const bytes = await response.arrayBuffer();
        document.documentElement.dataset.held = "true";
        await new Promise<void>(resolve => window.addEventListener("release-forecast", () => resolve(), { once: true }));
        delete document.documentElement.dataset.held;
        return new Response(bytes, { status: response.status, headers: response.headers });
      }
      return response;
    };
  });
  await page.goto("/#/shortage-radar"); await selectProfile(page, "development");
  await button(page, "Run forecast").click();
  await expect(page.locator("html")).toHaveAttribute("data-held", "true");
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark"); await expect(button(page, "Cancel")).toBeEnabled();
  await selectProfile(page, "signature"); await page.evaluate(() => window.dispatchEvent(new Event("release-forecast")));
  await expect(page.locator(".signature-radar")).toBeVisible(); await expect(page.locator(".projection-panel")).toHaveCount(0);
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" }); await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await selectProfile(page, "development");
  await page.evaluate(() => window.dispatchEvent(new Event("hold-forecast")));
  await button(page, "Run forecast").click(); await expect(page.locator("html")).toHaveAttribute("data-held", "true");
  await button(page, "Cancel").click(); await page.evaluate(() => window.dispatchEvent(new Event("release-forecast")));
  await expect(page.getByText("Forecast cancelled.", { exact: true })).toBeVisible();
  await expect(page.locator(".projection-panel")).toHaveCount(0);
  await context.setOffline(true); await button(page, "Run forecast").press("Enter");
  await expect(page.getByRole("alert")).toContainText("Connection failed");
  await expect.poll(() => page.evaluate(() => document.activeElement?.contains(document.querySelector("main [role=alert]")) && document.activeElement !== document.body)).toBe(true);
  await checkContrast(page);
  await context.setOffline(false); await button(page, "Retry").press("Enter");
  await expect(page.locator(".projection-panel")).toBeVisible();
});

test("native 200% Chrome zoom, reflow and theme persistence across deep links", async ({ playwright, baseURL, launchOptions }) => {
  // Native browser zoom needs a non-incognito profile. Empty path creates an isolated temporary one.
  const context = await playwright.chromium.launchPersistentContext("", { ...launchOptions, baseURL, channel: "chrome", viewport: null, deviceScaleFactor: undefined, args: ["--window-size=1440,900"], reducedMotion: "reduce" });
  try {
    const page = context.pages()[0];
    await page.goto("/");
    const normal = await page.evaluate(() => ({ width: innerWidth, ratio: devicePixelRatio }));
    const settings = await context.newPage(); await settings.goto("chrome://settings/appearance");
    await settings.evaluate(() => {
      const browser = globalThis as typeof globalThis & { chrome: { settingsPrivate: { setDefaultZoom: (factor: number) => void } } };
      browser.chrome.settingsPrivate.setDefaultZoom(2);
    });
    await settings.close(); await page.reload();
    await expect.poll(() => page.evaluate(() => devicePixelRatio)).toBe(normal.ratio * 2);
    await expect.poll(() => page.evaluate(() => innerWidth)).toBe(Math.round(normal.width / 2));
    await page.getByRole("combobox", { name: "Theme", exact: true }).selectOption("dim");
    for (const [id, title, ready] of [["command-centre", "Command Centre", ".ledger tbody tr"], ["shortage-radar", "Shortage Radar", ".signature-radar"], ["continuity-planner", "Continuity Planner", ".plan-steps"],
    ["scenario-laboratory", "Scenario Laboratory", "main .radar-link"], ["impact-evidence", "Impact & Evidence", ".benchmarks"]]) {
      await page.goto("/#/" + id); await page.reload();
      await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
      await expect(page.locator(ready).first()).toBeVisible();
      await expect(page.getByRole("combobox", { name: "Synthetic profile" })).toBeVisible();
      await expect(page.locator("html")).toHaveAttribute("data-theme", "dim");
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    }
  } finally { await context.close(); }
});

test("Radar forecast 404 refreshes selectors before another forecast", async ({ page }) => {
  await page.goto("/#/shortage-radar");
  await selectProfile(page, "development");
  const facility = page.getByRole("combobox", { name: "Facility", exact: true });
  const sku = page.getByRole("combobox", { name: "Medicine", exact: true });
  const destination = page.getByRole("combobox", { name: "Route destination" });
  await facility.selectOption("F03");
  await sku.selectOption("S01");
  await destination.selectOption("F01");
  await compute(page, "forecast", "Run forecast");
  await expect(page.locator(".projection-panel")).toBeVisible();
  await page.route("**/api/forecast", route => route.fulfill({ status: 404, json: {
    error: { code: "unknown_resource", message: "Unknown identifier.", field: "destination", retryable: false }
  } }), { times: 1 });
  await button(page, "Run forecast").press("Enter");
  await expect(page.getByRole("alert")).toContainText("Unknown identifier.");
  await expect(page.locator(".projection-panel,.envelope-panel")).toHaveCount(0);

  // Model a destination that is absent from the refreshed synthetic catalogue.
  await page.route("**/api/facilities?*", async route => {
    const response = await route.fetch();
    const data = wire.Facilities(await response.json());
    await route.fulfill({ json: { ...data, items: data.items.filter(row => row.id !== "F01") } });
  }, { times: 1 });
  const requests: string[] = [];
  page.on("request", r => requests.push(new URL(r.url()).pathname));
  await button(page, "Retry").press("Enter");
  await expect.poll(() => requests.length).toBeGreaterThan(0);
  expect(requests).not.toContain("/api/forecast");
  await expect(destination).toHaveValue("");
  await expect(destination.locator('option[value="F01"]')).toHaveCount(0);
  await expect(facility).toHaveValue("F03");
  await expect(sku).toHaveValue("S01");
  expect(requests.sort()).toEqual(["/api/facilities", "/api/medicines"]);
  await expect(page.locator(".projection-panel,.envelope-panel")).toHaveCount(0);

  await page.route("**/api/forecast", route => route.fulfill({ status: 503, json: {
    error: { code: "delivery_unavailable", message: "Delivery unavailable.", field: null, retryable: true }
  } }), { times: 1 });
  await button(page, "Run forecast").click();
  await expect(page.getByRole("alert")).toContainText("Delivery unavailable.");
  await expect(page.locator("main code")).toHaveText("uv run --locked uvicorn medequiflow.api:app --host 127.0.0.1 --loop asyncio --http medequiflow.api:DeliveryProtocol");
  await expect(page.locator(".projection-panel,.envelope-panel")).toHaveCount(0);
  const retry = await compute(page, "forecast", "Retry");
  expect(retry.request().postDataJSON()).toEqual({ profile: "development", revision: wire.ForecastResult(await retry.json()).context.revision, facility: "F03", sku: "S01" });
  await expect(page.locator(".projection-panel")).toBeVisible();

  await page.route("**/api/forecast", route => route.fulfill({ status: 404, json: {
    error: { code: "unknown_resource", message: "Unknown profile.", field: "profile", retryable: false }
  } }), { times: 1 });
  await button(page, "Run forecast").click();
  await expect(page.getByRole("alert")).toContainText("Unknown profile.");
  requests.length = 0;
  await button(page, "Retry").press("Enter");
  await expect(page.locator(".signature-radar")).toBeVisible();
  expect(requests).toEqual(["/api/scenarios"]);
  await expect(page.locator(".projection-panel,.envelope-panel")).toHaveCount(0);
});
