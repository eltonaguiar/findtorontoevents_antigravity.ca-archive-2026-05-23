const { chromium } = require("playwright");

(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  const errors = [];
  const consoleErrors = [];

  page.on("pageerror", (err) => errors.push("PageError: " + err.message));
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push("ConsoleError: " + msg.text());
  });

  console.log("=== DEEP PLAYWRIGHT AUDIT: findtorontoevents.ca/audit ===\n");

  await page.goto("https://findtorontoevents.ca/audit/", {
    waitUntil: "networkidle",
    timeout: 45000,
  });
  await page.waitForTimeout(4000);

  // 1. Check data loading mechanisms
  const dataCheck = await page.evaluate(() => {
    const result = {};
    result.dashboardData = typeof window.DASHBOARD_DATA;
    if (window.DASHBOARD_DATA) {
      result.activeLen = (window.DASHBOARD_DATA.active_picks || []).length;
      result.closedLen = (window.DASHBOARD_DATA.closed_picks || []).length;
      result.keys = Object.keys(window.DASHBOARD_DATA);
    }
    // Check for data in table directly
    const allRows = document.querySelectorAll("table tbody tr");
    result.totalTableRows = allRows.length;

    // Check for any script tags that set data
    const scripts = document.querySelectorAll("script");
    let dataScriptFound = false;
    scripts.forEach((s) => {
      if (s.textContent && s.textContent.includes("DASHBOARD_DATA")) {
        dataScriptFound = true;
      }
    });
    result.dataScriptFound = dataScriptFound;

    // Check what other global vars exist
    result.hasAllPicks =
      typeof window.allPicks !== "undefined"
        ? Array.isArray(window.allPicks)
          ? window.allPicks.length
          : "exists-not-array"
        : "missing";
    result.hasOriginalData =
      typeof window.originalData !== "undefined"
        ? "exists"
        : "missing";

    return result;
  });
  console.log("Data check:", JSON.stringify(dataCheck, null, 2));

  // 2. Check table content
  const tableInfo = await page.evaluate(() => {
    const tables = document.querySelectorAll("table");
    const info = { tableCount: tables.length, tables: [] };
    tables.forEach((t, i) => {
      const headers = Array.from(t.querySelectorAll("thead th")).map(
        (h) => h.textContent.trim()
      );
      const bodyRows = t.querySelectorAll("tbody tr");
      info.tables.push({
        index: i,
        headers: headers.slice(0, 10),
        rowCount: bodyRows.length,
      });
    });
    return info;
  });
  console.log("\nTable info:", JSON.stringify(tableInfo, null, 2));

  // 3. Check HC filter behavior
  const hcCheck = await page.evaluate(() => {
    if (typeof passesHighConvictionPick !== "function") return { fn: false };
    // Try to get the function source length
    const fnSrc = passesHighConvictionPick.toString();
    return {
      fn: true,
      fnLength: fnSrc.length,
      hasGateParams: typeof getHcGateParams === "function",
    };
  });
  console.log("\nHC function check:", JSON.stringify(hcCheck, null, 2));

  // 4. Test HC button click and filtered results
  const hcButtons = await page.$$("button");
  let hcBtnText = null;
  for (const btn of hcButtons) {
    const txt = await btn.textContent();
    if (txt && txt.includes("High Conviction")) {
      hcBtnText = txt.trim();
      await btn.click();
      await page.waitForTimeout(2000);
      break;
    }
  }
  console.log("\nHC button found:", hcBtnText || "NOT FOUND");

  if (hcBtnText) {
    const filtered = await page.evaluate(() => {
      const rows = document.querySelectorAll("table tbody tr");
      let visible = 0;
      let hidden = 0;
      const visibleData = [];
      rows.forEach((r) => {
        const style = window.getComputedStyle(r);
        if (style.display !== "none") {
          visible++;
          const cells = r.querySelectorAll("td");
          if (cells.length > 3) {
            visibleData.push({
              symbol: cells[0]?.textContent?.trim(),
              direction: cells[1]?.textContent?.trim(),
              system: cells[3]?.textContent?.trim(),
              score: cells[5]?.textContent?.trim(),
            });
          }
        } else {
          hidden++;
        }
      });
      return { visible, hidden, sample: visibleData.slice(0, 10) };
    });
    console.log(
      "\nAfter HC filter click: visible=" +
        filtered.visible +
        " hidden=" +
        filtered.hidden
    );
    console.log("Sample visible rows:");
    filtered.sample.forEach((r) => {
      console.log(
        "  " + (r.symbol || "?") + " " + (r.direction || "?") + " sys=" + (r.system || "?") + " sc=" + (r.score || "?")
      );
    });
  }

  // 5. Check for 404s and resource load failures
  const resources404 = [];
  page.on("response", (resp) => {
    if (resp.status() >= 400) {
      resources404.push(resp.url() + " -> " + resp.status());
    }
  });
  // Trigger a reload to catch resource issues
  await page.reload({ waitUntil: "networkidle", timeout: 30000 });
  await page.waitForTimeout(3000);

  console.log("\n=== RESOURCE ERRORS (4xx/5xx) ===");
  if (resources404.length) {
    resources404.forEach((r) => console.log("  " + r));
  } else {
    console.log("  None caught on reload");
  }

  console.log("\n=== ERROR SUMMARY ===");
  console.log("Page errors:", errors.length);
  errors.forEach((e) => console.log("  -", e));
  console.log("Console errors:", consoleErrors.length);
  consoleErrors.forEach((e) => console.log("  -", e));
  console.log(
    "\nVERDICT:",
    errors.length === 0 ? "PASS (0 JS errors)" : "FAIL (" + errors.length + " JS errors)"
  );

  await browser.close();
  process.exit(errors.length > 0 ? 1 : 0);
})();
