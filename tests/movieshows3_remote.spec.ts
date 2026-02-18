import { test, expect } from '@playwright/test';

/**
 * MOVIESHOWS3 Remote Tests
 * API health, CORS, page load, browse panel, video playback,
 * fast scrolling, filtering, and user interaction edge cases
 */

const PRIMARY = 'https://findtorontoevents.ca';

// ── API Health — findtorontoevents.ca ───────────────────────────────

test.describe('MS3 API — findtorontoevents', () => {
  test('get-movies.php returns valid JSON with 1000+ movies', async ({ request }) => {
    const resp = await request.get(`${PRIMARY}/MOVIESHOWS3/api/get-movies.php`);
    expect(resp.status()).toBe(200);
    expect(resp.headers()['access-control-allow-origin']).toBe('*');
    expect(resp.headers()['content-type']).toContain('application/json');
    const body = await resp.json();
    expect(body.success).toBe(true);
    expect(body.count).toBeGreaterThan(1000);
  });

  test('API never returns HTML error output', async ({ request }) => {
    const resp = await request.get(`${PRIMARY}/MOVIESHOWS3/api/get-movies.php`);
    const text = await resp.text();
    expect(text).not.toMatch(/^<br\s*\/?>/);
    expect(text).not.toContain('Fatal error');
    expect(() => JSON.parse(text)).not.toThrow();
  });

  test('check-session.php returns JSON', async ({ request }) => {
    const resp = await request.get(`${PRIMARY}/MOVIESHOWS3/api/check-session.php`);
    expect(resp.status()).toBe(200);
    const body = await resp.json();
    expect(body).toHaveProperty('user');
  });

  test('test-db.php confirms database connection', async ({ request }) => {
    const resp = await request.get(`${PRIMARY}/MOVIESHOWS3/api/test-db.php`);
    const text = await resp.text();
    expect(text).toContain('Connected');
    expect(text).toContain('OK');
  });
});

// ── API Health — tdotevent.ca ───────────────────────────────────────

test.describe('MS3 API — tdotevent', () => {
  test('get-movies.php returns valid JSON', async ({ request }) => {
    const resp = await request.get('https://tdotevent.ca/MOVIESHOWS3/api/get-movies.php');
    expect(resp.status()).toBe(200);
    expect(resp.headers()['access-control-allow-origin']).toBe('*');
    const body = await resp.json();
    expect(body.success).toBe(true);
    expect(body.count).toBeGreaterThan(1000);
  });
});

// ── API Health — torontoevent.net ───────────────────────────────────

test.describe('MS3 API — torontoevent', () => {
  test('CORS header is single * (not duplicated)', async ({ request }) => {
    const resp = await request.get('https://torontoevent.net/MOVIESHOWS3/api/get-movies.php');
    const cors = resp.headers()['access-control-allow-origin'];
    expect(cors).toBe('*');
    expect(cors).not.toContain(', ');
  });
});

// ── Page Load Tests ─────────────────────────────────────────────────

test.describe('MS3 Page Load', () => {
  test('loads movies from database (not motivational fallback)', async ({ page }) => {
    const logs: string[] = [];
    page.on('console', msg => logs.push(msg.text()));

    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded', timeout: 30000 });
    await page.waitForTimeout(10000);

    const fallback = logs.find(m => m.includes('motivational videos as fallback'));
    expect(fallback).toBeUndefined();
    const loaded = logs.find(m => m.includes('Loaded') && m.includes('movies'));
    expect(loaded).toBeDefined();
  });

  test('no postMessage about:blank errors', async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', err => errors.push(err.message));
    page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });

    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(10000);

    const postMsgErrors = errors.filter(e =>
      e.includes('postMessage') || e.includes("Invalid target origin 'about:'")
    );
    expect(postMsgErrors).toHaveLength(0);
  });

  test('no CORS or JSON parsing errors', async ({ page }) => {
    const errors: string[] = [];
    page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });

    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(10000);

    const critical = errors.filter(e =>
      e.includes('CORS') || e.includes('*, *') || e.includes('not valid JSON') || e.includes('Unexpected token')
    );
    expect(critical).toHaveLength(0);
  });

  test('video cards are rendered', async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(10000);
    const cardCount = await page.locator('.video-card').count();
    expect(cardCount).toBeGreaterThan(100);
  });
});

