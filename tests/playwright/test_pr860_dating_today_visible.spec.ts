/**
 * PR #860 verification spec — "Fix dating 'All Dates' grid hiding today's events
 * that already started".
 *
 * Run:
 *   VERIFY_REMOTE=1 npx playwright test --config=playwright.pr860.config.ts
 */

import { test, expect, Page } from '@playwright/test';

const isRemote =
  process.env.VERIFY_REMOTE === '1' || process.env.VERIFY_REMOTE === 'true';
const BASE =
  process.env.BASE_URL || (isRemote ? 'https://findtorontoevents.ca' : 'http://localhost:5173');
const SITE_PATH = isRemote ? '/' : '/TORONTOEVENTS_ANTIGRAVITY/';

test.describe.configure({ timeout: 180_000 });

async function navigateAndWait(page: Page) {
  await page.goto(BASE + SITE_PATH, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  try {
    await page.waitForFunction(
      () => Array.from(document.querySelectorAll('button')).some(
        (b) => (b.textContent || '').trim() === 'All Dates',
      ),
      { timeout: 30_000 },
    );
  } catch {/* hydration may have failed */}
  await page.waitForTimeout(3500);
}

async function clickChipByText(page: Page, text: string): Promise<boolean> {
  return page.evaluate((t: string) => {
    const btns = Array.from(document.querySelectorAll('button'));
    for (const b of btns) {
      if ((b.textContent || '').trim() === t) {
        (b as HTMLButtonElement).click();
        return true;
      }
    }
    return false;
  }, text);
}

test.describe('PR #860 — Dating today-already-started visibility', () => {
  test('All Dates filter renders today dating events whose start is in the past', async ({ page }) => {
    test.skip(!isRemote, 'Requires VERIFY_REMOTE=1 — production has the React bundle');

    await navigateAndWait(page);

    const html = await page.content();
    expect(html, 'PR #860 fix marker missing in deployed HTML').toContain('2026-05-07 fix');
    expect(html, '__torTodayKey helper missing').toContain('__torTodayKey');
    expect(html, '__bumpMs helper missing').toContain('__bumpMs');

    const clicked = await clickChipByText(page, 'All Dates');
    expect(clicked, '"All Dates" chip not clickable').toBe(true);
    await page.waitForTimeout(2500);

    const summary = await page.evaluate(() => {
      const raw = (window as any).__RAW_EVENTS__ || [];
      const now = new Date();
      const torKey = (d: Date) => {
        try {
          return d.toLocaleDateString('en-CA', { timeZone: 'America/Toronto' });
        } catch {
          return d.toISOString().slice(0, 10);
        }
      };
      const today = torKey(now);
      const isDating = (e: any) =>
        Array.isArray(e?.categories) &&
        e.categories.map((c: any) => String(c).toLowerCase()).includes('dating');

      const todayDating = raw.filter((e: any) => {
        const raw0 = e?.date || e?.start_date || e?.startDate;
        if (!raw0) return false;
        const d = new Date(String(raw0));
        if (isNaN(d.getTime())) return false;
        return torKey(d) === today && isDating(e);
      });

      const cards = document.querySelectorAll<HTMLElement>(
        '[class*="glass-panel"]:not(.animate-pulse), [class*="event-card"], [class*="EventCard"]',
      );
      const visibleTitles: string[] = [];
      cards.forEach((c) => {
        if (c.classList.contains('event-card-hidden')) return;
        const grp = c.closest<HTMLElement>('.group');
        if (grp && grp.style.display === 'none') return;
        const h = c.querySelector('h2, h3');
        const t = (h?.textContent || '').trim();
        if (t) visibleTitles.push(t);
      });

      const todayDatingTitles = new Set(todayDating.map((e: any) => (e?.title || '').trim()));
      const visibleTodayDating = visibleTitles.filter((t) => todayDatingTitles.has(t));

      return {
        rawTotal: raw.length,
        todayKey: today,
        todayDatingCount: todayDating.length,
        visibleCardCount: visibleTitles.length,
        visibleTodayDatingCount: visibleTodayDating.length,
      };
    });

    console.log('\n=== PR #860 verification summary ===');
    console.log(`  Today (Toronto): ${summary.todayKey}`);
    console.log(`  __RAW_EVENTS__ total: ${summary.rawTotal}`);
    console.log(`  Today dating events in raw: ${summary.todayDatingCount}`);
    console.log(`  Visible cards in grid: ${summary.visibleCardCount}`);
    console.log(`  Visible today-dating cards: ${summary.visibleTodayDatingCount}`);

    expect(
      summary.visibleTodayDatingCount,
      `Expected >=1 today-dating card visible under "All Dates" but got ${summary.visibleTodayDatingCount}`,
    ).toBeGreaterThan(0);
  });
});
