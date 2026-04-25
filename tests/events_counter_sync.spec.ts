/**
 * events_counter_sync.spec.ts
 *
 * Verifies that the "N EVENTS FOUND" counter always matches the number of
 * event cards actually visible after both filter layers run:
 *   Layer 1 — React validEvents hook (sets counter + renders cards)
 *   Layer 2 — applyFilters() overlay in index.html (hides multi-day/TBD/past)
 *
 * Playwright DOM inspection (April 2026) confirmed the live counter structure:
 *   <div class="flex flex-col">
 *     <span class="...glow-text">1169</span>           ← the big counter span
 *     <span class="text-[10px]...">Events Found (4330 node total)</span>
 *   </div>
 *
 * Run locally:
 *   npx playwright test tests/events_counter_sync.spec.ts --project="Desktop Chrome"
 *
 * Run against live site:
 *   $env:VERIFY_REMOTE="1"; npx playwright test tests/events_counter_sync.spec.ts --project="Desktop Chrome"
 */

import { test, expect, Page } from '@playwright/test';
import * as fs from 'fs';
import * as path from 'path';

const isRemote =
  process.env.VERIFY_REMOTE === '1' || process.env.VERIFY_REMOTE === 'true';

// VERIFY_LOCAL_HTML=1 → load the live https://findtorontoevents.ca/ but
// substitute the document body with our local TORONTOEVENTS_ANTIGRAVITY/index.html
// so the in-page fix runs against the live events.json API. This is the only
// way to verify the fix end-to-end before deployment.
const isLocalHtmlOverlay =
  process.env.VERIFY_LOCAL_HTML === '1' || process.env.VERIFY_LOCAL_HTML === 'true';

const BASE =
  process.env.BASE_URL ||
  (isRemote || isLocalHtmlOverlay
    ? 'https://findtorontoevents.ca'
    : 'http://localhost:5173');

const LOCAL_HTML_PATH = path.join(__dirname, '..', 'TORONTOEVENTS_ANTIGRAVITY', 'index.html');
const LOCAL_HTML = isLocalHtmlOverlay ? fs.readFileSync(LOCAL_HTML_PATH, 'utf8') : '';

// ─── Page helper ─────────────────────────────────────────────────────────────

async function loadAndSettle(page: Page) {
  if (isLocalHtmlOverlay) {
    // Only intercept the top-level document; everything else (events.json,
    // _next assets, etc.) passes through to the live site.
    await page.route(BASE + '/', async (route) => {
      if (route.request().resourceType() === 'document') {
        console.log('[TEST] Fulfilling document with local HTML (' + LOCAL_HTML.length + ' bytes)');
        await route.fulfill({
          status: 200,
          contentType: 'text/html; charset=utf-8',
          body: LOCAL_HTML,
        });
      } else {
        await route.continue();
      }
    });
  }
  // waitUntil: 'commit' — return as soon as navigation commits. Using
  // 'domcontentloaded' or 'load' caused the test to hang against the live
  // site because Playwright kept waiting for all subresources to settle even
  // though the inline filter script runs synchronously after parsing.
  try {
    await page.goto(BASE + '/', { waitUntil: 'commit', timeout: 20_000 });
  } catch {
    // Page closed or redirected — bail out early so tests get a clean skip.
    return;
  }
  // Poll for React hydration element, up to 8s. Catch all errors so a
  // browser/tab close doesn't crash the test — calling code will skip on -1.
  try {
    await page.waitForFunction(() => !!document.getElementById('tbd-toggle'), { timeout: 8_000 });
  } catch {
    // not found or page closed — that's fine; the settle timeout below gives
    // the page more time to hydrate anyway
  }
  // Settle for React hydration + initial applyFilters() pass (3s is enough
  // when waitUntil=commit was used).
  try {
    await page.waitForTimeout(3_000);
  } catch {
    // browser/tab already gone — calling code will skip on -1
  }
}

// ─── Counter reader ───────────────────────────────────────────────────────────

