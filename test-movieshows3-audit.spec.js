const { test, expect } = require('@playwright/test');

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';

test.describe('MOVIESHOWS3 Provider Coverage Audit', () => {

  test('audit provider coverage across ALL content', async ({ page }) => {
    test.setTimeout(180000);
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(12000);

    // Deep audit: scan the entire DOM for all content items and their provider status
    const audit = await page.evaluate(() => {
      // Find ALL elements that could be content items in the browse grid
      const browseGrid = document.querySelector('.browse-grid');
      const allProviderBadges = document.querySelectorAll('.provider-badges');
      const allBadgeImgs = document.querySelectorAll('.provider-badge');

      // Map provider badges to their parent content items
      const itemsWithProviders = new Set();
      const itemsWithoutProviders = new Set();
      const providerDetails = {};

      // Try to find the app's internal data
      // Check for script tags that contain movie data
      const scripts = document.querySelectorAll('script');
      let inlineDataFound = null;
      for (const script of scripts) {
        const text = script.textContent || '';
        if (text.includes('_providers') || text.includes('watch_providers')) {
          inlineDataFound = text.substring(0, 500);
          break;
        }
      }

      // Analyze the browse grid children
      let browseGridChildren = [];
      if (browseGrid) {
        browseGridChildren = Array.from(browseGrid.children).slice(0, 200).map((child, idx) => {
          const titleEl = child.querySelector('.movie-card-title, [class*="title"], h3, h4');
          const title = titleEl?.textContent?.trim() || `item-${idx}`;
          const badges = child.querySelectorAll('.provider-badge');
          const badgeContainer = child.querySelector('.provider-badges');
          const providers = Array.from(badges).map(b => ({
            name: b.alt || b.title || 'unknown',
            src: b.src
          }));
          return {
            title,
            hasProviderContainer: !!badgeContainer,
            providerCount: badges.length,
            providers: providers.map(p => p.name),
            className: child.className,
            tagName: child.tagName
          };
        });
      }

      // Count ALL provider badge containers vs content items
      // Look at ALL elements that appear to be content containers
      const allContentContainers = document.querySelectorAll(
        '.browse-grid > *, .movie-card, .content-card, .grid-item, .browse-item, [class*="card"]'
      );

      const containerAudit = Array.from(allContentContainers).slice(0, 300).map((el, idx) => {
        const titleEl = el.querySelector('.movie-card-title, [class*="title"]:not([class*="section"])');
        const title = titleEl?.textContent?.trim() || '';
        const badges = el.querySelectorAll('.provider-badge');
        return {
          title: title.substring(0, 60),
          hasBadges: badges.length > 0,
          badgeCount: badges.length,
          providers: Array.from(badges).map(b => b.alt || b.title || '').filter(Boolean)
        };
      });

      // Get streaming filter counts for reference
      const streamingPills = document.querySelectorAll('.streaming-pill');
      const filterCounts = Array.from(streamingPills).map(p => ({
        provider: p.getAttribute('data-provider'),
        text: p.textContent.trim()
      }));

      // Parse the "All" count to get total content count
      const allPill = Array.from(streamingPills).find(p => p.getAttribute('data-provider') === 'all');
      const totalContentCount = allPill ? parseInt(allPill.textContent.replace(/\D/g, '')) : 0;

      // Sum up provider-specific counts
      let providerTaggedCount = 0;
      filterCounts.forEach(f => {
        if (f.provider !== 'all') {
          const count = parseInt(f.text.replace(/\D/g, ''));
          if (!isNaN(count)) providerTaggedCount += count;
        }
      });

      return {
        totalContentFromFilter: totalContentCount,
        providerTaggedSum: providerTaggedCount,
        filterCounts,
        totalProviderBadgeContainers: allProviderBadges.length,
        totalBadgeImgs: allBadgeImgs.length,
        browseGridChildCount: browseGrid ? browseGrid.children.length : 0,
        browseGridChildren: browseGridChildren,
        allContentContainerCount: allContentContainers.length,
        containerAudit: containerAudit,
        inlineDataFound: inlineDataFound ? 'YES' : 'NO'
      };
    });

    console.log('\n========================================');
    console.log('  PROVIDER COVERAGE AUDIT - MOVIESHOWS3');
    console.log('========================================\n');

    console.log(`Total content from "All" filter: ${audit.totalContentFromFilter}`);
    console.log(`Sum of all provider filter counts: ${audit.providerTaggedSum}`);
    console.log(`Provider badge containers in DOM: ${audit.totalProviderBadgeContainers}`);
    console.log(`Provider badge images in DOM: ${audit.totalBadgeImgs}`);
    console.log(`Browse grid children: ${audit.browseGridChildCount}`);
    console.log(`All content containers found: ${audit.allContentContainerCount}`);

    console.log('\n--- Streaming Filter Counts ---');
    audit.filterCounts.forEach(f => console.log(`  ${f.provider}: ${f.text}`));

    // Calculate coverage
    if (audit.totalContentFromFilter > 0) {
      // Note: providerTaggedSum counts items multiple times if they have multiple providers
      console.log('\n--- COVERAGE ANALYSIS ---');
      console.log(`Total titles: ${audit.totalContentFromFilter}`);
      console.log(`Provider badge containers: ${audit.totalProviderBadgeContainers}`);
      const coveragePct = ((audit.totalProviderBadgeContainers / audit.totalContentFromFilter) * 100).toFixed(1);
      console.log(`Estimated coverage: ${audit.totalProviderBadgeContainers}/${audit.totalContentFromFilter} = ${coveragePct}%`);
    }

    // Show browse grid analysis
    if (audit.browseGridChildren.length > 0) {
      const withProviders = audit.browseGridChildren.filter(c => c.providerCount > 0);
      const withoutProviders = audit.browseGridChildren.filter(c => c.providerCount === 0);
      console.log(`\n--- Browse Grid Items (first ${audit.browseGridChildren.length}) ---`);
      console.log(`With providers: ${withProviders.length}`);
      console.log(`Without providers: ${withoutProviders.length}`);

      console.log('\nItems WITH providers:');
      withProviders.slice(0, 30).forEach(c => {
        console.log(`  "${c.title}" [${c.providers.join(', ')}]`);
      });

      console.log('\nItems WITHOUT providers (first 50):');
      withoutProviders.slice(0, 50).forEach(c => {
        console.log(`  "${c.title}" (class: ${c.className})`);
      });
    }

    // Show container audit
    if (audit.containerAudit.length > 0) {
      const withBadges = audit.containerAudit.filter(c => c.hasBadges);
      const withoutBadges = audit.containerAudit.filter(c => !c.hasBadges && c.title);
      console.log(`\n--- Content Container Audit (${audit.containerAudit.length} items) ---`);
      console.log(`With badges: ${withBadges.length}`);
      console.log(`Without badges (with title): ${withoutBadges.length}`);
    }

    await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/audit-initial.png', fullPage: false });
  });

  test('audit by searching popular titles for provider gaps', async ({ page }) => {
    test.setTimeout(300000);
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(12000);

    // Extended list of popular titles to check - mix of Netflix, Disney+, Prime, etc.
    const testTitles = [
      // Netflix originals / exclusives
      { title: 'Squid Game', expected: 'Netflix' },
      { title: 'Wednesday', expected: 'Netflix' },
      { title: 'Stranger Things', expected: 'Netflix' },
      { title: 'The Night Agent', expected: 'Netflix' },
      { title: 'You', expected: 'Netflix' },
      { title: 'Bridgerton', expected: 'Netflix' },
      { title: 'Cobra Kai', expected: 'Netflix' },
      { title: 'Emily in Paris', expected: 'Netflix' },
      { title: 'The Witcher', expected: 'Netflix' },
      { title: 'Ozark', expected: 'Netflix' },
      // Disney+ content
      { title: 'Loki', expected: 'Disney+' },
      { title: 'The Mandalorian', expected: 'Disney+' },
      { title: 'Andor', expected: 'Disney+' },
      { title: 'Moana', expected: 'Disney+' },
      { title: 'Inside Out', expected: 'Disney+' },
      // Prime Video content
      { title: 'The Boys', expected: 'Prime Video' },
      { title: 'Reacher', expected: 'Prime Video' },
      { title: 'The Wrecking Crew', expected: 'Prime Video' },
      { title: 'Fallout', expected: 'Prime Video' },
      { title: 'The Lord of the Rings', expected: 'Prime Video' },
      // Apple TV+
      { title: 'Ted Lasso', expected: 'Apple TV+' },
      { title: 'Severance', expected: 'Apple TV+' },
      { title: 'The Morning Show', expected: 'Apple TV+' },
      // Paramount+
      { title: 'Yellowstone', expected: 'Paramount+' },
      { title: 'Star Trek', expected: 'Paramount+' },
      // HBO/Max
      { title: 'The Last of Us', expected: 'Max' },
      { title: 'House of the Dragon', expected: 'Max' },
      { title: 'White Lotus', expected: 'Max' },
      // Hulu
      { title: 'The Bear', expected: 'Hulu' },
      { title: 'Only Murders', expected: 'Hulu' },
      // Now Playing movies
      { title: 'Wicked', expected: 'any' },
      { title: 'Gladiator', expected: 'any' },
      { title: 'Conclave', expected: 'any' },
      { title: 'Nosferatu', expected: 'any' },
      { title: 'Anora', expected: 'any' },
      { title: 'The Brutalist', expected: 'any' },
      { title: 'Captain America', expected: 'any' },
      { title: 'Mickey 17', expected: 'any' },
      { title: 'A Minecraft Movie', expected: 'any' },
      { title: 'Paddington', expected: 'any' },
      // More Netflix
      { title: 'Black Mirror', expected: 'Netflix' },
      { title: 'Narcos', expected: 'Netflix' },
      { title: 'Money Heist', expected: 'Netflix' },
      { title: 'The Crown', expected: 'Netflix' },
      { title: 'Dark', expected: 'Netflix' },
      // Recent popular
      { title: 'Dune', expected: 'any' },
      { title: 'Oppenheimer', expected: 'any' },
      { title: 'Barbie', expected: 'any' },
      { title: 'Poor Things', expected: 'any' },
      { title: 'Killers of the Flower Moon', expected: 'any' },
    ];

    // Use JavaScript evaluate to search for each title in the DOM
    const results = await page.evaluate((titles) => {
      // Collect ALL text-containing elements that could be title elements
      const allElements = document.querySelectorAll('*');
      const titleMap = {};

      // Build a map of all text content to provider badges
      const allBadgeContainers = document.querySelectorAll('.provider-badges');
      allBadgeContainers.forEach(container => {
        // Walk up to find the nearest content item
        let parent = container.parentElement;
        let attempts = 0;
        while (parent && attempts < 10) {
          const titleEl = parent.querySelector('.movie-card-title, [class*="title"]:not(.provider-badges)');
          if (titleEl) {
            const title = titleEl.textContent.trim();
            const badges = container.querySelectorAll('.provider-badge');
            if (!titleMap[title]) titleMap[title] = [];
            Array.from(badges).forEach(b => {
              titleMap[title].push(b.alt || b.title || '');
            });
            break;
          }
          parent = parent.parentElement;
          attempts++;
        }
      });

      // Now search for each target title
      const results = titles.map(({ title, expected }) => {
        // Search in the title map
        const matchingKeys = Object.keys(titleMap).filter(k =>
          k.toLowerCase().includes(title.toLowerCase())
        );

        if (matchingKeys.length > 0) {
          const providers = matchingKeys.flatMap(k => titleMap[k]);
          const uniqueProviders = [...new Set(providers)];
          const hasExpected = expected === 'any'
            ? uniqueProviders.length > 0
            : uniqueProviders.some(p => p.toLowerCase().includes(expected.toLowerCase()));
          return {
            title,
            expected,
            found: true,
            providers: uniqueProviders,
            hasExpectedProvider: hasExpected,
            matchedTitle: matchingKeys[0]
          };
        }

        // Also search raw body text to see if title exists anywhere
        const bodyText = document.body.innerText || '';
        const existsInPage = bodyText.toLowerCase().includes(title.toLowerCase());

        return {
          title,
          expected,
          found: false,
          existsInPage,
          providers: [],
          hasExpectedProvider: false
        };
      });

      return {
        titleMapSize: Object.keys(titleMap).length,
        titleMapSample: Object.entries(titleMap).slice(0, 30).map(([k, v]) => ({
          title: k,
          providers: [...new Set(v)]
        })),
        results
      };
    }, testTitles);

    console.log('\n================================================');
    console.log('  PROVIDER TAG AUDIT - 50 POPULAR TITLES');
    console.log('================================================\n');

    console.log(`Total titles in provider map: ${results.titleMapSize}`);

    // Categorize results
    const correct = results.results.filter(r => r.found && r.hasExpectedProvider);
    const wrongProvider = results.results.filter(r => r.found && !r.hasExpectedProvider && r.providers.length > 0);
    const noProvider = results.results.filter(r => r.found && r.providers.length === 0);
    const notFound = results.results.filter(r => !r.found && r.existsInPage);
    const notInApp = results.results.filter(r => !r.found && !r.existsInPage);

    console.log(`\n--- SUMMARY ---`);
    console.log(`CORRECT provider tag: ${correct.length}/${results.results.length}`);
    console.log(`WRONG provider (has providers but not expected): ${wrongProvider.length}/${results.results.length}`);
    console.log(`NO provider tags (title found, no badges): ${noProvider.length}/${results.results.length}`);
    console.log(`Title in page but not in provider map: ${notFound.length}/${results.results.length}`);
    console.log(`Title not in app at all: ${notInApp.length}/${results.results.length}`);

    console.log('\n--- CORRECT (has expected provider) ---');
    correct.forEach(r => console.log(`  [OK] "${r.title}" -> [${r.providers.join(', ')}] (expected: ${r.expected})`));

    console.log('\n--- WRONG PROVIDER (has providers but not expected) ---');
    wrongProvider.forEach(r => console.log(`  [WRONG] "${r.title}" -> [${r.providers.join(', ')}] (expected: ${r.expected})`));

    console.log('\n--- NO PROVIDER TAGS (title found, zero badges) ---');
    noProvider.forEach(r => console.log(`  [MISSING] "${r.title}" (expected: ${r.expected}) matched: "${r.matchedTitle}"`));

    console.log('\n--- IN PAGE BUT NOT IN PROVIDER MAP ---');
    notFound.forEach(r => console.log(`  [UNMAPPED] "${r.title}" (expected: ${r.expected})`));

    console.log('\n--- NOT IN APP ---');
    notInApp.forEach(r => console.log(`  [ABSENT] "${r.title}" (expected: ${r.expected})`));

    // Show a sample of what IS in the title map
    console.log('\n--- SAMPLE FROM TITLE MAP (first 30 with providers) ---');
    results.titleMapSample.forEach(t => {
      console.log(`  "${t.title}" -> [${t.providers.join(', ')}]`);
    });
  });

  test('count exact provider coverage from filter data', async ({ page }) => {
    test.setTimeout(120000);
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(12000);

    // Click each streaming filter to count unique items per provider
    const filterAnalysis = await page.evaluate(() => {
      const pills = document.querySelectorAll('.streaming-pill');
      const data = {};
      pills.forEach(pill => {
        const provider = pill.getAttribute('data-provider');
        const text = pill.textContent.trim();
        // Extract count from text like "Netflix592" or "Prime Video18"
        const match = text.match(/(\d+)$/);
        const count = match ? parseInt(match[1]) : 0;
        const name = text.replace(/\d+$/, '');
        data[provider] = { name, count, fullText: text };
      });
      return data;
    });

    console.log('\n================================================');
    console.log('  PROVIDER COVERAGE FROM FILTERS');
    console.log('================================================\n');

    let totalItems = 0;
    let totalTagged = 0;

    Object.entries(filterAnalysis).forEach(([provider, info]) => {
      if (provider === 'all') {
        totalItems = info.count;
        console.log(`TOTAL CONTENT: ${info.count}`);
      } else {
        totalTagged += info.count;
        console.log(`  ${info.name}: ${info.count} items`);
      }
    });

    console.log(`\nTotal items: ${totalItems}`);
    console.log(`Sum of provider-tagged items: ${totalTagged} (includes duplicates for multi-provider titles)`);

    // Provider badge container count is the real unique count
    const uniqueTagged = await page.evaluate(() => document.querySelectorAll('.provider-badges').length);
    console.log(`Unique items with provider badges (DOM containers): ${uniqueTagged}`);

    if (totalItems > 0) {
      const untaggedEstimate = totalItems - uniqueTagged;
      const coveragePct = ((uniqueTagged / totalItems) * 100).toFixed(1);
      const gapPct = (100 - parseFloat(coveragePct)).toFixed(1);
      console.log(`\n=== COVERAGE CALCULATION ===`);
      console.log(`Items WITH provider data: ${uniqueTagged} (${coveragePct}%)`);
      console.log(`Items WITHOUT provider data: ~${untaggedEstimate} (${gapPct}%)`);
      console.log(`PROVIDER TAGGING GAP: ${gapPct}% of content has NO provider information`);
    }
  });
});
