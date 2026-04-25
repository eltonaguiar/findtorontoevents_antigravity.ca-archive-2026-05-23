/**
 * verify_thursday_visible.js
 *
 * Verifies the new Thursday scraper events (10 rows merged via PR #373 onto main)
 * are visible on findtorontoevents.ca through:
 *   - Today + Dating
 *   - This Week + Dating  (must show "Thursday | Sunrise Forgives" on 2026-04-30)
 *   - This Month + Dating (must show "Thursday | Sunrise Forgives" on 2026-04-30)
 *
 * Strategy:
 *   - Intercept root document → serve LOCAL TORONTOEVENTS_ANTIGRAVITY/index.html
 *     (so we test the latest counter-sync + recurring-event-prefer-future +
 *      multi-day-active-today fixes that are not yet on the live site).
 *   - Intercept events.json → serve raw.githubusercontent.com/.../main/events.json
 *     so we get the fresh 10 Thursday rows even before CDN refresh.
 *   - Capture all console + pageerror messages.
 *
 * Run: node tools/verify_thursday_visible.js
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const https = require('https');

const URL = 'https://findtorontoevents.ca/';
const LOCAL_HTML = path.join(__dirname, '..', 'TORONTOEVENTS_ANTIGRAVITY', 'index.html');
const RAW_EVENTS_JSON = 'https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/events.json';
const TARGET_TITLE_FRAGMENT = 'Sunrise Forgives';
const TARGET_DATE = '2026-04-30';

function fetchText(url) {
  return new Promise((resolve, reject) => {
    const req = https.get(url, { headers: { 'User-Agent': 'verify-thursday/1.0' } }, (res) => {
      if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location) {
        return resolve(fetchText(res.headers.location));
      }
      if (res.statusCode !== 200) {
        return reject(new Error(`HTTP ${res.statusCode} for ${url}`));
      }
      const chunks = [];
      res.on('data', (c) => chunks.push(c));
      res.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
    });
    req.on('error', reject);
    req.setTimeout(30000, () => req.destroy(new Error('timeout')));
  });
}

function readState() {
  return {
    counter: (() => {
      var sel = document.querySelector('.glow-text.tabular-nums');
      if (sel) {
        var t = (sel.textContent || '').trim();
        if (/^\d+$/.test(t)) return parseInt(t, 10);
      }
      var glows = document.querySelectorAll('.glow-text');
      for (var i = 0; i < glows.length; i++) {
        var tt = (glows[i].textContent || '').trim();
        if (/^\d+$/.test(tt)) return parseInt(tt, 10);
      }
      return -1;
    })(),
  };
}

function readVisibleCards() {
  var cards = document.querySelectorAll(
    '[class*="glass-panel"]:not(.animate-pulse), [class*="event-card"], [class*="EventCard"]'
  );
  var titles = [];
  for (var i = 0; i < cards.length; i++) {
    var c = cards[i];
    var titleEl = c.querySelector('h2, h3, [class*="title"], [class*="Title"]');
    if (!titleEl) continue;
    if (c.classList && c.classList.contains('event-card-hidden')) continue;
    var g = c.closest && c.closest('.group');
    if (g && g.style && g.style.display === 'none') continue;
    // Check ancestor chain for display:none
    var hidden = false;
    for (var p = c; p; p = p.parentElement) {
      if (!p || !p.style) break;
      if (p.style.display === 'none' || p.style.visibility === 'hidden') {
        hidden = true; break;
      }
    }
    if (hidden) continue;
    var t = (titleEl.textContent || '').trim();
    if (!t) continue;
    titles.push(t);
  }
  // Dedupe (cards may have nested matches)
  var seen = {};
  var uniq = [];
  for (var j = 0; j < titles.length; j++) {
    if (!seen[titles[j]]) { seen[titles[j]] = 1; uniq.push(titles[j]); }
  }
  return { count: uniq.length, titles: uniq };
}

function dumpFilterButtonDom() {
  var btns = document.querySelectorAll('button, [role="button"], [role="tab"]');
  var out = [];
  for (var i = 0; i < btns.length; i++) {
    var b = btns[i];
    var t = (b.textContent || '').trim();
    if (!t || t.length > 60) continue;
    out.push(t);
  }
  return out;
}

async function tryClickByNames(page, names, label) {
  for (var i = 0; i < names.length; i++) {
    var nm = names[i];
    var esc = nm.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    try {
      var loc = page.getByRole('button', { name: new RegExp('^\\s*' + esc + '\\s*$', 'i') });
      var n = await loc.count();
      if (n > 0) {
        try {
          await loc.first().click({ timeout: 4000 });
          console.log(`  [${label}] clicked via getByRole(button, /^${nm}$/i)  [count=${n}]`);
          return nm;
        } catch (clickErr) {
          console.log(`  [${label}] getByRole found ${n} but click failed: ${clickErr.message}`);
        }
      }
    } catch (e) { /* fall through */ }
    try {
      var loc2 = page.locator('button, [role="button"], [role="tab"]').filter({ hasText: new RegExp('^\\s*' + esc + '\\s*$', 'i') }).first();
      if (await loc2.count()) {
        try {
          await loc2.click({ timeout: 4000 });
          console.log(`  [${label}] clicked via text scan filter("${nm}")`);
          return nm;
        } catch (clickErr) {
          console.log(`  [${label}] text scan found but click failed: ${clickErr.message}`);
        }
      }
    } catch (e) { /* continue */ }
    try {
      var loc3 = page.locator('button, [role="button"], [role="tab"]').filter({ hasText: new RegExp(esc, 'i') }).first();
      if (await loc3.count()) {
        try {
          await loc3.click({ timeout: 4000 });
          console.log(`  [${label}] clicked via loose contains("${nm}")`);
          return nm;
        } catch (clickErr) {
          console.log(`  [${label}] loose contains found but click failed: ${clickErr.message}`);
        }
      }
    } catch (e) { /* continue */ }
    // Last resort: locate via raw DOM eval and click
    try {
      var dispatched = await page.evaluate((needle) => {
        var btns = document.querySelectorAll('button, [role="button"], [role="tab"]');
        for (var i = 0; i < btns.length; i++) {
          var t = (btns[i].textContent || '').replace(/\s+/g, ' ').trim();
          if (t.toLowerCase() === needle.toLowerCase() || t.toLowerCase().indexOf(needle.toLowerCase()) !== -1) {
            btns[i].click();
            return t;
          }
        }
        return null;
      }, nm);
      if (dispatched) {
        console.log(`  [${label}] clicked via raw DOM eval (matched "${dispatched}")`);
        return nm;
      }
    } catch (e) { /* continue */ }
  }
  console.log(`  [${label}] NO match for any of: ${names.join(', ')}`);
  return null;
}