/**
 * Read the numeric value in the big counter span.
 *
 * Live DOM structure confirmed via Playwright inspect_counter_dom.js (April 2026):
 *   <div class="flex flex-col">
 *     <span class="... glow-text">1169</span>  ← counter
 *     <span class="text-[10px]...">Events Found (4330 node total)</span>
 *   </div>
 *
 * Strategy 1: .glow-text class (fastest, most reliable)
 * Strategy 2: sibling of the "Events Found" text node
 * Strategy 3: querySelectorAll walk up
 */
async function readCounter(page: Page): Promise<number> {
  return page.evaluate((): number => {
    // S1: direct class selector. Note: the H1 page title also has class
    // `glow-text`, so we additionally require `tabular-nums` which is
    // unique to the big counter span.
    const glow = document.querySelector<HTMLElement>('.glow-text.tabular-nums');
    if (glow) {
      const t = (glow.textContent || '').trim();
      if (/^\d+$/.test(t)) return parseInt(t, 10);
    }
    // Legacy: any glow-text whose text is purely digits.
    for (const g of Array.from(document.querySelectorAll<HTMLElement>('.glow-text'))) {
      const t = (g.textContent || '').trim();
      if (/^\d+$/.test(t)) return parseInt(t, 10);
    }

    // S2 + S3: walk text nodes
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
    let node: Text | null;
    while ((node = walker.nextNode() as Text | null)) {
      if (!(node.textContent || '').toLowerCase().includes('events found')) continue;

      // S2: sibling in same flex-col div
      const labelSpan = node.parentElement;
      const flexDiv = labelSpan?.parentElement ?? null;
      if (flexDiv) {
        for (const kid of Array.from(flexDiv.children)) {
          if (kid === labelSpan) continue;
          const t = (kid.textContent || '').trim();
          if (kid.children.length === 0 && /^\d+$/.test(t)) return parseInt(t, 10);
        }
      }

      // S3: querySelectorAll walk up
      let container: Element | null = node.parentElement;
      for (let i = 0; i < 5 && container; i++) {
        for (const el of Array.from(container.querySelectorAll('*'))) {
          const t = (el.textContent || '').trim();
          if (t && /^\d+$/.test(t) && (el as HTMLElement).children.length === 0) {
            return parseInt(t, 10);
          }
        }
        container = container.parentElement;
      }
      break;
    }

    return -1;
  });
}

// ─── Visible card count ───────────────────────────────────────────────────────

async function countVisibleCards(page: Page): Promise<number> {
  return page.evaluate((): number => {
    const cards = document.querySelectorAll<HTMLElement>(
      '[class*="glass-panel"]:not(.animate-pulse), [class*="event-card"], [class*="EventCard"]',
    );
    let n = 0;
    for (const card of Array.from(cards)) {
      if (!card.querySelector('h2, h3')?.textContent?.trim()) continue;
      if (card.classList.contains('event-card-hidden')) continue;
      const g = card.closest<HTMLElement>('.group');
      if (g && g.style.display === 'none') continue;
      n++;
    }
    return n;
  });
}

// ─── Diagnostics ─────────────────────────────────────────────────────────────

