/**
 * verify_source_filter.js
 *
 * Diagnose two reported UI issues on the LIVE findtorontoevents.ca site:
 *
 *   Problem A — selecting "Source: Thursday" returns 0 results despite
 *               events.json having ~10 fresh Thursday-source events.
 *
 *   Problem B — "This Week" + "Dating" filters do not surface the
 *               2026-04-25 "First Dates: Theatre Experience" Thursday event.
 *
 * Unlike verify_today_dating_fix.js, this script does NOT swap in a local
 * index.html. We hit the live site exactly as a real user would, with
 * cache disabled, so we can see whatever the production bundle actually does.
 *
 * Run: node tools/verify_source_filter.js
 */
const { chromium } = require('playwright');

const URL = 'https://findtorontoevents.ca/';

function readCounter() {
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
    if (c.classList.contains('event-card-hidden')) continue;
    var g = c.closest && c.closest('.group');
    if (g && g.style.display === 'none') continue;
    var t = (titleEl.textContent || '').trim();
    if (!t) continue;
    titles.push(t);
  }
  return { count: titles.length, titles: titles };
}

async function dumpFilterControlDom(page) {
  // Look for anything that looks like a filter region and print outerHTML.
  var candidates = await page.evaluate(() => {
    var out = [];
    var sel = [
      '[class*="filter"]', '[class*="Filter"]',
      '[id*="filter"]', '[id*="Filter"]',
      '[role="combobox"]', '[role="listbox"]',
      'select', '[aria-label*="ource" i]'
    ];
    var seen = new Set();
    sel.forEach(function(s) {
      document.querySelectorAll(s).forEach(function(el) {
        if (seen.has(el)) return;
        seen.add(el);
        var html = el.outerHTML || '';
        // skip multi-source-* stuff (those are per-card aggregators, not the page filter UI)
        if (/multi-source|quickview/i.test(el.className || '')) return;
        if (html.length > 800) html = html.substring(0, 800) + '…[truncated]';
        out.push({
          tag: el.tagName,
          cls: (el.className || '').toString().substring(0, 120),
          id: el.id || '',
          html: html
        });
      });
    });
    return out.slice(0, 40);
  });
  console.log(`  dumpFilterControlDom: ${candidates.length} candidates`);
  candidates.forEach(function(c, i) {
    console.log(`    [${i}] <${c.tag} id="${c.id}" class="${c.cls}">`);
    console.log(`         ${c.html.replace(/\s+/g, ' ').substring(0, 240)}`);
  });
}