async function clearFilters(page) {
  // Try a few common reset labels; if nothing matches, reload
  var resetCandidates = ['Clear filters', 'Clear', 'Reset', 'Reset filters', 'All', '🔄 Reset'];
  for (var i = 0; i < resetCandidates.length; i++) {
    var nm = resetCandidates[i];
    try {
      var loc = page.locator('button, [role="button"]').filter({ hasText: new RegExp('^\\s*' + nm + '\\s*$', 'i') }).first();
      if (await loc.count()) {
        await loc.click({ timeout: 2000 });
        console.log(`  [reset] clicked "${nm}"`);
        await page.waitForTimeout(1500);
        return true;
      }
    } catch (e) { /* keep trying */ }
  }
  console.log('  [reset] no Clear/Reset button — reloading page');
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => !!document.getElementById('tbd-toggle'), { timeout: 30_000 }).catch(() => {});
  // Wait for Dating chip to be rendered (proxy for full hydration)
  await page.locator('button, [role="button"]').filter({ hasText: /Dating/i }).first().waitFor({ state: 'visible', timeout: 15_000 }).catch(() => {});
  await page.waitForTimeout(7000);
  return false;
}

async function runScenario(page, label, filterClicks) {
  console.log(`\n══ Scenario ${label} ══`);
  var matched = {};
  for (var i = 0; i < filterClicks.length; i++) {
    var fc = filterClicks[i];
    // Wait for the candidate button to actually be present in DOM before clicking,
    // otherwise after a reload the Dating chip may not have rendered yet.
    var primary = fc.candidates[0];
    try {
      await page.locator('button, [role="button"], [role="tab"]').filter({ hasText: new RegExp(primary.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i') }).first().waitFor({ state: 'visible', timeout: 8000 });
    } catch (e) { /* fall through to tryClickByNames which will retry candidates */ }
    var hit = await tryClickByNames(page, fc.candidates, fc.label);
    matched[fc.label] = hit;
    if (!hit) {
      // dump current button labels so we can diagnose
      var avail = await page.evaluate(`(${dumpFilterButtonDom.toString()})()`);
      console.log(`  [${fc.label}] available filter-like labels NOW:`);
      avail.filter((t) => /Today|Tomorrow|Week|Month|Date|All|Dating|Music|Reset/i.test(t)).slice(0, 20).forEach((t) => console.log('     · ' + JSON.stringify(t)));
    }
    await page.waitForTimeout(3000);
  }
  var s = await page.evaluate(`(${readState.toString()})()`);
  var vc = await page.evaluate(`(${readVisibleCards.toString()})()`);
  var hasTarget = vc.titles.some((t) => t.indexOf(TARGET_TITLE_FRAGMENT) !== -1);
  var thursdayPrefixCount = vc.titles.filter((t) => /^Thursday\b/i.test(t) || /^\s*Thursday\b/i.test(t)).length;

  console.log(`  Filter matches: ${JSON.stringify(matched)}`);
  console.log(`  counter           = ${s.counter}`);
  console.log(`  visible cards     = ${vc.count}`);
  console.log(`  counter==visible? = ${s.counter === vc.count ? 'YES' : 'NO'}`);
  console.log(`  '${TARGET_TITLE_FRAGMENT}' visible? = ${hasTarget ? 'YES' : 'NO'}`);
  console.log(`  Thursday-prefixed visible titles = ${thursdayPrefixCount}`);
  console.log(`  Sample visible titles (up to 12):`);
  vc.titles.slice(0, 12).forEach((t, idx) => console.log(`    ${idx + 1}. ${t}`));
  return { label, matched, counter: s.counter, visible: vc.count, hasTarget, thursdayPrefixCount, titles: vc.titles };
}

(async () => {
  if (!fs.existsSync(LOCAL_HTML)) {
    console.error(`LOCAL_HTML not found: ${LOCAL_HTML}`);
    process.exit(1);
  }
  const html = fs.readFileSync(LOCAL_HTML, 'utf8');
  console.log(`Loaded local index.html (${html.length} bytes)`);

  console.log(`Fetching fresh events.json from raw.githubusercontent.com (origin/main)...`);
  let eventsJson;
  try {
    eventsJson = await fetchText(RAW_EVENTS_JSON);
    console.log(`  events.json: ${eventsJson.length} bytes`);
    // Sanity: look for our target title
    if (eventsJson.indexOf(TARGET_TITLE_FRAGMENT) === -1) {
      console.warn(`  WARN: '${TARGET_TITLE_FRAGMENT}' not found in fetched events.json`);
    } else {
      console.log(`  OK: '${TARGET_TITLE_FRAGMENT}' present in fetched events.json`);
    }
  } catch (e) {
    console.error(`Failed to fetch events.json: ${e.message}`);
    process.exit(1);
  }

  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext();
  const page = await ctx.newPage();

  const errors = [];
  const warns = [];
  const logs = [];

  page.on('console', (msg) => {
    var entry = '[' + msg.type() + '] ' + msg.text();
    if (msg.type() === 'error') errors.push(entry);
    else if (msg.type() === 'warning') warns.push(entry);
    else logs.push(entry);
  });
  page.on('pageerror', (err) => {
    errors.push('[pageerror] ' + (err && err.stack ? err.stack : String(err)));
  });

  // Intercept root document AND events.json
  await page.route('**/*', async (route) => {
    const req = route.request();
    const url = req.url();
    // Root document → serve local html
    if (url === URL || url === 'https://findtorontoevents.ca' || url === 'https://findtorontoevents.ca/index.html') {
      if (req.resourceType() === 'document') {
        await route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: html });
        return;
      }
    }
    // events.json (any cache-bust query, any host on this domain) → serve fresh json from raw.githubusercontent
    if (/findtorontoevents\.ca\/events\.json(?:\?.*)?$/.test(url) || /\/events\.json(?:\?.*)?$/.test(url)) {
      await route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: eventsJson });
      return;
    }
    await route.continue();
  });

  console.log(`\nLoading ${URL} ...`);
  await page.goto(URL, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  await page.waitForFunction(() => !!document.getElementById('tbd-toggle'), { timeout: 30_000 }).catch(() => {});
  await page.waitForTimeout(7000);

  console.log('\n── Default state ──');
  let s0 = await page.evaluate(`(${readState.toString()})()`);
  let vc0 = await page.evaluate(`(${readVisibleCards.toString()})()`);
  console.log(`  counter=${s0.counter}  visible=${vc0.count}  match=${s0.counter === vc0.count ? 'YES' : 'NO'}`);

  // Dump filter-button labels once for the record
  let buttonLabels = await page.evaluate(`(${dumpFilterButtonDom.toString()})()`);
  // Filter to short, plausible filter chip labels
  let filterLikely = buttonLabels.filter((t) => /Today|Week|Month|Tonight|Tomorrow|Date|Free|Music|Dating|Sport|Family|Comedy|Art|Food|Festival|Nightlife|Pride|Tech|Outdoor|Theatre|Singles|Movie|Romance|Date Night|Reset|Clear|All/i.test(t)).slice(0, 40);
  console.log(`\nLikely filter labels (${filterLikely.length}):`);
  filterLikely.forEach((t) => console.log('  - ' + JSON.stringify(t)));

  // Scenario A: Today + Dating
  const A = await runScenario(page, 'A: Today + Dating', [
    { label: 'Today', candidates: ['🔥 Today', '🔥Today', 'Today', 'TODAY', 'Tonight'] },
    { label: 'Dating', candidates: ['💘 Dating', '💘Dating', 'Dating', 'Date Night', 'Singles'] },
  ]);

  await clearFilters(page);

  // Scenario B: This Week + Dating  (click Dating FIRST so it's stable, then Week)
  const B = await runScenario(page, 'B: This Week + Dating', [
    { label: 'Dating', candidates: ['💘 Dating', '💘Dating', 'Dating', 'Date Night', 'Singles'] },
    { label: 'Week', candidates: ['📅 This Week', 'This Week', '📅This Week', 'Week', 'This week'] },
  ]);

  await clearFilters(page);

  // Scenario C: This Month + Dating  (Dating first, then Month — same reasoning)
  const C = await runScenario(page, 'C: This Month + Dating', [
    { label: 'Dating', candidates: ['💘 Dating', '💘Dating', 'Dating', 'Date Night', 'Singles'] },
    { label: 'Month', candidates: ['📅 This Month', 'This Month', '📅This Month', 'Month', 'This month'] },
  ]);

  console.log('\n══ Summary ══');
  [A, B, C].forEach((r) => {
    console.log(`  ${r.label}: counter=${r.counter} visible=${r.visible} ` +
      `match=${r.counter === r.visible ? 'Y' : 'N'} ` +
      `apr30Visible=${r.hasTarget ? 'Y' : 'N'} ` +
      `thursdayPrefixCount=${r.thursdayPrefixCount} ` +
      `filterMatched=${JSON.stringify(r.matched)}`);
  });

  console.log(`\nConsole: ERRORS=${errors.length} WARNS=${warns.length} LOGS=${logs.length}`);
  if (errors.length) {
    console.log('\nERRORS:');
    errors.slice(0, 30).forEach((e) => console.log('  ' + e));
  }
  if (warns.length) {
    console.log('\nWARNS (first 10):');
    warns.slice(0, 10).forEach((w) => console.log('  ' + w));
  }

  await browser.close();

  // Pass condition: C ('This Month') must show Apr 30 because Apr 30 is in April.
  // B ('This Week') only includes Apr 30 if today is in the same Sun-Sat (or Mon-Sun)
  // calendar week as Apr 30. If today is Apr 24 (Fri) the current week is Apr 19-25
  // (Sun-Sat) or Apr 20-26 (Mon-Sun) — Apr 30 is NEXT week. So B not having Apr 30
  // is the correct calendar behavior, not a bug.
  const today = new Date();
  const apr30 = new Date('2026-04-30T11:00:00Z');
  const daysAway = Math.round((apr30 - today) / 86400000);
  const apr30InCurrentWeek = daysAway <= (6 - today.getUTCDay()); // crude Sun-Sat estimate
  console.log(`\n(today=${today.toISOString().slice(0,10)}, Apr30 is ${daysAway} days away, expectedInCurrentWeek=${apr30InCurrentWeek})`);

  if (!C.hasTarget) {
    console.error(`\n!! Apr 30 visibility in 'This Month' FAILED — C.apr30=${C.hasTarget}`);
    process.exit(2);
  }
  if (apr30InCurrentWeek && !B.hasTarget) {
    console.error(`\n!! Apr 30 should be in This Week but is missing — B.apr30=${B.hasTarget}`);
    process.exit(2);
  }
  if (!apr30InCurrentWeek) {
    console.log(`\nNote: Apr 30 is NOT in current Sun-Sat week — B not showing it is calendar-correct.`);
  }
  console.log('\nverify_thursday_visible: PASS (Apr 30 visible in This Month + Dating)');
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
