const { chromium } = require("playwright");

(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  const errors = [];
  const consoleErrors = [];

  page.on("pageerror", (err) => {
    errors.push("PageError: " + err.message);
  });
  page.on("console", (msg) => {
    if (msg.type() === "error") {
      consoleErrors.push("ConsoleError: " + msg.text());
    }
  });

  console.log("=== PLAYWRIGHT SMOKE TEST: findtorontoevents.ca/audit ===");

  try {
    console.log("Navigating to /audit ...");
    await page.goto("https://findtorontoevents.ca/audit/", {
      waitUntil: "networkidle",
      timeout: 30000,
    });
    await page.waitForTimeout(3000);

    // Check page title / heading
    const title = await page.title();
    console.log("Page title:", title);

    // Check if DASHBOARD_DATA is loaded
    const dataStatus = await page.evaluate(() => {
      if (typeof window.DASHBOARD_DATA === "undefined") return "UNDEFINED";
      if (!window.DASHBOARD_DATA) return "NULL";
      return (
        "OK: active=" +
        (window.DASHBOARD_DATA.active_picks || []).length +
        " closed=" +
        (window.DASHBOARD_DATA.closed_picks || []).length
      );
    });
    console.log("DASHBOARD_DATA status:", dataStatus);

    // Check if passesHighConvictionPick exists
    const hcFnExists = await page.evaluate(() => {
      return typeof window.passesHighConvictionPick === "function";
    });
    console.log(
      "passesHighConvictionPick function:",
      hcFnExists ? "EXISTS" : "MISSING"
    );

    // Try clicking HC button
    const hcButton = await page.$('button:has-text("High Conviction")');
    if (hcButton) {
      await hcButton.click();
      await page.waitForTimeout(1500);

      const hcCount = await page.evaluate(() => {
        const rows = document.querySelectorAll(
          "table tbody tr:not([style*='display: none']):not([style*='display:none'])"
        );
        let visible = 0;
        rows.forEach((r) => {
          const s = window.getComputedStyle(r);
          if (s.display !== "none") visible++;
        });
        return visible;
      });
      console.log("HC button click -> visible rows:", hcCount);
    } else {
      console.log("HC button not found - checking for alternative selectors");
      const buttons = await page.$$eval("button", (btns) =>
        btns.map((b) => b.textContent.trim()).filter((t) => t.length < 40)
      );
      console.log(
        "Available buttons:",
        buttons.slice(0, 20).join(" | ")
      );
    }

    // Check for hc_filter.js loaded
    const hcFilterLoaded = await page.evaluate(() => {
      const scripts = Array.from(document.querySelectorAll("script"));
      return scripts.some(
        (s) => s.src && s.src.includes("hc_filter.js")
      );
    });
    console.log("hc_filter.js script tag:", hcFilterLoaded ? "PRESENT" : "MISSING");

    // Check hc_gate_params.json accessible
    const paramsResp = await page.evaluate(async () => {
      try {
        const r = await fetch("config/hc_gate_params.json");
        if (!r.ok) return "HTTP " + r.status;
        const j = await r.json();
        return "OK, keys=" + Object.keys(j).length;
      } catch (e) {
        return "FETCH ERROR: " + e.message;
      }
    });
    console.log("hc_gate_params.json:", paramsResp);
  } catch (navErr) {
    console.log("NAVIGATION ERROR:", navErr.message);
  }

  // Summary
  console.log("\n=== ERROR SUMMARY ===");
  console.log("Page errors:", errors.length);
  errors.forEach((e) => console.log("  -", e));
  console.log("Console errors:", consoleErrors.length);
  consoleErrors.forEach((e) => console.log("  -", e));

  const pass = errors.length === 0;
  console.log("\n" + (pass ? "PASS" : "FAIL") + ": " + errors.length + " page errors, " + consoleErrors.length + " console errors");

  await browser.close();
  process.exit(pass ? 0 : 1);
})();