async function tryClickByNames(page, names, label) {
  for (var i = 0; i < names.length; i++) {
    var nm = names[i];
    try {
      var loc = page.getByRole('button', { name: new RegExp('^' + nm + '$', 'i') });
      if (await loc.count()) {
        await loc.first().click({ timeout: 4000 });
        console.log(`  [${label}] clicked via getByRole(button, /^${nm}$/i)`);
        return nm;
      }
    } catch (e) { /* fall through */ }
    try {
      var loc2 = page.locator('button, [role="button"], [role="tab"], [role="option"], [role="menuitem"]').filter({ hasText: new RegExp('^\\s*' + nm + '\\s*$', 'i') }).first();
      if (await loc2.count()) {
        await loc2.click({ timeout: 4000 });
        console.log(`  [${label}] clicked via text scan filter("${nm}")`);
        return nm;
      }
    } catch (e) { /* continue */ }
    try {
      var loc3 = page.locator('button, [role="button"], [role="tab"], [role="option"], [role="menuitem"]').filter({ hasText: new RegExp(nm, 'i') }).first();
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
  console.log('Launching headless chromium (cache disabled)...');
  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext({
    bypassCSP: true,
    extraHTTPHeaders: {
      'Cache-Control': 'no-cache, no-store, must-revalidate',
      'Pragma':        'no-cache'
    }
  });
  const page = await ctx.newPage();

  // route-level cache bust on .js/.json/.html so we never get cached bundle
  await page.route('**/*', async (route) => {
    const headers = { ...route.request().headers(), 'cache-control': 'no-cache' };
    await route.continue({ headers });
  });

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

  console.log(`Loading ${URL} ...`);
  await page.goto(URL, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  // hard reload to bust the SW / disk cache one more time
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(10_000);

  // ── 1. fetch events.json from inside the page (Layer-1 verification) ──────
  console.log('\n── Step 1: verify events.json reaches the page ──');
  const liveJsonProbe = await page.evaluate(async () => {
    try {
      const r = await fetch('/events.json?nocache=' + Date.now(), { cache: 'no-store' });
      const data = await r.json();
      const arr = Array.isArray(data) ? data : (data.events || []);
      const thursday = arr.filter(e => /thursday/i.test(String(e.source || '')));
      return {
        total: arr.length,
        thursdayCount: thursday.length,
        thursdaySources: Array.from(new Set(thursday.map(e => e.source))),
        thursdayTitles: thursday.slice(0, 12).map(e => `${e.date && e.date.substring(0,10)}  ${e.title}`)
      };
    } catch (e) {
      return { error: String(e) };
    }
  });
  console.log('  events.json probe:', JSON.stringify(liveJsonProbe, null, 2));

  // ── 2. inspect window.__RAW_EVENTS__ (React state proxy) ──────────────────
  console.log('\n── Step 2: inspect window.__RAW_EVENTS__ ──');
  const rawState = await page.evaluate(() => {
    const re = window.__RAW_EVENTS__;
    if (!re) return { present: false };
    const thursday = re.filter(e => /thursday/i.test(String(e.source || '')));
    const sources = {};
    re.forEach(e => { const s = String(e.source || ''); sources[s] = (sources[s] || 0) + 1; });
    return {
      present: true,
      total: re.length,
      thursdayCount: thursday.length,
      thursdaySources: Array.from(new Set(thursday.map(e => e.source))),
      thursdayTitles: thursday.slice(0, 12).map(e => `${(e.date||'').substring(0,10)}  src='${e.source}'  ${e.title}`),
      uniqueSourceCount: Object.keys(sources).length,
      topSources: Object.entries(sources).sort((a,b)=>b[1]-a[1]).slice(0, 25)
    };
  });
  console.log('  __RAW_EVENTS__:', JSON.stringify(rawState, null, 2));

  // ── 3. dump candidate filter-control DOM ───────────────────────────────────
  console.log('\n── Step 3: dump candidate filter-control DOM ──');
  await dumpFilterControlDom(page);

  // ── 4. try to open & select "Source: Thursday" ─────────────────────────────
  console.log('\n── Step 4: open source filter ──');
  await tryClickByNames(
    page,
    ['Source', 'Sources', 'All Sources', '🔎 Source', 'Source ▾', 'Filter by source'],
    'OpenSource'
  );
  await page.waitForTimeout(800);

  console.log('\n── Step 5a: try selecting "Thursday" via the <select title="Filter by event provider"> ──');
  var thursdayHit = null;
  var providerSelectInfo = await page.evaluate(() => {
    var sels = Array.from(document.querySelectorAll('select'));
    var s = sels.find(s => /provider/i.test(s.title || s.getAttribute('title') || ''));
    if (!s) return { found: false };
    return {
      found: true,
      options: Array.from(s.options).map(o => o.value || o.textContent.trim())
    };
  });
  console.log('  provider <select> info:', JSON.stringify(providerSelectInfo, null, 2));
  if (providerSelectInfo.found) {
    var thursdayOption = providerSelectInfo.options.find(o => /^thursday/i.test(o));
    if (thursdayOption) {
      thursdayHit = await page.evaluate((val) => {
        var sels = Array.from(document.querySelectorAll('select'));
        var s = sels.find(s => /provider/i.test(s.title || s.getAttribute('title') || ''));
        if (!s) return null;
        // find option whose text starts with "Thursday"
        var opt = Array.from(s.options).find(o => /^thursday/i.test(o.value || o.textContent.trim()));
        if (!opt) return null;
        s.value = opt.value;
        s.dispatchEvent(new Event('change', { bubbles: true }));
        s.dispatchEvent(new Event('input', { bubbles: true }));
        return opt.value || opt.textContent.trim();
      }, thursdayOption);
      console.log(`  set provider <select> to: ${thursdayHit}`);
    } else {
      console.log('  no "Thursday" option in provider <select>');
    }
  }

  console.log('\n── Step 5b: also try clicking a "Thursday" button/menu option (in case it is buttonized) ──');
  if (!thursdayHit) {
    thursdayHit = await tryClickByNames(
      page,
      ['Thursday', 'thursday', '📅 Thursday', 'Thursday ', ' Thursday', 'Source: Thursday'],
      'Thursday'
    );
  }
  await page.waitForTimeout(2500);

  console.log('\n── State after Source=Thursday ──');
  var counterA = await page.evaluate(`(${readCounter.toString()})()`);
  var vcA = await page.evaluate(`(${readVisibleCards.toString()})()`);
  console.log(`  Thursday option matched: ${thursdayHit || 'NONE'}`);
  console.log(`  counter            = ${counterA}`);
  console.log(`  visible card count = ${vcA.count}`);
  console.log(`  Sample titles (first 15):`);
  vcA.titles.slice(0, 15).forEach((t, i) => console.log(`    ${i + 1}. ${t}`));

  // ── 6. reset & test "This Week" + "Dating" ────────────────────────────────
  console.log('\n── Step 6: reload page, then click This Week + Dating ──');
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(8000);

  await tryClickByNames(
    page,
    ['This Week', '📆 This Week', '📅 This Week', 'Week', 'This week'],
    'ThisWeek'
  );
  await page.waitForTimeout(1500);
  await tryClickByNames(
    page,
    ['💘Dating', '💘 Dating', 'Dating', 'Categories: Dating'],
    'Dating'
  );
  await page.waitForTimeout(2500);

  var counterB = await page.evaluate(`(${readCounter.toString()})()`);
  var vcB = await page.evaluate(`(${readVisibleCards.toString()})()`);
  var firstDatesVisible = vcB.titles.some(t => /first dates.*theatre|theatre experience/i.test(t));
  console.log(`\n── State after This Week + Dating ──`);
  console.log(`  counter            = ${counterB}`);
  console.log(`  visible card count = ${vcB.count}`);
  console.log(`  "First Dates: Theatre Experience" present? ${firstDatesVisible ? 'YES' : 'NO'}`);
  console.log(`  Sample titles (first 20):`);
  vcB.titles.slice(0, 20).forEach((t, i) => console.log(`    ${i + 1}. ${t}`));

  // ── Console summary + verdict ────────────────────────────────────────────
  console.log(`\n── Console summary ──`);
  console.log(`  ERRORS: ${errors.length}  WARNS: ${warns.length}  LOGS: ${logs.length}`);
  if (errors.length) {
    console.log('\nERRORS:');
    errors.slice(0, 20).forEach((e) => console.log('  ' + e));
  }

  console.log(`\n══════════════════════════════════════════`);
  console.log(`  VERDICT`);
  console.log(`══════════════════════════════════════════`);
  console.log(`  Problem A — Source: Thursday filter`);
  console.log(`    events.json Thursday rows:      ${liveJsonProbe.thursdayCount}`);
  console.log(`    __RAW_EVENTS__ Thursday rows:   ${rawState.thursdayCount}`);
  console.log(`    "Thursday" option clicked?      ${thursdayHit ? 'YES (' + thursdayHit + ')' : 'NO — option not found in UI'}`);
  console.log(`    Visible cards after click:      ${vcA.count}`);
  console.log(`  Problem B — This Week + Dating`);
  console.log(`    "First Dates: Theatre Experience" visible? ${firstDatesVisible ? 'YES' : 'NO'}`);
  console.log(`    Total visible after filters: ${vcB.count}`);

  await browser.close();
  console.log('\nverify_source_filter: done');
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
