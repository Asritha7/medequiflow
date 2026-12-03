import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { resolveScreen, screens } from "./App";
import { Badge, EmptyState, ErrorState, SelectField, Skeleton } from "./components";

const bootstrap = readFileSync(new URL("../public/appearance.js", import.meta.url), "utf8");

function initialize(saved: string | null, dark: boolean, blocked = false) {
  const root = { dataset: {} as Record<string, string>, style: {} as Record<string, string> };
  const device = Object.assign(new EventTarget(), { matches: dark });
  const setItem = vi.fn(() => { if (blocked) throw Error(); });
  const win = Object.assign(new EventTarget(), {
    localStorage: { getItem() { if (blocked) throw Error(); return saved; }, setItem },
    matchMedia: () => device
  });
  runInNewContext(bootstrap, { document: { documentElement: root }, window: win });
  return { root, device, select: (detail: string) => win.dispatchEvent(new CustomEvent("medequiflow:appearance", { detail })), setItem };
}

describe("synchronous appearance selection", () => {
  it.each(["light", "dim", "dark"])("restores %s before mounting and respects the override", choice => {
    const { root, device } = initialize(choice, false);
    device.matches = true;
    device.dispatchEvent(new Event("change"));
    expect(root.dataset.theme).toBe(choice);
    expect(root.style.colorScheme).toBe(choice === "light" ? "light" : "dark");
  });
  it("tracks the device in System, including after an explicit selection", () => {
    const { root, device, select, setItem } = initialize("invalid", true);
    expect(root.dataset).toEqual({ theme: "dark", preference: "system" });
    select("dim");
    expect(setItem).toHaveBeenCalledWith("medequiflow.appearance", "dim");
    select("system");
    device.matches = false;
    device.dispatchEvent(new Event("change"));
    expect(root.dataset.theme).toBe("light");
  });
  it("keeps a session preference when storage is blocked", () => {
    const { root, select } = initialize(null, false, true);
    expect(root.dataset.preference).toBe("system");
    select("dim");
    select("unexpected");
    expect(root.dataset.theme).toBe("dim");
  });
});

it("resolves all five deep links and lands on Command Centre by default", () => {
  expect(screens).toHaveLength(5);
  for (const screen of screens) expect(resolveScreen("#/" + screen.id)).toBe(screen);
  expect(resolveScreen("")).toBe(screens[0]);
  expect(resolveScreen("#/unknown")).toBe(screens[0]);
});

it("exposes status text, field labels and a recovery action", () => {
  const html = renderToStaticMarkup(<><Badge tone="warning">Review required</Badge>
    <SelectField label="Theme"><option>System</option></SelectField><Skeleton label="Loading inventory" />
    <EmptyState>Inventory is planned.</EmptyState><ErrorState message="Unavailable" onRetry={() => {}} /></>);
  for (const label of ["Review required", "<label", "Theme", 'role="status"', "Loading inventory", "Screen in development", 'role="alert"', "Retry"]) expect(html).toContain(label);
});

function luminance(hex: string) {
  const channels = [1, 3, 5].map(start => parseInt(hex.slice(start, start + 2), 16) / 255);
  const [r, g, b] = channels.map(channel => channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

const css = readFileSync(new URL("./styles.css", import.meta.url), "utf8");
it.each(["light", "dim", "dark"])("meets contrast thresholds for %s shell token pairs", theme => {
  const selector = theme === "light" ? ":root {" : `:root[data-theme="${theme}"] {`;
  const block = css.split(selector)[1].split("}")[0];
  const tokens = Object.fromEntries([...block.matchAll(/--([\w-]+): (#[\da-f]{6})/g)].map(match => [match[1], luminance(match[2])]));
  function check(a: string, b: string, threshold = 4.5) {
    const ratio = (Math.max(tokens[a], tokens[b]) + 0.05) / (Math.min(tokens[a], tokens[b]) + 0.05);
    expect(ratio, `${a} on ${b}`).toBeGreaterThanOrEqual(threshold);
  }
  for (const surface of ["background", "card", "muted"]) {
    check("foreground", surface);
    check("muted-foreground", surface);
    check("ring", surface, 3);
  }
  check("input", "card", 3);
  check("primary-foreground", "primary");
  check("primary", "muted");
  check("rail-text", "rail");
  check("rail-text", "rail-selected");
  check("rail-accent", "rail");
  check("rail-accent", "rail-selected", 3);
  check("warning", "warning-bg");
  check("danger", "danger-bg");
});
