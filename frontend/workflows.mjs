import { chromium } from "playwright";
import assert from "node:assert/strict";
const fixture = "http://127.0.0.1:8019";
assert.equal(await (await fetch(fixture + "/fixture")).json(), "isolated");
const b = await chromium.launch({ channel: "msedge" });
const p = await b.newPage();
p.setDefaultTimeout(20000);
await p.route("**/api/v1/**", async (route) => {
  const url = new URL(route.request().url());
  await route.fulfill({
    response: await route.fetch({ url: fixture + url.pathname + url.search }),
  });
});
p.on("pageerror", (error) => {
  console.error(error);
  process.exitCode = 1;
});
const click = (name) =>
  p.getByRole("button", { name, exact: true }).first().click();
const tab = async (key) => {
  await p.locator('nav a[href="#' + key + '"]').click();
  await p.locator('nav a[aria-current][href="#' + key + '"]').waitFor();
};
async function login(login) {
  await p.goto(process.env.FIXTURE_UI || "http://localhost:5173");
  if (await p.evaluate(() => Boolean(sessionStorage.token)))
    await click("Sign out");
  await p.fill("[name=login]", login);
  await p.fill("[name=password]", "Meridian!26-" + login);
  await click("Sign in");
  await p.locator("main h1").waitFor();
  console.log(login);
}
async function action(title, values = {}) {
  await click(title);
  for (const [key, v] of Object.entries(values)) {
    const field = p.locator("dialog [name=" + key + "]");
    if (v === true) await field.selectOption({ index: 1 });
    else await field.fill(v);
  }
  await click("Confirm");
  await p.locator("dialog").waitFor({ state: "hidden" });
  await p.locator(".toast").waitFor();
  console.log(title);
}
async function verifyPDF(kind) {
  await p.emulateMedia({ media: "print" });
  assert.equal(await p.locator(".detail").isVisible(), true);
  assert.equal(await p.locator("aside").isVisible(), false);
  const bytes = await p.pdf();
  assert.ok(bytes.length > 5000);
  await p.emulateMedia({ media: "screen" });
  console.log(kind, "PDF", bytes.length);
}
try {
  await login("admin");
  await login("reception");
  await tab("schedule");
  await click("Register patient");
  for (const [k, v] of Object.entries({
    name: "Workflow Test",
    phone: "0000000001",
    dob: "1998-08-08",
  }))
    await p.fill("[name=" + k + "]", v);
  await p.locator("dialog button.primary").click();
  await p.locator("dialog select").nth(1).selectOption({ index: 1 });
  await p.locator("[name=slot]").selectOption({ index: 1 });
  await p.locator("dialog button.primary").click();
  await click("Check in");
  await p
    .locator("tbody")
    .getByText(/Waiting/)
    .waitFor();
  await login("doctor");
  await tab("queue_tokens");
  await click("Open");
  await action("Call next");
  await action("Start consultation");
  await action("Issue prescription", {
    medicine: true,
    dosage: "Test",
    frequency: "Test",
    duration: "Test",
    instructions: "Test",
  });
  await action("Complete consultation", {
    notes: "Test",
    observations: "Test",
    readings: "Test",
  });
  await login("pharmacy");
  await tab("prescriptions");
  await click("Open");
  await verifyPDF("prescription");
  await action("Dispense", { quantity: "2" });
  await tab("medicines");
  await p.getByText("6", { exact: true }).first().waitFor();
  await login("reception");
  await tab("invoices");
  for (let i = 0; i < 2; i++) {
    await p
      .locator("tbody tr")
      .filter({ hasText: "Pending" })
      .first()
      .getByText("Open")
      .click();
    await verifyPDF("invoice");
    await action("Simulate payment");
  }
  await tab("admissions");
  await action("Admit patient", { patient: true, bed: true });
  await click("Open");
  await action("Transfer bed", { bed: true });
  await action("Discharge", {
    notes: "Test",
    department: true,
    admissionFee: "10",
    bedFee: "5",
  });
  await login("admin");
  await p.getByText("₹604.00", { exact: true }).first().waitFor();
  await p.getByText("₹15.00", { exact: true }).waitFor();
  console.log("Outpatient and inpatient workflows passed");
} catch (e) {
  console.error((await p.locator("body").innerText()).slice(-700));
  throw e;
} finally {
  await b.close();
}
