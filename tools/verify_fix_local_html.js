/**
 * verify_fix_local_html.js
 *
 * Loads the live https://findtorontoevents.ca/ but intercepts the HTML
 * response and serves our LOCAL TORONTOEVENTS_ANTIGRAVITY/index.html
 * (which contains the counter-sync fix). All other requests (events.json
 * API, _next assets, etc.) go through to the real site.
 *
 * This lets us verify the fix end-to-end without needing to deploy.
 *
 * Run: node tools/verify_fix_local_html.js
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const URL = 'https://findtorontoevents.ca/';
const LOCAL_HTML = path.join(__dirname, '..', 'TORONTOEVENTS_ANTIGRAVITY', 'index.html');

function readState() {
  return {
    counter: (() => {
      // Find the digit-only glow-text (skip the H1 page title)
      const glows = document.querySelectorAll('.glow-text');
      for (const g of glows) {
        const t = (g.textContent || '').trim();
        if (/^\d+$/.test(t)) return parseInt(t, 10);
      }
      return -1;
    })(),
    visible: (() => {
      const cards = document.querySelectorAll(
        '[class*="glass-panel"]:not(.animate-pulse), [class*="event-card"], [class*="EventCard"]',
      );
      let n = 0;
      for (const c of Array.from(cards)) {
        if (!c.querySelector('h2, h3')) continue;
        if (c.classList.contains('event-card-hidden')) continue;
        const g = c.closest('.group');
        if (g && g.style.display === 'none') continue;
        n++;
      }
      return n;
    })(),
  };
}

(async () => {
  const html = fs.readFileSync(LOCAL_HTML, 'utf8');
  console.log(`Loaded local index.html (${html.length} bytes)`);

  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext();
  const page = await ctx.newPage();

  // Intercept ONLY the top-level navigation to https://findtorontoevents.ca/
  // (the document request). Everything else passes through.
  await page.route('https://findtorontoevents.ca/', async (route) => {
    const req = route.request();
    if (req.resourceType() === 'document') {
      console.log('Intercepted root document — serving local index.html');
      await route.fulfill({
        status: 200,
        contentType: 'text/html; charset=utf-8',
        body: html,
      });
    } else {
      await route.continue();
    }
  });

  const filterLogs = [];
  page.on('console', (msg) => {
    const t = msg.text();
    if (t.includes('[FILTERS]') || t.includes('[DIAGNOSTIC]')) filterLogs.push(t);
  });

  console.log(`Loading ${URL} (with local HTML override)...`);
  await page.goto(URL, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  await page.waitForFunction(() => !!document.getElementById('tbd-toggle'), { timeout: 30_000 }).catch(() => {});
  await page.waitForTimeout(7000);

  console.log('\n── Default state (no filters clicked) ──');
  let s = await page.evaluate(`(${readState.toString()})()`);
  console.log(`  counter=${s.counter}  visible=${s.visible}  match=${s.counter === s.visible ? 'YES ✓' : 'NO ✗'}`);

  // Try clicking the TBD toggle to trigger applyFilters explicitly
  const tbdBtn = page.locator('#tbd-toggle');
  if (await tbdBtn.count()) {
    console.log('\n── Clicking #tbd-toggle ──');
    await tbdBtn.click({ timeout: 5000 }).catch((e) => console.log('  click err:', e.message));
    await page.waitForTimeout(3000);
    s = await page.evaluate(`(${readState.toString()})()`);
    console.log(`  counter=${s.counter}  visible=${s.visible}  match=${s.counter === s.visible ? 'YES ✓' : 'NO ✗'}`);

    // Toggle back
    await tbdBtn.click({ timeout: 5000 }).catch(() => {});
    await page.waitForTimeout(3000);
    s = await page.evaluate(`(${readState.toString()})()`);
    console.log(`  after toggle-back: counter=${s.counter}  visible=${s.visible}  match=${s.counter === s.visible ? 'YES ✓' : 'NO ✗'}`);
  }

  // Try clicking a category button (Music / This Week)
  for (const lab of ['This Week', 'Music', 'Tomorrow']) {
    const btn = page.locator('button').filter({ hasText: new RegExp('^' + lab + '$') }).first();
    if (await btn.count()) {
      console.log(`\n── Clicking "${lab}" ──`);
      await btn.click({ timeout: 5000 }).catch(() => {});
      await page.waitForTimeout(2500);
      s = await page.evaluate(`(${readState.toString()})()`);
      console.log(`  counter=${s.counter}  visible=${s.visible}  match=${s.counter === s.visible ? 'YES ✓' : 'NO ✗'}`);
    }
  }

  console.log(`\nCaptured ${filterLogs.length} relevant console logs:`);
  filterLogs.slice(-25).forEach((l) => console.log('  ' + l));

  await browser.close();
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
