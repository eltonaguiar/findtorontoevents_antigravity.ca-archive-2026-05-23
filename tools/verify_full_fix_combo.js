/**
 * verify_full_fix_combo.js
 *
 * End-to-end verification of PR #378 + PR #379 combined.
 *  - Intercepts root document → serves LOCAL TORONTOEVENTS_ANTIGRAVITY/index.html
 *    (PR #378: counter sync + recurring-event lookup + multi-day active-today + 800ms delay)
 *  - Intercepts /events.json (and next/events.json) → serves LOCAL events.json
 *    (PR #379: 6× Thursday/Fatsoma → Thursday rewrite, Markham row deleted)
 *
 * Captures all console + pageerror events. Runs 5 scenarios.
 *
 * Run:  node tools/verify_full_fix_combo.js
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const URL = 'https://findtorontoevents.ca/';
const LOCAL_HTML = path.join(__dirname, '..', 'TORONTOEVENTS_ANTIGRAVITY', 'index.html');
const LOCAL_JSON = path.join(__dirname, '..', 'events.json');

const html = fs.readFileSync(LOCAL_HTML, 'utf8');
const json = fs.readFileSync(LOCAL_JSON, 'utf8');

function readState() {
  const cards = document.querySelectorAll(
    '[class*="glass-panel"]:not(.animate-pulse), [class*="event-card"], [class*="EventCard"]',
  );
  let visible = 0;
  let pastBadges = 0;
  const titles = [];
  for (const c of Array.from(cards)) {
    const h = c.querySelector('h2, h3');
    if (!h?.textContent?.trim()) continue;
    if (c.classList.contains('event-card-hidden')) continue;
    const g = c.closest('.group');
    if (g && g.style.display === 'none') continue;
    visible++;
    titles.push(h.textContent.trim().substring(0, 60));
    const txt = (c.textContent || '').toUpperCase();
    if (/\bPAST\b/.test(txt)) pastBadges++;
  }
  let counter = -1;
  const ctr = document.querySelector('.glow-text.tabular-nums');
  if (ctr && /^\d+$/.test((ctr.textContent || '').trim())) counter = parseInt(ctr.textContent.trim(), 10);
  return { counter, visible, pastBadges, titles };
}

async function tryClick(page, names) {
  return await page.evaluate((names) => {
    const cands = Array.from(document.querySelectorAll('button, [role="tab"], a'));
    for (const n of names) {
      const target = n.trim().toLowerCase();
      for (const el of cands) {
        const t = (el.textContent || '').trim().toLowerCase();
        if (t === target) {
          el.click();
          return el.textContent.trim();
        }
      }
    }
    return null;
  }, names);
}

(async () => {
  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext();
  const page = await ctx.newPage();

  const errors = [];
  const warnings = [];
  page.on('console', (m) => {
    const t = m.text();
    if (m.type() === 'error') errors.push(t);
    else if (m.type() === 'warning') warnings.push(t);
  });
  page.on('pageerror', (e) => errors.push('[PAGEERROR] ' + e.message));

  // Doc override
  await page.route('https://findtorontoevents.ca/', async (route) => {
    if (route.request().resourceType() === 'document') {
      await route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: html });
    } else {
      await route.continue();
    }
  });
  // events.json override (both /events.json and /next/events.json)
  await page.route(/\/events\.json(\?.*)?$/, async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: json });
  });

  console.log('Loading with local HTML + local events.json overrides...');
  await page.goto(URL, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  await page.waitForFunction(() => !!document.getElementById('tbd-toggle'), { timeout: 25_000 }).catch(() => {});
  await page.waitForTimeout(8000);

  const reload = async () => {
    await page.reload({ waitUntil: 'domcontentloaded', timeout: 60_000 });
    await page.waitForFunction(() => !!document.getElementById('tbd-toggle'), { timeout: 25_000 }).catch(() => {});
    await page.waitForTimeout(7000);
  };

  // ── Scenario 1: Today + Dating ────────────────────────────────────────
  console.log('\n── S1: Today + Dating ──');
  let t1 = await tryClick(page, ['🔥 Today', 'Today']);
  await page.waitForTimeout(1500);
  let d1 = await tryClick(page, ['💘 Dating', 'Dating']);
  await page.waitForTimeout(3000);
  let s = await page.evaluate(`(${readState.toString()})()`);
  console.log(`  clicked: ${t1}, ${d1}`);
  console.log(`  counter=${s.counter}  visible=${s.visible}  match=${s.counter === s.visible ? 'YES ✓' : 'NO ✗'}  PAST_badges=${s.pastBadges}`);
  console.log(`  sample titles: ${s.titles.slice(0, 5).join(' | ')}`);
  const today_ok = s.counter === s.visible && s.pastBadges === 0;

  // ── Scenario 2: This Week + Dating ────────────────────────────────────
  await reload();
  console.log('\n── S2: This Week + Dating ──');
  let t2 = await tryClick(page, ['This Week', '📅 This Week']);
  await page.waitForTimeout(1500);
  let d2 = await tryClick(page, ['💘 Dating', 'Dating']);
  await page.waitForTimeout(3000);
  s = await page.evaluate(`(${readState.toString()})()`);
  const firstDates_visible = s.titles.some((t) => t.includes('First Dates') && t.includes('Theatre'));
  console.log(`  clicked: ${t2}, ${d2}`);
  console.log(`  counter=${s.counter}  visible=${s.visible}  match=${s.counter === s.visible ? 'YES ✓' : 'NO ✗'}`);
  console.log(`  "First Dates: Theatre Experience" visible: ${firstDates_visible ? 'YES ✓' : 'NO ✗'}`);
  console.log(`  sample titles: ${s.titles.slice(0, 6).join(' | ')}`);
  const week_ok = s.counter === s.visible && firstDates_visible;

  // ── Scenario 3: This Month + Dating  → Sunrise Forgives Apr 30 ────────
  await reload();
  console.log('\n── S3: This Month + Dating → Apr 30 Sunrise Forgives ──');
  let t3 = await tryClick(page, ['This Month', '📅 This Month']);
  await page.waitForTimeout(1500);
  let d3 = await tryClick(page, ['💘 Dating', 'Dating']);
  await page.waitForTimeout(3000);
  s = await page.evaluate(`(${readState.toString()})()`);
  const sunrise_visible = s.titles.some((t) => /Sunrise Forgives/i.test(t));
  console.log(`  clicked: ${t3}, ${d3}`);
  console.log(`  counter=${s.counter}  visible=${s.visible}  match=${s.counter === s.visible ? 'YES ✓' : 'NO ✗'}`);
  console.log(`  "Thursday | Sunrise Forgives | Toronto" visible: ${sunrise_visible ? 'YES ✓' : 'NO ✗'}`);
  const month_ok = s.counter === s.visible && sunrise_visible;

  // ── Scenario 4: Provider filter — Thursday should be unified ──────────
  await reload();
  console.log('\n── S4: Provider filter → Thursday (only one option) ──');
  // Probe the dropdown: count how many options match /thursday/i
  const opts = await page.evaluate(() => {
    const sels = Array.from(document.querySelectorAll('select'));
    for (const sel of sels) {
      const optTexts = Array.from(sel.options).map((o) => o.textContent.trim());
      if (optTexts.some((t) => /thursday/i.test(t))) {
        return { title: sel.title || sel.name || '', options: optTexts };
      }
    }
    return null;
  });
  if (opts) {
    const thurOpts = opts.options.filter((t) => /thursday/i.test(t));
    console.log(`  provider <select> title="${opts.title}"`);
    console.log(`  Thursday-matching options: ${thurOpts.length} → [${thurOpts.join(', ')}]`);
  } else {
    console.log('  (provider <select> not found — user may need different selector)');
  }
  // Try to select the Thursday option
  const sourceSel = await page.evaluate(() => {
    const sels = Array.from(document.querySelectorAll('select'));
    for (const sel of sels) {
      for (const o of sel.options) {
        if (o.textContent.trim() === 'Thursday') {
          sel.value = o.value;
          sel.dispatchEvent(new Event('change', { bubbles: true }));
          return true;
        }
      }
    }
    return false;
  });
  await page.waitForTimeout(3000);
  s = await page.evaluate(`(${readState.toString()})()`);
  console.log(`  selected "Thursday" in dropdown: ${sourceSel ? 'yes' : 'no'}`);
  console.log(`  visible after select: ${s.visible}  counter=${s.counter}`);
  const provider_ok = !!opts && opts.options.filter((t) => /thursday/i.test(t)).length === 1;

  // ── Scenario 5: Markham Community Matched — must NOT be in DOM ────────
  await reload();
  console.log('\n── S5: Markham Community Matched (cancelled) absent ──');
  const markham_in_dom = await page.evaluate(() => {
    return /Markham Community Matched Speed Dating/i.test(document.body.textContent || '');
  });
  console.log(`  "Markham Community Matched Speed Dating" in DOM: ${markham_in_dom ? 'YES ✗ (BUG)' : 'NO ✓'}`);
  const markham_ok = !markham_in_dom;

  // ── Summary ───────────────────────────────────────────────────────────
  console.log('\n=== SUMMARY ===');
  console.log(`  S1 Today+Dating sync + 0 PAST: ${today_ok ? 'PASS' : 'FAIL'}`);
  console.log(`  S2 Week+Dating + Apr 25 visible: ${week_ok ? 'PASS' : 'FAIL'}`);
  console.log(`  S3 Month+Dating + Apr 30 visible: ${month_ok ? 'PASS' : 'FAIL'}`);
  console.log(`  S4 Provider has 1 unified Thursday: ${provider_ok ? 'PASS' : 'FAIL'}`);
  console.log(`  S5 Markham row removed: ${markham_ok ? 'PASS' : 'FAIL'}`);

  console.log(`\n=== JS ERRORS (${errors.length}) ===`);
  errors.slice(0, 15).forEach((e) => console.log('  ' + e.substring(0, 200)));
  console.log(`\n=== WARNINGS (${warnings.length}) ===`);
  warnings.slice(0, 5).forEach((w) => console.log('  ' + w.substring(0, 200)));

  await browser.close();
  process.exit(today_ok && week_ok && month_ok && provider_ok && markham_ok ? 0 : 1);
})().catch((e) => {
  console.error(e);
  process.exit(2);
});
