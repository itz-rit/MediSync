import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "msedge" });
try {
  const p = await browser.newPage();
  p.setDefaultTimeout(20000);
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("response", (r) => {
    if (r.status() >= 400)
      errors.push(r.status() + " " + new URL(r.url()).pathname);
  });
  await p.goto("http://localhost:5173");
  const sizes = async (label) => {
    for (const width of [390, 1440]) {
      await p.setViewportSize({ width, height: 900 });
      await p.waitForTimeout(120);
      const w = await p.evaluate(() => document.documentElement.scrollWidth);
      if (w > width + 1) errors.push(label + " overflow " + w + " at " + width);
    }
  };
  await p.locator("[data-role=admin]").waitFor();
  await sizes("entry");
  if (process.env.CAPTURE_DEMO)
    await p.screenshot({
      path: "../docs/screenshots/demo.png",
      fullPage: true,
    });
  for (const role of [
    "super",
    "admin",
    "reception",
    "doctor",
    "nurse",
    "pharmacy",
    "patient",
  ]) {
    await p.locator("[data-role=" + role + "]").click();
    await p.locator(".body main h1").first().waitFor();
    console.log(role, await p.locator(".body main h1").first().innerText());
    await sizes(role);
    if (process.env.CAPTURE_DEMO && role === "admin")
      await p.screenshot({ path: "../docs/screenshots/portfolio.png" });
    if (role === "super") {
      for (const tab of [
        "analytics",
        "intelligence",
        "demand",
        "waiting",
        "risk",
        "models",
        "forecast",
        "capacity",
        "reports",
        "assistant",
        "automation",
        "system",
        "schedule",
        "doctors",
        "patients",
        "invoices",
        "beds",
        "medicines",
      ]) {
        await p.locator('nav a[href="#' + tab + '"]').click();
        await p.locator('nav a[aria-current][href="#' + tab + '"]').waitFor();
        await p.locator("main .loading").waitFor({ state: "hidden" });
        if (tab === "assistant") {
          await p.getByText("Visits today", { exact: true }).click();
          await p.getByText("Export summary").waitFor();
        }
        if (tab === "waiting") {
          await p.getByText("Predict wait", { exact: true }).first().click();
          await p
            .locator("small[role=status]")
            .filter({ hasText: "Synthetic" })
            .first()
            .waitFor();
        }
        if (tab === "automation")
          assert.equal(await p.locator("main details").count(), 6);
        if (tab === "models") await p.locator("main summary").first().click();
        if (tab === "risk") {
          await p
            .getByText("Estimate no-show", { exact: true })
            .first()
            .click();
          await p
            .locator("small[role=status]")
            .filter({ hasText: "Synthetic" })
            .first()
            .waitFor();
        }
        if (tab === "reports") {
          await p.getByText("Preview", { exact: true }).first().click();
          await p.locator("main tbody tr").first().waitFor();
        }
        if (tab === "automation") {
          p.once("dialog", (d) => d.accept());
          await p.getByText("Simulate notification").click();
          await p.getByText("Simulated", { exact: true }).first().waitFor();
        }
        await sizes(tab);
        if (await p.locator("[role=alert]").count())
          errors.push(tab + " alert");
        console.log(tab, "checked");
      }
    }
    await p.getByRole("button", { name: "Switch role" }).click();
    await p.locator("[data-role=admin]").waitFor();
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
