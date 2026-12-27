import { expect, test, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";

async function openRun(page: Page) {
  const res = page.waitForResponse(
    (r) => r.url().includes("/api/v1/analyze") && r.status() === 200,
  );
  await page.goto("/");
  const data = await (await res).json();
  await expect(page.locator("[data-run]").first()).toHaveAttribute(
    "data-run",
    data.run_id,
  );
  await page.evaluate(() => document.fonts.ready);
  return data;
}

async function checkWidth(page: Page) {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth - innerWidth,
    ),
  ).toBeLessThanOrEqual(1);
}

test("Metrics, chart, evidence, settings and downloads use one backend result", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const data = await openRun(page);
  const catalog = await (await page.request.get("/api/v1/catalog")).json();
  const metrics = page.getByTestId("metric");
  await expect(metrics).toHaveCount(data.metrics.length);
  for (const [i, m] of data.metrics.entries()) {
    await expect(metrics.nth(i)).toContainText(m.label);
    await expect(metrics.nth(i)).toHaveAttribute("data-value", String(m.value));
  }
  const chart = page.getByTestId("chart");
  await expect(chart).toHaveAttribute(
    "data-points",
    String(data.chart.points.length),
  );
  await expect(chart).toContainText(data.chart.title);
  await checkWidth(page);
  if (process.env.CAPTURE) {
    await page.screenshot({
      path: "../docs/desktop.png",
      animations: "disabled",
      fullPage: true,
    });
  }
  await page.getByTestId("theme").click();
  const theme = await page.locator("html").getAttribute("data-theme");
  await openRun(page);
  expect(await page.locator("html").getAttribute("data-theme")).toBe(theme);
  await page.getByTestId("evidence").click();
  await expect(page.getByTestId("evidence-table")).toBeVisible();
  await expect(page.getByTestId("evidence-table")).toContainText(
    Object.keys(data.rows[0])[0],
  );
  await page.getByTestId("methods").click();
  await expect(page.getByTestId("source")).toHaveAttribute(
    "href",
    catalog.source_url,
  );
  await page.getByTestId("overview").click();
  const choice =
    catalog.controls.find((c: any) => c.type === "range" && c.min !== c.max) ??
    catalog.controls.find(
      (c: any) => c.type === "select" && c.options.length > 1,
    );
  expect(choice).toBeTruthy();
  const input = page.getByTestId("control-" + choice.key);
  const result = page.waitForResponse(
    (r) => r.url().includes("/api/v1/analyze") && r.status() === 200,
  );
  if (choice.type === "range") {
    await input.press(
      choice.default === choice.max ? "ArrowLeft" : "ArrowRight",
    );
  } else {
    await input.selectOption(
      choice.options.find((o: any) => o.value !== choice.default).value,
    );
  }
  const changed = await (await result).json();
  expect(changed.run_id).not.toBe(data.run_id);
  await expect(page.locator("[data-run]").first()).toHaveAttribute(
    "data-run",
    changed.run_id,
  );
  for (const [i, m] of changed.metrics.entries()) {
    await expect(metrics.nth(i)).toHaveAttribute("data-value", String(m.value));
  }
  for (const ext of ["csv", "pdf"]) {
    await page.getByTestId("export").click();
    const download = page.waitForEvent("download");
    const link = page.getByTestId("export-" + ext);
    const path = await link.getAttribute("href");
    const exported = await page.request.get(path!);
    await link.click();
    const received = await download;
    expect(await received.failure()).toBeNull();
    expect(received.suggestedFilename()).toContain("." + ext);
    expect(exported.headers()["x-run-id"]).toBe(changed.run_id);
    const content = await readFile(await received.path());
    if (ext === "csv")
      expect(content.equals(await exported.body())).toBeTruthy();
    else expect(content.subarray(0, 5).toString()).toBe("%PDF-");
  }
  await page.getByTestId("reset").click();
  await expect(page.locator("[data-run]").first()).toHaveAttribute(
    "data-run",
    data.run_id,
  );
  expect(errors).toEqual([]);
});

test("Phone layout, touch, evidence and methodology", async ({
  browser,
  baseURL,
}) => {
  const ctx = await browser.newContext({
    baseURL,
    viewport: { width: 390, height: 844 },
    hasTouch: true,
    isMobile: true,
    deviceScaleFactor: 1,
    reducedMotion: "reduce",
  });
  const page = await ctx.newPage();
  await openRun(page);
  await checkWidth(page);
  if (process.env.CAPTURE) {
    await page.screenshot({
      path: "../docs/mobile.png",
      animations: "disabled",
      fullPage: true,
    });
  }
  await page.getByTestId("evidence").tap();
  await expect(page.getByTestId("evidence-table")).toBeVisible();
  await checkWidth(page);
  await page.getByTestId("methods").tap();
  await expect(page.getByTestId("source")).toBeVisible();
  await checkWidth(page);
  await page.setViewportSize({ width: 320, height: 720 });
  await page.getByTestId("overview").tap();
  await checkWidth(page);
  await ctx.close();
});