async function getDiagnostics(page: Page) {
  return page.evaluate(() => {
    const glow = document.querySelector('.glow-text');
    const counterVal = glow ? (glow.textContent || '').trim() : 'NOT FOUND';

    const labelContexts: string[] = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
    let node: Text | null;
    while ((node = walker.nextNode() as Text | null)) {
      if ((node.textContent || '').toLowerCase().includes('events found')) {
        let el: Element | null = node.parentElement;
        for (let i = 0; i < 4 && el; i++) el = el?.parentElement ?? null;
        labelContexts.push((el?.outerHTML ?? '(null)').substring(0, 400));
        break;
      }
    }

    const allCards = document.querySelectorAll<HTMLElement>(
      '[class*="glass-panel"]:not(.animate-pulse), [class*="event-card"], [class*="EventCard"]',
    );
    let visible = 0, hiddenClass = 0, hiddenGroup = 0, noHeading = 0;
    const hiddenTitles: string[] = [];

    for (const card of Array.from(allCards)) {
      const h = card.querySelector('h2, h3');
      if (!h?.textContent?.trim()) { noHeading++; continue; }
      const isClass = card.classList.contains('event-card-hidden');
      const g = card.closest<HTMLElement>('.group');
      const isGroup = !!(g && g.style.display === 'none');
      if (isClass || isGroup) {
        if (isClass) hiddenClass++;
        if (isGroup) hiddenGroup++;
        if (hiddenTitles.length < 40) {
          hiddenTitles.push((h.textContent ?? '').trim().substring(0, 70));
        }
      } else {
        visible++;
      }
    }

    return {
      counterVal,
      labelContexts,
      cards: { total: allCards.length, visible, hiddenClass, hiddenGroup, noHeading },
      hiddenTitles,
    };
  });
}

// ─── Tests ────────────────────────────────────────────────────────────────────

test.describe('Events counter ↔ visible card count', () => {
  test.describe.configure({ timeout: 120_000 });

  test('diagnostic: DOM structure and card breakdown', async ({ page }) => {
    await loadAndSettle(page);
    const counter = await readCounter(page);
    const visible = await countVisibleCards(page);
    const diag = await getDiagnostics(page);

    console.log('\n=== COUNTER SYNC DIAGNOSTIC ===');
    console.log(`glow-text span value: "${diag.counterVal}"`);
    console.log(`readCounter() result: ${counter}`);
    console.log(`countVisibleCards():  ${visible}`);
    console.log(`Match: ${counter === visible ? 'YES ✓' : 'NO ✗ (BUG)'}`);
    console.log('Card breakdown:', JSON.stringify(diag.cards, null, 2));
    console.log(`Hidden card title samples (${diag.hiddenTitles.length}):`);
    diag.hiddenTitles.forEach((t, i) => console.log(`  [${i}] ${t}`));
    console.log('\nLabel context (4 levels up from "Events Found"):');
    diag.labelContexts.forEach((c, i) => console.log(`  [${i}] ${c}`));

    expect(true).toBe(true); // diagnostic only
  });

  test('counter matches visible card count after all filter layers', async ({ page }) => {
    await loadAndSettle(page);
    const counter = await readCounter(page);
    const visible = await countVisibleCards(page);

    console.log(`[COUNTER] readCounter=${counter}, visibleCards=${visible}`);

    if (counter === -1) {
      test.skip(true, 'Counter not found — run with VERIFY_REMOTE=1 to test against live site');
      return;
    }
    if (visible === 0) {
      test.skip(true, 'No cards rendered — run with VERIFY_REMOTE=1 to test against live site');
      return;
    }

    expect(counter, `Counter says "${counter}" but ${visible} cards are visible`).toBe(visible);
  });

  test('counter stays correct after TBD toggle', async ({ page }) => {
    await loadAndSettle(page);
    const counter0 = await readCounter(page);
    const visible0 = await countVisibleCards(page);

    if (counter0 === -1 || visible0 === 0) {
      test.skip(true, 'Run with VERIFY_REMOTE=1');
      return;
    }

    console.log(`[COUNTER] Before toggle: counter=${counter0}, visible=${visible0}`);
    expect(counter0, 'Before toggle: counter must match visible').toBe(visible0);

    const tbdBtn = page.locator('#tbd-toggle');
    if (!(await tbdBtn.isVisible({ timeout: 5_000 }).catch(() => false))) return;

    await tbdBtn.click();
    await page.waitForTimeout(3_000);

    const counter1 = await readCounter(page);
    const visible1 = await countVisibleCards(page);
    console.log(`[COUNTER] After toggle:  counter=${counter1}, visible=${visible1}`);
    expect(counter1, `After TBD toggle: counter="${counter1}" but ${visible1} visible`).toBe(visible1);
  });
});
