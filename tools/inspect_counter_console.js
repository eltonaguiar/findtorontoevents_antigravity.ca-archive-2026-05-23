/**
 * Loads live site, captures console logs, dumps counter state at intervals.
 * Run: node tools/inspect_counter_console.js
 */
const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });

  page.on('console', msg => {
    const t = msg.text();
    if (/FILTERS|counter|Counter|EVENTS|events found/i.test(t)) {
      console.log('[CONSOLE]', msg.type(), '|', t);
    }
  });
  page.on('pageerror', err => console.log('[PAGEERROR]', err.message));

  console.log('Loading...');
  await page.goto('https://findtorontoevents.ca/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForFunction(() => !!document.getElementById('tbd-toggle'), { timeout: 25000 }).catch(() => {});

  const snap = async (label) => {
    const r = await page.evaluate(() => {
      const glow = document.querySelector('.glow-text');
      const cards = document.querySelectorAll('[class*="glass-panel"]:not(.animate-pulse), [class*="event-card"], [class*="EventCard"]');
      let visible = 0;
      for (const c of Array.from(cards)) {
        const h = c.querySelector('h2, h3');
        if (!h?.textContent?.trim()) continue;
        if (c.classList.contains('event-card-hidden')) continue;
        const g = c.closest('.group');
        if (g && g.style.display === 'none') continue;
        visible++;
      }
      // glow-text: there can be multiple — find one whose text is purely digits
      let counterTxt = 'NOTFOUND';
      const glows = document.querySelectorAll('.glow-text');
      for (const g of Array.from(glows)) {
        const t = (g.textContent || '').trim();
        if (/^\d+$/.test(t)) { counterTxt = t; break; }
      }
      return { counterTxt, visible, totalCards: cards.length };
    });
    console.log(`[SNAP ${label}] counter=${r.counterTxt} visible=${r.visible} total=${r.totalCards}`);
  };

  await snap('t=0');
  await page.waitForTimeout(2000); await snap('t=2s');
  await page.waitForTimeout(2000); await snap('t=4s');
  await page.waitForTimeout(2000); await snap('t=6s');
  await page.waitForTimeout(3000); await snap('t=9s');
  await page.waitForTimeout(3000); await snap('t=12s');

  await browser.close();
})();
