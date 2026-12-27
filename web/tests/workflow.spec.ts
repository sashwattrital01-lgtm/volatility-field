import { expect, test } from "@playwright/test";

test("Selecting a tenor requests a new measured smile", async ({ page }) => {
  await page.goto("/");
  await page.locator(".tile").first().click();
  await expect(page.getByTestId("control-maturity")).toHaveValue("7");
  await expect(page.getByTestId("chart")).toContainText("7-day");
});
