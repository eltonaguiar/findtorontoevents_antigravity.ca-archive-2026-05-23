import { test, expect } from '@playwright/test';

test.describe('Audit Dashboard - Copy Trader Picks Inspection', () => {

  test('verify copy trader picks appear on active picks page', async ({ page }) => {
    // Go to main audit dashboard
    await page.goto('https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/audit/', {
      waitUntil: 'networkidle',
      timeout: 30000
    });

    // Take screenshot of initial load
    await page.screenshot({ path: 'tests/screenshots/audit_main_load.png', fullPage: false });

    // Check page loaded
    const title = await page.title();
    console.log('Page title:', title);

    // Look for active picks section
    const bodyText = await page.textContent('body');

    // Check for copy trader related content
    const hasCopyTrader = bodyText?.includes('copy_hl_') ||
                          bodyText?.includes('copy_trader') ||
                          bodyText?.includes('Copy Trader') ||
                          bodyText?.includes('copy trader');
    console.log('Has copy trader content:', hasCopyTrader);

    const hasClone = bodyText?.includes('clone_hl_') ||
                     bodyText?.includes('clone_') ||
                     bodyText?.includes('Clone') ||
                     bodyText?.includes('reverse engineer');
    console.log('Has clone/reverse-engineered content:', hasClone);

    // Count pick cards or rows
    const pickCards = await page.locator('[class*="pick"], [class*="card"], [class*="trade"], [class*="signal"]').count();
    console.log('Pick/card elements found:', pickCards);

    // Look for strategy names
    const strategyElements = await page.locator('text=/copy_hl_|copy_okx|copy_bybit|clone_hl_/').count();
    console.log('Copy trader strategy elements:', strategyElements);

    // Look for symbols commonly traded by copy traders
    const symbols = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'HYPEUSDT'];
    for (const sym of symbols) {
      const count = await page.locator(`text=${sym}`).count();
      if (count > 0) console.log(`  ${sym}: ${count} occurrences`);
    }

    // Check for system names in any system list/manifest
    const systemNames = await page.locator('text=/copy_trader_intel|copy_trader_clones|copy_trader_highscore/').count();
    console.log('Copy trader system entries:', systemNames);

    // Take screenshot of active picks area
    await page.screenshot({ path: 'tests/screenshots/audit_active_picks.png', fullPage: true });

    // Log all visible text that mentions copy/clone for debugging
    const allText = bodyText || '';
    const copyMentions = allText.match(/copy[_\s]?(trader|hl_|okx|bybit|bitget|intel|clone)[^\n]{0,100}/gi);
    if (copyMentions) {
      console.log('Copy trader mentions found:');
      for (const m of copyMentions.slice(0, 10)) {
        console.log('  ', m.trim().substring(0, 120));
      }
    } else {
      console.log('NO copy trader mentions found in page text');
    }

    const cloneMentions = allText.match(/clone[_\s]?(hl_|strategy|pick|reverse)[^\n]{0,100}/gi);
    if (cloneMentions) {
      console.log('Clone/reverse-engineer mentions found:');
      for (const m of cloneMentions.slice(0, 10)) {
        console.log('  ', m.trim().substring(0, 120));
      }
    }
  });

  test('check funds.html Copy Traders tab', async ({ page }) => {
    await page.goto('https://findtorontoevents.ca/audit/funds.html', {
      waitUntil: 'networkidle',
      timeout: 30000
    });

    await page.screenshot({ path: 'tests/screenshots/funds_initial.png', fullPage: false });

    // Click Copy Traders tab if it exists
    const copyTab = page.locator('text=/Copy Trader/i').first();
    if (await copyTab.isVisible()) {
      await copyTab.click();
      await page.waitForTimeout(3000);
      await page.screenshot({ path: 'tests/screenshots/funds_copy_traders_tab.png', fullPage: true });
      console.log('Copy Traders tab clicked and screenshot taken');

      // Check for portfolio data
      const tabContent = await page.textContent('body');
      const hasPortfolio = tabContent?.includes('Hyperliquid') || tabContent?.includes('hyperliquid');
      const hasOKX = tabContent?.includes('OKX');
      const hasBybit = tabContent?.includes('Bybit');
      console.log('Portfolio sources visible - HL:', hasPortfolio, 'OKX:', hasOKX, 'Bybit:', hasBybit);

      // Check for "No copy trader data" message
      const noData = tabContent?.includes('No copy trader data');
      console.log('Shows "no data" message:', noData);

      // Check for trade counts
      const trades = tabContent?.match(/\d+ trades/g);
      if (trades) console.log('Trade counts found:', trades.slice(0, 5));

      // Check for high-score picks
      const highScore = tabContent?.includes('high') && tabContent?.includes('score');
      console.log('Has high-score section:', highScore);
    } else {
      console.log('Copy Traders tab NOT found');
      // List all tabs
      const tabs = await page.locator('[role="tab"], .tab, [class*="tab"]').allTextContents();
      console.log('Available tabs:', tabs);
    }
  });

  test('verify dashboard_payload.json has copy trader systems', async ({ page }) => {
    const response = await page.goto(
      'https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/audit_trail/data/dashboard_payload.json',
      { timeout: 15000 }
    );

    const json = await response?.json();
    if (json) {
      const systems = json.systems || json.system_summary || {};
      const copyTraderSystems = Object.keys(systems).filter(k =>
        k.includes('copy_trader') || k.includes('clone')
      );
      console.log('Copy trader systems in payload:', copyTraderSystems);

      for (const sys of copyTraderSystems) {
        const data = systems[sys];
        console.log(`  ${sys}: ${data?.total_picks || data?.pick_count || '?'} picks, WR: ${data?.win_rate || '?'}%`);
      }

      // Check active picks
      const activePicks = json.active_picks || [];
      const copyPicks = activePicks.filter((p: any) =>
        p?.strategy?.includes('copy_') || p?.strategy?.includes('clone_') ||
        p?.source_system?.includes('copy_trader')
      );
      console.log(`Active picks total: ${activePicks.length}, Copy trader: ${copyPicks.length}`);
    }
  });

  test('verify alpha engine active_picks.json has copy trader picks', async ({ page }) => {
    const response = await page.goto(
      'https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/alpha_engine/data/active_picks.json',
      { timeout: 15000 }
    );

    const picks = await response?.json();
    if (Array.isArray(picks)) {
      const copy = picks.filter((p: any) => p?.strategy?.includes('copy_hl_'));
      const clone = picks.filter((p: any) => p?.strategy?.includes('clone_'));
      const alpha = picks.filter((p: any) => !p?.strategy?.includes('copy_') && !p?.strategy?.includes('clone_'));

      console.log(`Alpha engine active_picks.json:`);
      console.log(`  Total: ${picks.length}`);
      console.log(`  Copy trader picks: ${copy.length}`);
      console.log(`  Clone strategy picks: ${clone.length}`);
      console.log(`  Alpha engine picks: ${alpha.length}`);

      // Sample copy trader picks
      for (const p of copy.slice(0, 3)) {
        console.log(`  [COPY] ${p.symbol} ${p.direction} @ ${p.entry_price} | ${p.strategy}`);
      }
      for (const p of clone.slice(0, 3)) {
        console.log(`  [CLONE] ${p.symbol} ${p.direction} @ ${p.entry_price} | ${p.strategy}`);
      }

      expect(copy.length).toBeGreaterThan(0);
      expect(clone.length).toBeGreaterThan(0);
    }
  });
});
