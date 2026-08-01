#!/usr/bin/env node
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const baseURL = process.env.ONCOTWIN_URL || "http://127.0.0.1:8000";
const screenshot = process.env.ONCOTWIN_SCREENSHOT || "/tmp/oncotwin-brca-overview.png";

(async () => {
  const browser = await chromium.launch({
    headless: true,
    executablePath: process.env.CHROME_PATH || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  });
  const page = await browser.newPage({ viewport: { width: 1500, height: 1000 }, deviceScaleFactor: 1 });
  const failures = [];
  page.on("pageerror", error => failures.push(`pageerror: ${error.message}`));
  page.on("console", message => {
    if (message.type() === "error") failures.push(`console: ${message.text()}`);
  });

  try {
    await page.goto(baseURL, { waitUntil: "networkidle" });
    await page.locator("#appShell:not([hidden])").waitFor();
    assert.equal(await page.locator(".patient-option").count(), 5);
    assert.match(await page.locator("#patientName").textContent(), /Asha/);
    assert.match(await page.locator("#riskPercent").textContent(), /%/);
    assert.equal(await page.locator("#featureTable .feature-item").count(), 11);
    assert.ok((await page.locator("#trendChart circle").count()) >= 10);
    fs.mkdirSync(path.dirname(screenshot), { recursive: true });
    await page.screenshot({ path: screenshot, fullPage: true });

    await page.locator("#addEventButton").click();
    await page.locator("#eventCode").selectOption("genomic_risk_score");
    await page.locator("#eventValue").fill("66");
    await page.locator("#eventNote").fill("Browser-level FHIR contract check");
    await Promise.all([
      page.waitForResponse(response => response.url().includes("/fhir") && response.request().method() === "POST"),
      page.locator("#sendFhirButton").click(),
    ]);
    await page.locator("#toast.show").waitFor();
    assert.match(await page.locator("#toast").textContent(), /FHIR Observation mapped/);
    assert.equal(await page.locator("#twinVersion").textContent(), "v11");

    await page.locator('[data-view="whatif"]').click();
    await page.locator("#wi-tumor_size_mm").fill("70");
    await page.locator("#whatIfForm button[type=submit]").click();
    await page.locator(".scenario-comparison").waitFor();
    assert.match(await page.locator(".scenario-warning").textContent(), /not a causal estimate/i);

    await page.locator('[data-view="timeline"]').click();
    await page.locator("#auditList .audit-item").first().waitFor();
    assert.ok((await page.locator("#fullTimeline .timeline-item").count()) >= 11);

    await page.locator('[data-view="model"]').click();
    assert.equal(await page.locator("#modelMetrics .metric-card").count(), 4);
    assert.match(await page.locator("#modelIdentity").textContent(), /synthetic|demonstrator/i);

    const report = await page.request.get(`${baseURL}/api/patients/TW-1001/report?download=true`);
    assert.equal(report.status(), 200);
    assert.match(await report.text(), /Research prototype/);
    assert.match(report.headers()["content-disposition"] || "", /attachment/);

    await page.setViewportSize({ width: 390, height: 844 });
    await page.reload({ waitUntil: "networkidle" });
    await page.locator("#appShell:not([hidden])").waitFor();
    await page.locator("#mobileMenu").click();
    assert.ok((await page.locator(".sidebar").getAttribute("class")).includes("open"));

    assert.deepEqual(failures, []);
    console.log(`UI smoke passed; screenshot: ${screenshot}`);
  } finally {
    await page.request.post(`${baseURL}/api/admin/reset-demo`, { data: { confirmation: "RESET DEMO" } });
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
