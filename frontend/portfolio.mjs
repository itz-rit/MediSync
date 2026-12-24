import { chromium } from "playwright";
import { mkdir } from "node:fs/promises";
import assert from "node:assert/strict";
const dir = "../docs/screenshots";
await mkdir(dir, { recursive: true });
const b = await chromium.launch({ channel: "msedge" });
try {
  const page = await b.newPage({ viewport: { width: 1440, height: 940 } });
  page.setDefaultTimeout(60000);
  await page.goto("http://localhost:5173");
  await page.fill("[name=login]", "admin");
  await page.fill("[name=password]", "Meridian!26-admin");
  await page.locator("form button").click();
  await page.locator(".stats strong").first().waitFor();
  await page.evaluate(() => document.fonts.ready);
  for (const key of ["overview", "forecast", "capacity", "analytics"]) {
    await page.locator('nav a[href="#' + key + '"]').click();
    await page.locator('nav a[aria-current][href="#' + key + '"]').waitFor();
    if (key !== "overview")
      await page.locator("main tbody tr").first().waitFor();
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(400);
    assert.equal(await page.locator("[role=alert]").count(), 0);
    await page.screenshot({
      path: dir + "/" + key + ".png",
      animations: "disabled",
    });
  }
  await page.getByText("Sign out", { exact: true }).click();
} finally {
  await b.close();
}
