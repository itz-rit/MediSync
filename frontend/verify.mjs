import { chromium } from "playwright";
const b = await chromium.launch({ channel: "msedge" });
try {
  for (const [login, pages] of Object.entries({
    admin:
      "patients doctors departments wards beds admissions invoices payments",
    doctor: "appointments queue_tokens prescriptions",
    nurse: "beds admissions",
    pharmacy: "medicines suppliers purchase_orders stock_transactions",
    patient: "patients invoices",
    reception: "schedule",
    super: "overview",
  })) {
    const p = await b.newPage({
      viewport: { width: login === "patient" ? 390 : 1360, height: 870 },
    });
    p.setDefaultTimeout(45000);
    p.on("pageerror", (e) => {
      console.error(e);
      process.exitCode = 1;
    });
    p.on("response", (r) => {
      if (r.status() >= 400) console.log(r.status(), r.url());
    });
    await p.goto("http://localhost:5173");
    await p.fill("[name=login]", login);
    await p.fill("[name=password]", "Meridian!26-" + login);
    await p.getByText("Sign in", { exact: true }).click();
    await p.locator("main h1").waitFor();
    console.log(login, await p.locator("main h1").innerText());
    for (const k of pages.split(" ")) {
      await p.locator('nav a[href="#' + k + '"]').click();
      await p.locator('nav a[href="#' + k + '"][aria-current]').waitFor();
      if (k === "schedule")
        await p.locator("tbody tr").or(p.getByText("No matching appointments", { exact: true })).first().waitFor();
      else if (k === "beds") await p.locator(".grid button").first().click();
      else if (await p.locator("tbody tr").count()) {
        await p.locator("tbody tr button").first().click();
        await p.locator(".detail").waitFor();
      }
      console.log(k, await p.locator("main h1").innerText());
    }
    if (login === "patient") {
      await p.evaluate(() => (location.hash = "medicines"));
      await p.getByText("Access denied").waitFor();
    }
    await p.getByText("Sign out").click();
    await p.locator("[name=login]").waitFor();
    await p.close();
  }
  const page = await b.newPage();
  await page.goto("http://localhost:5173/#display");
  await page.getByText("Outpatient tokens").waitFor();
  console.log("display OK");
} finally {
  await b.close();
}
