import { expect, type Page } from "playwright/test";

// Sample the rendered colors, including chart text and the two ends of the hero gradient.
export async function checkContrast(page: Page) {
  const samples = await page.evaluate(() => {
    function luminance(color: string) {
      const rgb = color.match(/[\d.]+/g)!.slice(0, 3).map(v => Number(v) / 255)
        .map(v => v <= 0.04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
      return rgb[0] * .2126 + rgb[1] * .7152 + rgb[2] * .0722;
    }
    const values: { label: string; ratio: number; threshold: number }[] = [];
    function add(label: string, foreground: string, background: string, threshold: number) {
      const a = luminance(foreground), b = luminance(background);
      values.push({ label, ratio: (Math.max(a, b) + .05) / (Math.min(a, b) + .05), threshold });
    }
    function surfaces(el: Element): string[] {
      if (el.matches(".facility-node text")) return [getComputedStyle(el.parentElement!.querySelector("rect")!).fill];
      if (el.closest(".route-map") && el.tagName === "text" && el.previousElementSibling?.tagName === "rect")
        return [getComputedStyle(el.previousElementSibling).fill];
      for (let node: Element | null = el; node; node = node.parentElement) {
        const style = getComputedStyle(node);
        if (style.backgroundImage.startsWith("linear-gradient"))
          return style.backgroundImage.match(/rgb\([^)]+\)/g) ?? [style.backgroundColor];
        if (style.backgroundColor !== "rgba(0, 0, 0, 0)") return [style.backgroundColor];
      }
      throw Error("No rendered surface");
    }
    for (const el of document.querySelectorAll("main *,header *,nav a,footer,.brand,.tagline")) {
      if (!el.checkVisibility() || !el.getBoundingClientRect().width || el.matches("option,title,desc,script,style")) continue;
      const svg = el instanceof SVGElement;
      if (svg && !el.matches("text,tspan")) continue;
      const style = getComputedStyle(el);
      if (!el.matches("select") && !Array.from(el.childNodes).some(n => n.nodeType === Node.TEXT_NODE && n.textContent?.trim())) continue;
      const color = svg ? style.fill : style.color;
      if (!color.startsWith("rgb")) continue;
      for (const bg of surfaces(el)) add(el.tagName + " " + el.textContent?.trim().slice(0, 36), color, bg, 4.5);
    }
    for (const el of document.querySelectorAll(".recharts-line-curve,.recharts-bar-rectangles path,.route-map path,select:enabled")) {
      if (!el.checkVisibility()) continue;
      const style = getComputedStyle(el);
      const color = el.matches("select") ? style.borderTopColor : el.matches(".recharts-bar-rectangles path") ? style.fill : style.stroke;
      for (const bg of surfaces(el)) add(el.tagName + " " + el.getAttribute("class"), color, bg, 3);
    }
    const focused = document.activeElement;
    if (focused?.matches(":focus-visible")) {
      const style = getComputedStyle(focused);
      for (const bg of surfaces(focused.parentElement!)) add("focus ring", style.outlineColor, bg, 3);
    }
    return values;
  });
  expect(samples.length).toBeGreaterThan(10);
  expect(samples.filter(s => s.ratio < s.threshold), "Rendered text, controls, charts and focus").toEqual([]);
  return {
    text: Math.min(...samples.filter(s => s.threshold === 4.5).map(s => s.ratio)),
    graphics: Math.min(...samples.filter(s => s.threshold === 3).map(s => s.ratio))
  };
}

export async function visualMatrix(page: Page, screen: string) {
  // Desktop system font, macOS, installed Chrome. Baselines are browser-version specific.
  const comparePixels = process.platform === "darwin";
  if (comparePixels) expect(page.context().browser()?.version()).toBe("158.0.8127.89");
  let text = Infinity, graphics = Infinity;
  for (const width of [1440, 320]) {
    await page.setViewportSize({ width, height: 900 });
    for (const theme of ["light", "dim", "dark"]) {
      const select = page.getByRole("combobox", { name: "Theme", exact: true });
      await select.focus();
      await select.press(theme === "light" ? "Home" : "End");
      await select.selectOption(theme);
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
      await expect(select).toBeFocused();
      await expect(select).toHaveCSS("outline-style", "solid");
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      await page.evaluate(async () => { window.scrollTo(0, 0); await document.fonts.ready; await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); });
      expect(await page.evaluate(() => document.getAnimations().filter(a => a.playState === "running").length)).toBe(0);
      const tables = page.getByRole("table");
      expect(await tables.count()).toBeGreaterThan(0);
      for (const table of await tables.all()) {
        await expect(table).toHaveAccessibleName(/.+/);
        expect(await table.getByRole("columnheader").count()).toBeGreaterThan(0);
      }
      expect(await page.locator(".badge").evaluateAll(badges => badges.every(b =>
        b.textContent!.trim().length > 1 && b.querySelector('[aria-hidden="true"]')?.textContent))).toBe(true);
      const ratios = await checkContrast(page);
      text = Math.min(text, ratios.text); graphics = Math.min(graphics, ratios.graphics);
      if (comparePixels) await expect(page).toHaveScreenshot(screen + "-" + width + "-" + theme + ".png", { fullPage: true, caret: "hide" });
    }
    if (width === 320) {
      // Exercise a real horizontal scroll region, preserving its start position for later assertions.
      for (const region of await page.getByRole("region").all()) {
        if (!await region.evaluate(el => el.tabIndex === 0 && el.scrollWidth > el.clientWidth + 2)) continue;
        await region.focus();
        await region.press("ArrowRight");
        await expect.poll(() => region.evaluate(el => el.scrollLeft)).toBeGreaterThan(0);
        await region.evaluate(el => el.scrollLeft = 0);
        break;
      }
    }
  }
  console.log(screen, "minimum measured contrast", text.toFixed(2), graphics.toFixed(2));
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole("combobox", { name: "Theme", exact: true }).selectOption("system");
}
