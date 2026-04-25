/**
 * verify_today_dating_fix.js
 *
 * Verifies the Today + Dating filter combo bug fix on findtorontoevents.ca.
 *
 * Loads the live https://findtorontoevents.ca/ but intercepts the doc request
 * and serves our LOCAL TORONTOEVENTS_ANTIGRAVITY/index.html (which contains
 * the recurring-event-dedup + multi-day active-today + 800ms settle fixes).
 * All other requests (events.json, _next assets) pass through to live.
 *
 * Captures EVERY console message + pageerror, categorizes ERROR/WARN/LOG,
 * fails loudly if there are uncaught JS errors.
 *
 * Run: node tools/verify_today_dating_fix.js
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const URL = 'https://findtorontoevents.ca/';
const LOCAL_HTML = path.join(__dirname, '..', 'TORONTOEVENTS_ANTIGRAVITY', 'index.html');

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
    visibleCount: 0,
    visibleTitles: [],
    pastBadgeCount: 0,
  };
}

function readVisibleCards() {
  var cards = document.querySelectorAll(
    '[class*="glass-panel"]:not(.animate-pulse), [class*="event-card"], [class*="EventCard"]'
  );
  var titles = [];
  var pastCount = 0;
  for (var i = 0; i < cards.length; i++) {
    var c = cards[i];
    var titleEl = c.querySelector('h2, h3, [class*="title"], [class*="Title"]');
    if (!titleEl) continue;
    if (c.classList.contains('event-card-hidden')) continue;
    var g = c.closest && c.closest('.group');
    if (g && g.style.display === 'none') continue;
    var t = (titleEl.textContent || '').trim();
    if (!t) continue;
    titles.push(t);
    var txt = (c.textContent || '').toUpperCase();
    if (/\bPAST\b/.test(txt)) pastCount++;
  }
  return { count: titles.length, titles: titles, pastBadgeCount: pastCount };
}

async function tryClickByNames(page, names, label) {
  for (var i = 0; i < names.length; i++) {
    var nm = names[i];
    // role-based first
    try {
      var loc = page.getByRole('button', { name: new RegExp('^' + nm + '$', 'i') });
      if (await loc.count()) {
        await loc.first().click({ timeout: 4000 });
        console.log(`  [${label}] clicked via getByRole(button, /^${nm}$/i)`);
        return nm;
      }
    } catch (e) { /* fall through */ }
    // text-content scan
    try {
      var loc2 = page.locator('button, [role="button"], [role="tab"]').filter({ hasText: new RegExp('^\\s*' + nm + '\\s*$', 'i') }).first();
      if (await loc2.count()) {
        await loc2.click({ timeout: 4000 });
        console.log(`  [${label}] clicked via text scan filter("${nm}")`);
        return nm;
      }
    } catch (e) { /* continue */ }
    // looser includes
    try {
      var loc3 = page.locator('button, [role="button"], [role="tab"]').filter({ hasText: new RegExp(nm, 'i') }).first();
      if (await loc3.count()) {
        await loc3.click({ timeout: 4000 });
        console.log(`  [${label}] clicked via loose contains("${nm}")`);
        return nm;
      }
    } catch (e) { /* continue */ }
  }
  console.log(`  [${label}] NO match for any of: ${names.join(', ')}`);
  return null;
}

(async () => {
  const html = fs.readFileSync(LOCAL_HTML, 'utf8');
  console.log(`Loaded local index.html (${html.length} bytes)`);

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

  console.log(`Loading ${URL} (with local HTML override)...`);
  await page.goto(URL, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  await page.waitForFunction(() => !!document.getElementById('tbd-toggle'), { timeout: 30_000 }).catch(() => {});
  await page.waitForTimeout(7000);

  console.log('\n── Default state (no filters clicked) ──');
  var s = await page.evaluate(`(${readState.toString()})()`);
  var vc = await page.evaluate(`(${readVisibleCards.toString()})()`);
  console.log(`  counter=${s.counter}  visible=${vc.count}  match=${s.counter === vc.count ? 'YES' : 'NO'}  pastBadges=${vc.pastBadgeCount}`);

  console.log('\n── Click "Today" filter ──');
  var todayHit = await tryClickByNames(
    page,
    ['Today', '🔥 Today', '🔥Today', 'Date: Today', 'Tonight', 'TODAY'],
    'Today'
  );
  await page.waitForTimeout(3000);

  console.log('\n── Click "Dating" filter ──');
  // Live site renders this as "💘Dating" (heart emoji glued, no space)
  var datingHit = await tryClickByNames(
    page,
    ['💘Dating', '💘 Dating', 'Dating', 'Categories: Dating', 'Singles', 'Date Night'],
    'Dating'
  );
  await page.waitForTimeout(3000);

  console.log('\n── State after Today + Dating ──');
  s = await page.evaluate(`(${readState.toString()})()`);
  vc = await page.evaluate(`(${readVisibleCards.toString()})()`);
  console.log(`  Today selector matched: ${todayHit || 'NONE'}`);
  console.log(`  Dating selector matched: ${datingHit || 'NONE'}`);
  console.log(`  counter           = ${s.counter}`);
  console.log(`  visible card count= ${vc.count}`);
  console.log(`  match             = ${s.counter === vc.count ? 'YES' : 'NO'}`);
  console.log(`  PAST-badge cards  = ${vc.pastBadgeCount} (expected 0 after fix)`);
  console.log(`  Sample titles (up to 15):`);
  vc.titles.slice(0, 15).forEach((t, i) => console.log(`    ${i + 1}. ${t}`));

  console.log(`\n── Console summary ──`);
  console.log(`  ERRORS: ${errors.length}`);
  console.log(`  WARNS:  ${warns.length}`);
  console.log(`  LOGS:   ${logs.length}`);
  if (errors.length) {
    console.log('\nERRORS:');
    errors.forEach((e) => console.log('  ' + e));
  }
  if (warns.length) {
    console.log('\nWARNS:');
    warns.slice(0, 30).forEach((w) => console.log('  ' + w));
  }
  // Show only filter-related logs to keep output trim
  var relLogs = logs.filter((l) => /\[FILTERS\]|\[DIAGNOSTIC\]/.test(l));
  if (relLogs.length) {
    console.log(`\nRelevant logs (last 25 of ${relLogs.length}):`);
    relLogs.slice(-25).forEach((l) => console.log('  ' + l));
  }

  await browser.close();

  if (errors.length) {
    console.error(`\n!! ${errors.length} JS errors captured — failing loudly.`);
    process.exit(2);
  }
  console.log('\nverify_today_dating_fix: done');
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