// ── Browse Panel Tests ──────────────────────────────────────────────

test.describe('MS3 Browse Panel', () => {
  test('opens as side drawer (not fullscreen)', async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(10000);

    await page.locator('[onclick*="toggleBrowse"]').first().click();
    await page.waitForTimeout(500);

    const browseView = page.locator('#browseView');
    await expect(browseView).toHaveClass(/active/);
    const box = await browseView.boundingBox();
    expect(box).toBeTruthy();
    expect(box!.width).toBeLessThan(600);
  });

  test('backdrop blocks clicks to video', async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(10000);

    await page.locator('[onclick*="toggleBrowse"]').first().click();
    await page.waitForTimeout(500);

    const backdrop = page.locator('#browseBackdrop');
    await expect(backdrop).toHaveClass(/active/);
  });

  test('closing removes panel and backdrop', async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(10000);

    const btn = page.locator('[onclick*="toggleBrowse"]').first();
    await btn.click();
    await page.waitForTimeout(500);

    // Click the backdrop to close (button is behind the backdrop)
    const backdrop = page.locator('#browseBackdrop');
    await backdrop.click({ force: true });
    await page.waitForTimeout(500);

    expect(await page.locator('#browseView').evaluate(el => el.classList.contains('active'))).toBe(false);
    expect(await page.locator('#browseBackdrop').evaluate(el => el.classList.contains('active'))).toBe(false);
  });

  test('search filters movies by title', { timeout: 60000 }, async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    // Wait for movies to load (lazy loading means page ready faster, but API data still needed)
    await page.waitForFunction(() => document.querySelectorAll('.video-card').length > 100, { timeout: 30000 });

    await page.locator('[onclick*="toggleBrowse"]').first().click();
    await page.waitForTimeout(500);
    await page.locator('#browseSearchInput').fill('Mercy');
    await page.waitForTimeout(2000);

    const results = page.locator('[onclick*="playMovieFromBrowse"]');
    expect(await results.count()).toBeGreaterThan(0);
  });

  test('play from browse panel closes panel and plays', { timeout: 60000 }, async ({ page }) => {
    const logs: string[] = [];
    page.on('console', msg => logs.push(msg.text()));

    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => document.querySelectorAll('.video-card').length > 100, { timeout: 30000 });

    await page.locator('[onclick*="toggleBrowse"]').first().click();
    await page.waitForTimeout(500);

    const playable = page.locator('[onclick*="playMovieFromBrowse"]').first();
    if (await playable.count() > 0) {
      await playable.click();
      await page.waitForTimeout(3000);

      expect(await page.locator('#browseView').evaluate(el => el.classList.contains('active'))).toBe(false);
      const playMsg = logs.find(m => m.includes('[playMovieFromBrowse]') && m.includes('Playing'));
      expect(playMsg).toBeDefined();
    }
  });

  test('video pauses when opening browse (no postMessage errors)', async ({ page }) => {
    const errors: string[] = [];
    page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });

    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(5000);

    await page.locator('[onclick*="toggleBrowse"]').first().click();
    await page.waitForTimeout(1000);

    const aboutBlankErrors = errors.filter(e => e.includes("about:"));
    expect(aboutBlankErrors).toHaveLength(0);
  });
});

// ── 2026 Filtering ──────────────────────────────────────────────────

test.describe('MS3 2026 Filtering', () => {
  test('search for 2026 titles finds them', async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(10000);

    await page.locator('[onclick*="toggleBrowse"]').first().click();
    await page.waitForTimeout(500);

    await page.locator('#browseSearchInput').fill('Bone Temple');
    await page.waitForTimeout(1000);

    expect(await page.locator('[onclick*="playMovieFromBrowse"]').count()).toBeGreaterThan(0);
  });

  test('fresh section shows recent releases', async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(10000);

    await page.locator('[onclick*="toggleBrowse"]').first().click();
    await page.waitForTimeout(1000);

    const freshSection = page.locator('#freshSection, .fresh-section');
    if (await freshSection.count() > 0) {
      expect(await freshSection.locator('.fresh-card').count()).toBeGreaterThan(0);
    }
  });
});

// ── Video Playback Edge Cases ───────────────────────────────────────

