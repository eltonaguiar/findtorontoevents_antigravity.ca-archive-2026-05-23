import { test, expect } from '@playwright/test';

/**
 * Ghost Card Test: Validates that event card titles are visible
 * without requiring hover on findtorontoevents.ca
 *
 * Root cause: applyThumbnails() was changing card body from flex-direction:column
 * to flex-direction:row, causing line-clamp-2 titles to collapse to zero width.
 */

const SITES = [
  'https://findtorontoevents.ca/',
  'https://tdotevent.ca/',
];

for (const siteUrl of SITES) {
  const siteName = new URL(siteUrl).hostname;

  test.describe(`Ghost Card Fix - ${siteName}`, () => {

    test('event cards should show visible titles without hover', async ({ page }) => {
      await page.goto(siteUrl, { waitUntil: 'networkidle', timeout: 30000 });

      // Wait for events to load (React hydration + events.json fetch)
      await page.waitForTimeout(8000);

      // Wait for the events-loaded class to appear on body
      await page.waitForSelector('body.events-loaded', { timeout: 15000 }).catch(() => {
        console.log('events-loaded class not found, events may still be loading');
      });

      // Find all glass-panel cards (real event cards, not skeletons)
      const cards = await page.$$('[class*="glass-panel"]:not(.animate-pulse)');
      console.log(`Found ${cards.length} event cards on ${siteName}`);
      expect(cards.length).toBeGreaterThan(0);

      // Check that at least some cards have visible title text
      let visibleTitleCount = 0;
      let checkedCount = 0;
      const maxCheck = Math.min(cards.length, 12); // Check first 12 cards

      for (let i = 0; i < maxCheck; i++) {
        const card = cards[i];
        const titleEl = await card.$('h3, h2, [class*="title"]');
        if (!titleEl) continue;

        checkedCount++;
        const titleText = await titleEl.textContent();
        const boundingBox = await titleEl.boundingBox();

        if (boundingBox && boundingBox.width > 10 && boundingBox.height > 5) {
          visibleTitleCount++;
          console.log(`  Card ${i}: Title "${titleText?.substring(0, 40)}..." visible (${boundingBox.width}x${boundingBox.height})`);
        } else {
          console.log(`  Card ${i}: Title "${titleText?.substring(0, 40)}..." GHOST (${boundingBox?.width}x${boundingBox?.height})`);
        }
      }

      console.log(`\nResults: ${visibleTitleCount}/${checkedCount} cards have visible titles`);

      // At least 80% of cards should have visible titles
      const visibilityRate = visibleTitleCount / checkedCount;
      expect(visibilityRate).toBeGreaterThan(0.8);
    });

    test('card body should not have flex-direction: row', async ({ page }) => {
      await page.goto(siteUrl, { waitUntil: 'networkidle', timeout: 30000 });
      await page.waitForTimeout(8000);

      // Check that applyThumbnails hasn't set flex-direction: row on card bodies
      const brokenCards = await page.$$eval(
        '[class*="glass-panel"]:not(.animate-pulse) div[style*="flex-direction: row"]',
        (elements) => elements.length
      );

      console.log(`Cards with flex-direction:row on body: ${brokenCards}`);
      // After fix, this should be 0
      expect(brokenCards).toBe(0);
    });

    test('take before/after screenshots', async ({ page }) => {
      await page.goto(siteUrl, { waitUntil: 'networkidle', timeout: 30000 });
      await page.waitForTimeout(8000);

      // Full page screenshot
      await page.screenshot({
        path: `test-results/ghost-cards-${siteName}-full.png`,
        fullPage: false,
      });

      // Scroll to events grid and screenshot
      const grid = await page.$('#events-grid, [class*="grid"][class*="gap"]');
      if (grid) {
        await grid.scrollIntoViewIfNeeded();
        await page.waitForTimeout(1000);
        await page.screenshot({
          path: `test-results/ghost-cards-${siteName}-grid.png`,
          fullPage: false,
        });
      }

      // Screenshot individual cards
      const cards = await page.$$('[class*="glass-panel"]:not(.animate-pulse)');
      for (let i = 0; i < Math.min(cards.length, 4); i++) {
        await cards[i].screenshot({
          path: `test-results/ghost-cards-${siteName}-card-${i}.png`,
        });
      }
    });
  });
}
