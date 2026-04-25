/**
 * verify_counter_sync.js
 *
 * Lightweight Playwright verification against live site:
 * - Reads the visible event-card count after overlay filters
 * - Reads the displayed big counter (.glow-text)
 * - Verifies parity before and after clicking TBD toggle
 *
 * Exit code:
 * - 0 if counter matches visible cards in all checked states
 * - 1 if mismatch detected
 */

const { chromium } = require('playwright');

function parseIntSafe(value, fallback = -1) {
  const n = parseInt(String(value || '').trim(), 10);
  return Number.isFinite(n) ? n : fallback;
}

async function readCounter(page) {
  return await page.evaluate(() => {
    // Find the specific counter near "Events Found", not the page-title glow-text.
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
    let node;
    while ((node = walker.nextNode())) {
      const txt = (node.textContent || '').toLowerCase();
      if (!txt.includes('events found')) continue;

      const label = node.parentElement;
      const flex = label ? label.parentElement : null;
      if (flex) {
        for (const kid of Array.from(flex.children)) {
          if (kid === label) continue;
          const t = (kid.textContent || '').trim();
          if (kid.children.length === 0 && /^\d+$/.test(t)) return parseInt(t, 10);
        }
      }
      break;
    }

    return -1;
  });
}

async function countVisibleCards(page) {
  return await page.evaluate(() => {
    const cards = document.querySelectorAll('[class*="glass-panel"]:not(.animate-pulse), [class*="event-card"], [class*="EventCard"]');
    let n = 0;
    for (const card of Array.from(cards)) {
      if (!card.querySelector('h2, h3') || !(card.querySelector('h2, h3').textContent || '').trim()) continue;
      if (card.classList.contains('event-card-hidden')) continue;
      const group = card.closest('.group');
      if (group && group.style.display === 'none') continue;
      n++;
    }
    return n;
  });
}

async function clickTodayFilter(page) {
  const clicked = await page.evaluate(() => {
    const buttons = Array.from(document.querySelectorAll('button'));
    for (const btn of buttons) {
      const text = (btn.textContent || '').toLowerCase();
      if (text.includes('today')) {
        btn.click();
        return true;
      }
    }
    return false;
  });
  return clicked;
}

async function main() {
  const url = process.env.VERIFY_REMOTE_URL || 'https://findtorontoevents.ca/';
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  let failed = false;

  try {
    console.log('[VERIFY] Loading:', url);
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForFunction(() => !!document.getElementById('tbd-toggle'), { timeout: 15000 }).catch(() => {});
    await page.waitForTimeout(5000);

    const counter0 = parseIntSafe(await readCounter(page));
    const visible0 = parseIntSafe(await countVisibleCards(page));
    console.log(`[VERIFY] Default filters: counter=${counter0}, visible=${visible0}`);
    if (counter0 !== visible0) {
      console.log('[VERIFY][FAIL] Mismatch on default filters.');
      failed = true;
    }

    // Test the user-reported scenario: Today filter
    const todayClicked = await clickTodayFilter(page);
    if (todayClicked) {
      await page.waitForTimeout(2500);
      const counterToday = parseIntSafe(await readCounter(page));
      const visibleToday = parseIntSafe(await countVisibleCards(page));
      console.log(`[VERIFY] Today filter: counter=${counterToday}, visible=${visibleToday}`);
      if (counterToday !== visibleToday) {
        console.log('[VERIFY][FAIL] Mismatch on Today filter.');
        failed = true;
      }
    } else {
      console.log('[VERIFY] Today button not found; skipped Today-specific check.');
    }

    const tbd = await page.$('#tbd-toggle');
    if (tbd) {
      await tbd.click().catch(() => {});
      await page.waitForTimeout(3000);

      const counter1 = parseIntSafe(await readCounter(page));
      const visible1 = parseIntSafe(await countVisibleCards(page));
      console.log(`[VERIFY] After TBD toggle: counter=${counter1}, visible=${visible1}`);
      if (counter1 !== visible1) {
        console.log('[VERIFY][FAIL] Mismatch after TBD toggle.');
        failed = true;
      }
    } else {
      console.log('[VERIFY] TBD toggle not found; skipped post-toggle check.');
    }

    if (failed) {
      console.log('[VERIFY] RESULT: FAIL');
      process.exitCode = 1;
    } else {
      console.log('[VERIFY] RESULT: PASS');
      process.exitCode = 0;
    }
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error('[VERIFY][ERROR]', err);
  process.exit(1);
});