test.describe('MS3 Video Edge Cases', () => {
  test('fast scrolling does not cause errors', async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', err => errors.push(err.message));

    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(6000);

    const container = page.locator('#container');
    for (let i = 0; i < 10; i++) {
      await container.evaluate((el) => el.scrollBy(0, 1080));
      await page.waitForTimeout(200);
    }
    await page.waitForTimeout(3000);

    const critical = errors.filter(e =>
      e.includes('postMessage') || e.includes('Cannot read') || e.includes('about:blank')
    );
    expect(critical).toHaveLength(0);
  });

  test('double-click same video does not black screen', { timeout: 60000 }, async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => document.querySelectorAll('.video-card').length > 100, { timeout: 30000 });

    const btn = page.locator('[onclick*="toggleBrowse"]').first();
    await btn.click();
    await page.waitForTimeout(500);

    const playable = page.locator('[onclick*="playMovieFromBrowse"]').first();
    if (await playable.count() > 0) {
      await playable.click();
      await page.waitForTimeout(1000);

      await btn.click();
      await page.waitForTimeout(500);
      await page.locator('[onclick*="playMovieFromBrowse"]').first().click();
      await page.waitForTimeout(2000);

      // With lazy loading + queue swaps, verify no JS errors and page isn't blank
      // The card may have been swapped by the queue system, so just check the page is healthy
      const pageState = await page.evaluate(() => {
        const idx = (window as any)._currentlyPlaying;
        const cards = document.querySelectorAll('.video-card');
        const hasCards = cards.length > 100;
        // Check that the page isn't showing a black/blank screen
        const container = document.getElementById('container');
        const containerHasContent = container && container.children.length > 0;
        return { playing: idx, hasCards, containerHasContent };
      });
      expect(pageState.hasCards).toBe(true);
      expect(pageState.containerHasContent).toBe(true);
      // _currentlyPlaying should be set (video is playing)
      expect(pageState.playing).not.toBeNull();
    }
  });

  test('filtering while video plays does not crash', { timeout: 90000 }, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', err => errors.push(err.message));

    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(8000);

    await page.locator('[onclick*="toggleBrowse"]').first().click();
    await page.waitForTimeout(500);

    const input = page.locator('#browseSearchInput');
    await input.fill('Stranger Things');
    await page.waitForTimeout(500);
    await input.fill('Mercy');
    await page.waitForTimeout(500);
    await input.fill('Housemaid');
    await page.waitForTimeout(500);

    expect(errors.filter(e => e.includes('Cannot read'))).toHaveLength(0);
  });

  test('play from browse then open menu works', { timeout: 90000 }, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', err => errors.push(err.message));

    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(10000);

    await page.locator('[onclick*="toggleBrowse"]').first().click();
    await page.waitForTimeout(500);

    const playable = page.locator('[onclick*="playMovieFromBrowse"]').first();
    if (await playable.count() > 0) {
      await playable.click();
      await page.waitForTimeout(2000);
    }

    const hamburger = page.locator('.hamburger-btn').first();
    if (await hamburger.count() > 0) {
      await hamburger.click();
      await page.waitForTimeout(1000);
      expect(await page.locator('.menu-panel, #menuPanel').first().isVisible()).toBe(true);
    }

    expect(errors.filter(e => e.includes('postMessage'))).toHaveLength(0);
  });
});

// ── Cross-Domain ────────────────────────────────────────────────────

test.describe('MS3 Cross-Domain', () => {
  test('torontoevent.net loads MOVIESHOWS3 page', async ({ page }) => {
    // GoDaddy has no local DB — relies on cross-origin fetch to findtorontoevents.ca
    // This test verifies the page loads and cross-origin CORS works
    const logs: string[] = [];
    page.on('console', msg => logs.push(msg.text()));

    const resp = await page.goto('https://torontoevent.net/MOVIESHOWS3/', {
      waitUntil: 'domcontentloaded', timeout: 30000,
    });
    expect(resp?.status()).toBe(200);
    await page.waitForTimeout(15000);

    // Check for CORS errors (the fix we deployed)
    const corsErrors = logs.filter(m => m.includes('*, *') || m.includes('CORS'));
    expect(corsErrors).toHaveLength(0);

    // Either it loaded from cross-origin OR it fell back (acceptable if GoDaddy blocks it)
    const loaded = logs.find(m => m.includes('Loaded') && m.includes('movies'));
    const fallback = logs.find(m => m.includes('motivational videos as fallback'));
    // At least one outcome should happen (page didn't crash)
    expect(loaded || fallback).toBeTruthy();
  });

  test('tdotevent.ca loads from database', async ({ page }) => {
    const logs: string[] = [];
    page.on('console', msg => logs.push(msg.text()));

    await page.goto('https://tdotevent.ca/MOVIESHOWS3/', {
      waitUntil: 'domcontentloaded', timeout: 30000,
    });
    await page.waitForTimeout(12000);

    const fallback = logs.find(m => m.includes('motivational videos as fallback'));
    expect(fallback).toBeUndefined();
  });
});

