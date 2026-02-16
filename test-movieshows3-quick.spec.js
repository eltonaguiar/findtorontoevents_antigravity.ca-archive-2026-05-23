const { test, expect } = require('@playwright/test');

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';

test.describe('MOVIESHOWS3 Quick Provider Check', () => {

  test('comprehensive provider badge scan', async ({ page }) => {
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(10000);

    // Scroll down past hero to trigger lazy loading of browse grid
    await page.evaluate(() => window.scrollTo(0, 1200));
    await page.waitForTimeout(3000);

    // Check ALL provider badges across the entire DOM
    const fullScan = await page.evaluate(() => {
      const allBadgeContainers = document.querySelectorAll('.provider-badges');
      const allBadges = document.querySelectorAll('.provider-badge');

      // Group badges by their parent structure
      const badgesByParent = {};
      allBadges.forEach(badge => {
        const card = badge.closest('.movie-card');
        const title = card?.querySelector('.movie-card-title')?.textContent?.trim() || 'non-card-context';
        if (!badgesByParent[title]) badgesByParent[title] = [];
        badgesByParent[title].push({
          name: badge.alt || badge.title || '',
          src: badge.src || '',
          visible: badge.offsetParent !== null,
          w: badge.offsetWidth,
          h: badge.offsetHeight
        });
      });

      // Check movie cards specifically
      const movieCards = document.querySelectorAll('.movie-card');
      const cardDetails = Array.from(movieCards).slice(0, 30).map(card => {
        const title = card.querySelector('.movie-card-title')?.textContent?.trim() || '';
        const badges = card.querySelectorAll('.provider-badge');
        return {
          title,
          providers: Array.from(badges).map(b => b.alt || b.title || ''),
          badgeCount: badges.length
        };
      });

      // Check browse grid items (non-card containers)
      const browseItems = document.querySelectorAll('.browse-item, .grid-item, .content-item, [class*="browse"]');

      // Check what sections/views exist
      const sections = {
        heroSection: !!document.querySelector('.hero, .spotlight, .featured, .hero-section'),
        browseGrid: !!document.querySelector('.browse-grid, .movie-grid, .content-grid, [class*="grid"]'),
        scrollRows: document.querySelectorAll('.scroll-row, .row, [class*="row"]').length,
        allSections: Array.from(document.querySelectorAll('[class*="section"], [class*="row"], [class*="grid"]')).map(el => el.className).slice(0, 20)
      };

      // Get the full page structure
      const mainContent = document.querySelector('main, #app, #root, .app, body');
      const topLevelDivs = mainContent ? Array.from(mainContent.children).map(el => ({
        tag: el.tagName,
        id: el.id,
        class: el.className?.toString()?.substring(0, 100),
        childCount: el.children?.length || 0
      })) : [];

      return {
        totalBadgeContainers: allBadgeContainers.length,
        totalBadges: allBadges.length,
        badgesByParent: Object.entries(badgesByParent).slice(0, 20).map(([title, badges]) => ({
          title,
          count: badges.length,
          providers: badges.map(b => b.name)
        })),
        movieCardCount: movieCards.length,
        cardsWithBadges: cardDetails.filter(c => c.badgeCount > 0).length,
        cardDetails: cardDetails.slice(0, 30),
        sections,
        topLevelDivs: topLevelDivs.slice(0, 15),
        browseItemCount: browseItems.length
      };
    });

    console.log('\n=== COMPREHENSIVE PROVIDER BADGE SCAN ===\n');
    console.log(`Total .provider-badges containers: ${fullScan.totalBadgeContainers}`);
    console.log(`Total .provider-badge images: ${fullScan.totalBadges}`);
    console.log(`Movie cards found: ${fullScan.movieCardCount}`);
    console.log(`Cards with provider badges: ${fullScan.cardsWithBadges}`);

    console.log('\n--- Badges grouped by movie title ---');
    fullScan.badgesByParent.forEach(item => {
      console.log(`  "${item.title}": ${item.count} badges [${item.providers.join(', ')}]`);
    });

    console.log('\n--- Movie card details (first 30) ---');
    fullScan.cardDetails.forEach(card => {
      if (card.badgeCount > 0) {
        console.log(`  [HAS BADGES] "${card.title}": ${card.providers.join(', ')}`);
      } else {
        console.log(`  [NO BADGES]  "${card.title}"`);
      }
    });

    console.log('\n--- Page sections ---');
    console.log(JSON.stringify(fullScan.sections, null, 2));
    console.log('\n--- Top level structure ---');
    fullScan.topLevelDivs.forEach(d => console.log(`  <${d.tag} id="${d.id}" class="${d.class}"> (${d.childCount} children)`));

    await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/movieshows3-scrolled-grid.png', fullPage: false });
  });

  test('search for specific movies using JavaScript evaluate', async ({ page }) => {
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(10000);

    // Use JavaScript to directly manipulate search instead of clicking
    const searchResults = await page.evaluate(() => {
      const titles = [
        'The Wrecking Crew', 'Conclave', 'Wicked', 'Moana 2', 'Gladiator II',
        'The Brutalist', 'Nosferatu', 'Anora', 'Flow', 'September 5'
      ];

      // Find the search input and its event handlers
      const searchInput = document.querySelector('input[type="search"], input[type="text"], .search-input, #search, [placeholder*="earch"]');
      const searchInfo = searchInput ? {
        found: true,
        type: searchInput.type,
        placeholder: searchInput.placeholder,
        id: searchInput.id,
        className: searchInput.className
      } : { found: false };

      // Look at all provider badges in the DOM
      const allBadges = document.querySelectorAll('.provider-badge');
      const providerMap = {};
      allBadges.forEach(badge => {
        const card = badge.closest('.movie-card, [class*="card"], [class*="item"]');
        const titleEl = card?.querySelector('.movie-card-title, [class*="title"]');
        const title = titleEl?.textContent?.trim() || 'unknown';

        // Check if this is one of our search titles
        const matchedTitle = titles.find(t => title.toLowerCase().includes(t.toLowerCase()));
        if (matchedTitle) {
          if (!providerMap[matchedTitle]) providerMap[matchedTitle] = [];
          providerMap[matchedTitle].push({
            name: badge.alt || badge.title || '',
            src: badge.src || ''
          });
        }
      });

      // Also search ALL elements with movie-card-title for our target titles
      const allTitleEls = document.querySelectorAll('.movie-card-title');
      const foundTitles = {};
      allTitleEls.forEach(el => {
        const text = el.textContent.trim();
        const match = titles.find(t => text.toLowerCase().includes(t.toLowerCase()));
        if (match) {
          const card = el.closest('.movie-card');
          const badges = card?.querySelectorAll('.provider-badge') || [];
          foundTitles[match] = {
            exactTitle: text,
            badgeCount: badges.length,
            providers: Array.from(badges).map(b => ({ name: b.alt || b.title || '', src: b.src })),
            cardHTML: card?.innerHTML?.substring(0, 600) || 'no card found'
          };
        }
      });

      return { searchInfo, providerMap, foundTitles, totalTitleElements: allTitleEls.length };
    });

    console.log('\n=== SEARCH INPUT INFO ===');
    console.log(JSON.stringify(searchResults.searchInfo, null, 2));

    console.log(`\n=== TOTAL TITLE ELEMENTS: ${searchResults.totalTitleElements} ===`);

    console.log('\n=== PROVIDER MAP (from badge scan) ===');
    Object.entries(searchResults.providerMap).forEach(([title, providers]) => {
      console.log(`  "${title}": ${providers.map(p => p.name).join(', ')}`);
    });

    console.log('\n=== FOUND TITLES (from title element scan) ===');
    Object.entries(searchResults.foundTitles).forEach(([search, data]) => {
      console.log(`\n  "${search}" -> "${data.exactTitle}"`);
      console.log(`    Badges: ${data.badgeCount}`);
      data.providers.forEach(p => console.log(`      - ${p.name}: ${p.src}`));
    });

    // Report on missing titles
    const targetTitles = ['The Wrecking Crew', 'Conclave', 'Wicked', 'Moana 2', 'Gladiator II',
      'The Brutalist', 'Nosferatu', 'Anora', 'Flow', 'September 5'];
    const missing = targetTitles.filter(t => !searchResults.foundTitles[t]);
    if (missing.length > 0) {
      console.log(`\n=== TITLES NOT FOUND IN DOM: ${missing.join(', ')} ===`);
      console.log('(These may not be rendered yet - app may use virtual scrolling)');
    }
  });

  test('scroll through and count provider badges in grid', async ({ page }) => {
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(10000);

    // Dismiss mute overlay if present
    const muteButton = await page.$('button:has-text("Unmute"), [class*="unmute"], [class*="mute"]');
    if (muteButton) {
      await muteButton.click({ force: true }).catch(() => {});
      await page.waitForTimeout(1000);
    }

    // Scroll through the page to load more content
    let totalCardsFound = 0;
    let totalWithBadges = 0;
    const sampleCards = [];

    for (let scrollY = 0; scrollY < 8000; scrollY += 1000) {
      await page.evaluate((y) => window.scrollTo(0, y), scrollY);
      await page.waitForTimeout(1500);

      const scan = await page.evaluate(() => {
        const cards = document.querySelectorAll('.movie-card');
        const withBadges = Array.from(cards).filter(c => c.querySelectorAll('.provider-badge').length > 0);
        const sample = Array.from(cards).slice(0, 5).map(c => {
          const title = c.querySelector('.movie-card-title')?.textContent?.trim() || '';
          const badges = c.querySelectorAll('.provider-badge');
          return {
            title,
            badges: Array.from(badges).map(b => b.alt || b.title || '')
          };
        });
        return { total: cards.length, withBadges: withBadges.length, sample };
      });

      totalCardsFound = Math.max(totalCardsFound, scan.total);
      totalWithBadges = Math.max(totalWithBadges, scan.withBadges);
      if (scan.sample.length > 0 && sampleCards.length < 20) {
        scan.sample.forEach(s => {
          if (!sampleCards.find(sc => sc.title === s.title)) {
            sampleCards.push(s);
          }
        });
      }
    }

    console.log(`\n=== SCROLL SCAN RESULTS ===`);
    console.log(`Max cards found at any point: ${totalCardsFound}`);
    console.log(`Max cards with badges at any point: ${totalWithBadges}`);
    console.log(`\nSample cards discovered:`);
    sampleCards.forEach(c => {
      const badgeStr = c.badges.length > 0 ? `[${c.badges.join(', ')}]` : '[NO BADGES]';
      console.log(`  "${c.title}" ${badgeStr}`);
    });

    await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/movieshows3-after-scroll.png', fullPage: false });
  });
});