test("Failed data request can be retried without reloading", async ({
  page,
}) => {
  await page.route("**/api/v1/analyze*", (r) => r.abort(), { times: 1 });
  await page.goto("/");
  await page.getByTestId("retry").click();
  await expect(page.getByTestId("metric").first()).toBeVisible();
});

test("Every scenario field, keyboard inspection, legend and evidence search", async ({
  page,
}) => {
  test.setTimeout(210000);
  const original = await openRun(page);
  const catalog = await (await page.request.get("/api/v1/catalog")).json();
  const chart = page.getByTestId("chart");
  await chart.getByRole("img").press("ArrowRight");
  await expect(chart.locator(".tip")).toBeVisible();
  await chart.getByRole("button", { name: "Enlarge chart" }).click();
  await chart.getByRole("button", { name: "Reduce chart" }).click();
  const legend = chart.locator(".legend button").first();
  await legend.click();
  await expect(legend).toHaveAttribute("aria-pressed", "false");
  await legend.click();
  await chart.locator(".sectionhead button").first().click();
  await page.getByTestId("evidence").click();
  const search = page.getByRole("searchbox");
  await search.fill("__unmatched_test_record__");
  await expect(
    page.getByText("No matching records.", { exact: false }),
  ).toBeVisible();
  await search.clear();
  await page.locator("thead button").first().click();
  await expect(page.locator("thead th").first()).toHaveAttribute(
    "aria-sort",
    "ascending",
  );
  await page.getByTestId("overview").click();
  for (const c of catalog.controls) {
    const field = page.getByTestId("control-" + c.key);
    if (!(await field.count()) && c.type === "date") {
      await page.getByTestId("control-dataset").selectOption("simulated");
      await expect(field).toBeVisible();
      await expect(page.locator("[data-run]")).toBeVisible();
    }
    await expect(field).toBeVisible();
    let value: string;
    if (c.type === "select") {
      const enabled = await field
        .locator("option:enabled")
        .evaluateAll((es) => es.map((e) => (e as HTMLOptionElement).value));
      value = enabled.filter((v) => v !== String(c.default))[0];
      if (value === undefined) continue;
    } else if (c.type === "range") {
      value = String(Number(c.default) === Number(c.min) ? c.max : c.min);
    } else {
      const t = new Date(c.default);
      const step = c.key.startsWith("start") ? 1 : -1;
      if ((await field.getAttribute("type")) === "month")
        t.setUTCMonth(t.getUTCMonth() + step);
      else t.setUTCDate(t.getUTCDate() + step);
      value = t.toISOString().slice(0, 10);
    }
    const pending = page.waitForResponse(
      (r) => {
        const u = new URL(r.url());
        return (
          u.pathname === "/api/v1/analyze" &&
          u.searchParams.get(c.key) === value
        );
      },
      { timeout: 35000 },
    );
    if (c.type === "select") await field.selectOption(value);
    else if (c.type === "range")
      await field.press(value === String(c.min) ? "Home" : "End");
    else
      await field.fill(
        (await field.getAttribute("type")) === "month"
          ? value.slice(0, 7)
          : value,
      );
    const response = await pending;
    const data = await response.json();
    expect(
      response.ok(),
      c.key + " " + JSON.stringify(data.detail),
    ).toBeTruthy();
    await expect(page.locator("[data-run]")).toHaveAttribute(
      "data-run",
      data.run_id,
    );
    expect(String(data.params[c.key])).toBe(value);
    await expect(chart).toHaveAttribute(
      "data-points",
      String(data.chart.points.length),
    );
    await expect(page.locator(".feature")).toHaveCount(1);
    await expect(chart).toContainText(data.chart.title);
    await expect(
      page.getByText("This view could not be displayed.", { exact: false }),
    ).toHaveCount(0);
    for (const [i, m] of data.metrics.entries())
      await expect(page.getByTestId("metric").nth(i)).toHaveAttribute(
        "data-value",
        String(m.value),
      );
    await page.getByTestId("reset").click();
    await expect(page.locator("[data-run]")).toHaveAttribute(
      "data-run",
      original.run_id,
    );
  }
});