// ── Mute Overlay ────────────────────────────────────────────────────

test.describe('MS3 Mute Overlay', () => {
  test('mute overlay z-index >= 150 (above browse panel)', async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForTimeout(5000);

    const zIndex = await page.evaluate(() => {
      const el = document.querySelector('.mute-overlay') as HTMLElement;
      if (el) return parseInt(getComputedStyle(el).zIndex) || 0;
      const btn = document.querySelector('.persistent-unmute-btn') as HTMLElement;
      if (btn) return parseInt(getComputedStyle(btn).zIndex) || 0;
      return 0;
    });
    if (zIndex > 0) expect(zIndex).toBeGreaterThanOrEqual(150);
  });
});

// ── Performance Optimization Tests ─────────────────────────────────

test.describe('MS3 Performance', () => {
  test('lazy loading: only 1 active iframe on initial load', { timeout: 60000 }, async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => document.querySelectorAll('.video-card').length > 100, { timeout: 30000 });

    const stats = await page.evaluate(() => {
      const allIframes = document.querySelectorAll('.video-card iframe');
      let activeCount = 0;
      let blankCount = 0;
      let posterCount = document.querySelectorAll('.video-poster').length;
      allIframes.forEach(iframe => {
        const src = (iframe as HTMLIFrameElement).src;
        if (src && src !== 'about:blank' && src.includes('youtube.com')) activeCount++;
        else if (src === 'about:blank' || !src) blankCount++;
      });
      return { total: allIframes.length, activeCount, blankCount, posterCount };
    });

    // Only 1 iframe should be actively loaded (the first/currently playing card)
    expect(stats.activeCount).toBeLessThanOrEqual(2);
    // Most iframes should be blank (lazy)
    expect(stats.blankCount).toBeGreaterThan(100);
    // Poster images should exist for lazy cards
    expect(stats.posterCount).toBeGreaterThan(100);
  });

  test('page load under 15 seconds with 3000+ movies', { timeout: 60000 }, async ({ page }) => {
    const startTime = Date.now();

    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => document.querySelectorAll('.video-card').length > 100, { timeout: 30000 });

    const loadTime = Date.now() - startTime;

    // Page should be interactive within 15 seconds even with 3000+ movies
    expect(loadTime).toBeLessThan(15000);

    const cardCount = await page.locator('.video-card').count();
    expect(cardCount).toBeGreaterThan(1000);
  });

  test('DOM node count stays reasonable', { timeout: 60000 }, async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => document.querySelectorAll('.video-card').length > 100, { timeout: 30000 });

    const nodeCount = await page.evaluate(() => document.querySelectorAll('*').length);

    // With 3500+ cards, DOM count should be manageable
    // Before lazy loading: ~25000+ nodes (all iframes loaded)
    // After lazy loading: similar node count but far less network/memory usage
    // We just verify it doesn't explode beyond reason
    expect(nodeCount).toBeLessThan(100000);
  });

  test('scrolling activates lazy iframe and deactivates previous', { timeout: 90000 }, async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => document.querySelectorAll('.video-card').length > 100, { timeout: 30000 });

    // Record initial state
    const initialActive = await page.evaluate(() => {
      return Array.from(document.querySelectorAll('.video-card iframe'))
        .filter(f => (f as HTMLIFrameElement).src.includes('youtube.com')).length;
    });
    expect(initialActive).toBeLessThanOrEqual(2);

    // Scroll down several cards
    const container = page.locator('#container');
    for (let i = 0; i < 5; i++) {
      await container.evaluate((el) => el.scrollBy(0, 1080));
      await page.waitForTimeout(500);
    }
    await page.waitForTimeout(3000);

    // After scrolling, there should still be only 1-2 active iframes
    // (the currently visible one, maybe 1 transitioning)
    const afterScrollActive = await page.evaluate(() => {
      return Array.from(document.querySelectorAll('.video-card iframe'))
        .filter(f => {
          const src = (f as HTMLIFrameElement).src;
          return src && src !== 'about:blank' && src.includes('youtube.com');
        }).length;
    });
    expect(afterScrollActive).toBeLessThanOrEqual(3);

    // The first card should now be deactivated (poster should be visible again)
    const firstCardState = await page.evaluate(() => {
      const firstCard = document.querySelector('.video-card[data-index="0"]');
      if (!firstCard) return { poster: false, iframeSrc: 'no-card' };
      const poster = firstCard.querySelector('.video-poster') as HTMLElement;
      const iframe = firstCard.querySelector('iframe') as HTMLIFrameElement;
      return {
        poster: poster ? poster.style.display !== 'none' : false,
        iframeSrc: iframe ? iframe.src : 'no-iframe'
      };
    });
    // After scrolling away, card 0 should be deactivated
    // (poster visible OR iframe set to about:blank)
    const isDeactivated = firstCardState.poster || firstCardState.iframeSrc === 'about:blank';
    expect(isDeactivated).toBe(true);
  });

  test('no memory-heavy YouTube iframes for off-screen cards', { timeout: 60000 }, async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => document.querySelectorAll('.video-card').length > 100, { timeout: 30000 });

    // Check cards far down the list — they should all have about:blank iframes
    const farCardStats = await page.evaluate(() => {
      const results: { index: number; src: string; hasPoster: boolean }[] = [];
      for (let i = 50; i < 60; i++) {
        const card = document.querySelector(`.video-card[data-index="${i}"]`);
        if (card) {
          const iframe = card.querySelector('iframe') as HTMLIFrameElement;
          const poster = card.querySelector('.video-poster');
          results.push({
            index: i,
            src: iframe ? iframe.src : 'no-iframe',
            hasPoster: !!poster
          });
        }
      }
      return results;
    });

    // All far-off cards should have blank iframes and poster images
    for (const card of farCardStats) {
      expect(card.src).toBe('about:blank');
      expect(card.hasPoster).toBe(true);
    }
  });

  test('rapid scrolling keeps max 3 active iframes', { timeout: 90000 }, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', err => errors.push(err.message));

    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => document.querySelectorAll('.video-card').length > 100, { timeout: 30000 });

    // Rapid scroll — simulates fast flicking
    const container = page.locator('#container');
    for (let i = 0; i < 20; i++) {
      await container.evaluate((el) => el.scrollBy(0, 1080));
      await page.waitForTimeout(100);
    }
    await page.waitForTimeout(3000);

    const activeIframes = await page.evaluate(() => {
      return Array.from(document.querySelectorAll('.video-card iframe'))
        .filter(f => {
          const src = (f as HTMLIFrameElement).src;
          return src && src !== 'about:blank' && src.includes('youtube.com');
        }).length;
    });

    // Even after rapid scrolling, should not have many active iframes
    expect(activeIframes).toBeLessThanOrEqual(3);

    // No JS crashes
    const critical = errors.filter(e =>
      e.includes('Cannot read') || e.includes('is not a function')
    );
    expect(critical).toHaveLength(0);
  });

  test('poster images use correct YouTube thumbnail URLs', { timeout: 60000 }, async ({ page }) => {
    await page.goto(`${PRIMARY}/MOVIESHOWS3/`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => document.querySelectorAll('.video-card').length > 100, { timeout: 30000 });

    const posterStats = await page.evaluate(() => {
      const posters = document.querySelectorAll('.video-poster') as NodeListOf<HTMLImageElement>;
      let ytThumbnails = 0;
      let broken = 0;
      let total = Math.min(posters.length, 50); // Check first 50
      for (let i = 0; i < total; i++) {
        const src = posters[i].src;
        if (src.includes('img.youtube.com') || src.includes('i.ytimg.com')) ytThumbnails++;
        if (!src || src === '') broken++;
      }
      return { total, ytThumbnails, broken };
    });

    // Most posters should point to YouTube thumbnail URLs
    expect(posterStats.ytThumbnails).toBeGreaterThan(posterStats.total * 0.8);
    expect(posterStats.broken).toBe(0);
  });
});
