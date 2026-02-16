const { test, expect } = require('@playwright/test');

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';

// Movies/shows to test for provider badges
const TEST_TITLES = [
  'The Wrecking Crew',
  'Conclave',
  'Wicked',
  'Moana 2',
  'Gladiator II',
  'The Brutalist',
  'Nosferatu',
  'Anora',
  'Flow',
  'September 5'
];

test.describe('MOVIESHOWS3 Provider Badge Tests', () => {

  test('page loads correctly', async ({ page }) => {
    const response = await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    expect(response.status()).toBe(200);

    // Wait for app to initialize and content to load
    await page.waitForTimeout(5000);

    const title = await page.title();
    console.log(`Page title: ${title}`);
    console.log(`Final URL: ${page.url()}`);

    await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/movieshows3-loaded.png', fullPage: false });
  });

  test('provider badges HTML structure exists', async ({ page }) => {
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(8000);

    // Check for provider-badges containers
    const providerBadgeContainers = await page.$$('.provider-badges');
    console.log(`\nFound ${providerBadgeContainers.length} .provider-badges containers`);

    // Check for individual provider badge images
    const providerBadgeImgs = await page.$$('.provider-badge');
    console.log(`Found ${providerBadgeImgs.length} .provider-badge images`);

    // Check for streaming pills in filters
    const streamingPills = await page.$$('.streaming-pill');
    console.log(`Found ${streamingPills.length} .streaming-pill filter elements`);

    // Get HTML of first few provider badge containers for structure analysis
    if (providerBadgeContainers.length > 0) {
      const firstBadgeHTML = await providerBadgeContainers[0].evaluate(el => el.outerHTML);
      console.log(`\nFirst provider-badges HTML:\n${firstBadgeHTML}`);
    }

    // Get streaming pill details
    if (streamingPills.length > 0) {
      const pillDetails = await page.$$eval('.streaming-pill', pills => {
        return pills.slice(0, 10).map(p => ({
          provider: p.getAttribute('data-provider'),
          text: p.textContent.trim().substring(0, 50),
          active: p.classList.contains('active')
        }));
      });
      console.log('\nStreaming filter pills:');
      pillDetails.forEach(p => console.log(`  [${p.active ? 'ACTIVE' : '     '}] ${p.provider}: "${p.text}"`));
    }

    // Log all movie cards and their provider status
    const movieCards = await page.$$('.movie-card');
    console.log(`\nTotal movie cards visible: ${movieCards.length}`);

    // Count cards with vs without provider badges
    const cardsWithProviders = await page.$$eval('.movie-card', cards => {
      let withProviders = 0;
      let withoutProviders = 0;
      const details = [];
      cards.slice(0, 20).forEach(card => {
        const title = card.querySelector('.movie-card-title')?.textContent?.trim() || 'unknown';
        const badges = card.querySelectorAll('.provider-badge');
        if (badges.length > 0) {
          withProviders++;
          const providers = Array.from(badges).map(b => b.getAttribute('alt') || b.getAttribute('title') || 'unknown');
          details.push({ title, providerCount: badges.length, providers });
        } else {
          withoutProviders++;
          details.push({ title, providerCount: 0, providers: [] });
        }
      });
      return { withProviders, withoutProviders, details };
    });

    console.log(`\nCards WITH provider badges: ${cardsWithProviders.withProviders}`);
    console.log(`Cards WITHOUT provider badges: ${cardsWithProviders.withoutProviders}`);
    console.log('\nFirst 20 movie cards provider details:');
    cardsWithProviders.details.forEach(d => {
      const status = d.providerCount > 0 ? `[${d.providerCount} providers: ${d.providers.join(', ')}]` : '[NO PROVIDERS]';
      console.log(`  ${d.title} ${status}`);
    });

    await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/movieshows3-browse-grid.png', fullPage: false });
  });

  test('find and screenshot The Wrecking Crew', async ({ page }) => {
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(8000);

    // First, screenshot the hero section which features The Wrecking Crew
    await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/movieshows3-hero-wrecking-crew.png', fullPage: false });

    // Check hero section for The Wrecking Crew info and provider
    const heroInfo = await page.evaluate(() => {
      // Look for hero/spotlight section
      const heroTitle = document.querySelector('.hero-title, .spotlight-title, .featured-title, h1, h2');
      const allText = document.body.innerText;
      const hasWreckingCrew = allText.includes('Wrecking Crew');
      const hasPrimeVideo = allText.includes('Prime Video') || allText.includes('prime');

      // Check for provider badges in hero
      const heroBadges = document.querySelectorAll('.provider-badge');
      const heroProviders = Array.from(heroBadges).slice(0, 5).map(b => ({
        name: b.alt || b.title || '',
        src: b.src || '',
        visible: b.offsetParent !== null
      }));

      // Look for provider info near hero
      const primeLogos = document.querySelectorAll('img[alt*="Prime"], img[title*="Prime"], img[src*="emthp39"]');

      return {
        heroTitleText: heroTitle?.textContent?.trim() || 'none',
        hasWreckingCrew,
        hasPrimeVideo,
        heroProviders,
        primeLogoCount: primeLogos.length
      };
    });

    console.log('\n=== HERO SECTION ANALYSIS ===');
    console.log(`Hero title element text: ${heroInfo.heroTitleText}`);
    console.log(`Page mentions "Wrecking Crew": ${heroInfo.hasWreckingCrew}`);
    console.log(`Page mentions "Prime Video": ${heroInfo.hasPrimeVideo}`);
    console.log(`Prime logos found: ${heroInfo.primeLogoCount}`);
    console.log(`Hero provider badges: ${JSON.stringify(heroInfo.heroProviders)}`);

    // Use force:true to bypass YouTube iframe overlay on search
    const searchInput = await page.$('input[type="search"], input[type="text"], .search-input, #search, [placeholder*="search" i], [placeholder*="Search" i]');
    if (searchInput) {
      console.log('\nFound search input, using force click to bypass iframe overlay');
      await searchInput.click({ force: true });
      await searchInput.fill('The Wrecking Crew');
      await page.waitForTimeout(3000);
    }

    await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/movieshows3-wrecking-crew-search.png', fullPage: false });

    // Find all cards and look for The Wrecking Crew
    const allCards = await page.$$eval('.movie-card', cards => {
      return cards.map(card => {
        const title = card.querySelector('.movie-card-title')?.textContent?.trim() || '';
        const badges = card.querySelectorAll('.provider-badge');
        const providerContainer = card.querySelector('.provider-badges');
        const providers = Array.from(badges).map(b => ({
          name: b.getAttribute('alt') || b.getAttribute('title') || '',
          src: b.getAttribute('src') || '',
          visible: b.offsetParent !== null,
          width: b.offsetWidth,
          height: b.offsetHeight
        }));
        return {
          title,
          providerCount: badges.length,
          hasContainer: !!providerContainer,
          containerHTML: providerContainer?.outerHTML || '',
          providers,
          cardHTML: card.innerHTML.substring(0, 800)
        };
      }).filter(c => c.title.toLowerCase().includes('wrecking crew'));
    });

    if (allCards.length > 0) {
      console.log('\n=== THE WRECKING CREW CARD FOUND ===');
      allCards.forEach(card => {
        console.log(`Title: ${card.title}`);
        console.log(`Has provider container: ${card.hasContainer}`);
        console.log(`Provider badges count: ${card.providerCount}`);
        card.providers.forEach(p => console.log(`  - ${p.name} (visible: ${p.visible}, ${p.width}x${p.height}) src: ${p.src}`));
        console.log(`Container HTML: ${card.containerHTML}`);
        console.log(`Card HTML (800 chars): ${card.cardHTML}`);
      });

      try {
        const movieCard = await page.locator('.movie-card', { has: page.locator('.movie-card-title:has-text("Wrecking Crew")') }).first();
        await movieCard.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/wrecking-crew-card.png' });
        console.log('Screenshot of The Wrecking Crew card saved.');
      } catch (e) {
        console.log(`Could not screenshot individual card: ${e.message}`);
      }
    } else {
      console.log('\nThe Wrecking Crew NOT FOUND as a card in search results');
      await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/movieshows3-wrecking-crew-not-found.png', fullPage: false });
    }
  });

  test('verify provider badges for multiple movies', async ({ page }) => {
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(8000);

    const results = [];

    for (const titleToFind of TEST_TITLES) {
      // Search for each title - use force:true to bypass YouTube iframe overlay
      const searchInput = await page.$('input[type="search"], input[type="text"], .search-input, #search, [placeholder*="search" i], [placeholder*="Search" i]');
      if (searchInput) {
        await searchInput.click({ force: true });
        await searchInput.fill('');
        await searchInput.fill(titleToFind);
        await page.waitForTimeout(2000);
      }

      const found = await page.$$eval('.movie-card', (cards, search) => {
        return cards.map(card => {
          const title = card.querySelector('.movie-card-title')?.textContent?.trim() || '';
          const badges = card.querySelectorAll('.provider-badge');
          const providerBadgesContainer = card.querySelector('.provider-badges');
          const providers = Array.from(badges).map(b => ({
            name: b.getAttribute('alt') || b.getAttribute('title') || '',
            src: b.getAttribute('src') || '',
            visible: b.offsetParent !== null,
            width: b.offsetWidth,
            height: b.offsetHeight
          }));
          return {
            title,
            providerCount: badges.length,
            hasProviderContainer: !!providerBadgesContainer,
            containerHTML: providerBadgesContainer ? providerBadgesContainer.outerHTML : '',
            providers,
            fullHTML: card.innerHTML.substring(0, 500)
          };
        }).filter(c => c.title.toLowerCase().includes(search.toLowerCase()));
      }, titleToFind);

      if (found.length > 0) {
        results.push({ search: titleToFind, ...found[0] });
      } else {
        results.push({ search: titleToFind, title: 'NOT FOUND', providerCount: 0, providers: [] });
      }
    }

    console.log('\n=== PROVIDER BADGE VERIFICATION RESULTS ===\n');
    results.forEach(r => {
      const status = r.providerCount > 0 ? 'HAS PROVIDERS' : 'NO PROVIDERS';
      console.log(`[${status}] "${r.search}" -> "${r.title}"`);
      if (r.providerCount > 0) {
        r.providers.forEach(p => {
          console.log(`    - ${p.name} (visible: ${p.visible}, ${p.width}x${p.height}) src: ${p.src}`);
        });
      }
      if (r.hasProviderContainer) {
        console.log(`    Container HTML: ${r.containerHTML}`);
      }
      if (r.fullHTML) {
        console.log(`    Card HTML (first 500 chars): ${r.fullHTML}`);
      }
      console.log('');
    });

    // Summary
    const withProviders = results.filter(r => r.providerCount > 0).length;
    const withoutProviders = results.filter(r => r.providerCount === 0 && r.title !== 'NOT FOUND').length;
    const notFound = results.filter(r => r.title === 'NOT FOUND').length;

    console.log(`\n=== SUMMARY ===`);
    console.log(`Movies with provider badges: ${withProviders}/${results.length}`);
    console.log(`Movies without provider badges: ${withoutProviders}/${results.length}`);
    console.log(`Movies not found: ${notFound}/${results.length}`);

    await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/movieshows3-final-state.png', fullPage: false });
  });

  test('inspect JavaScript provider data in memory', async ({ page }) => {
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(8000);

    // Check what provider data exists in the app state
    const providerData = await page.evaluate(() => {
      // Check localStorage for cached provider data
      const lsKeys = Object.keys(localStorage).filter(k =>
        k.toLowerCase().includes('provider') ||
        k.toLowerCase().includes('streaming') ||
        k.toLowerCase().includes('tmdb') ||
        k.toLowerCase().includes('watch')
      );

      const lsData = {};
      lsKeys.forEach(k => {
        try {
          const val = localStorage.getItem(k);
          lsData[k] = val ? val.substring(0, 200) : null;
        } catch (e) {
          lsData[k] = 'ERROR reading';
        }
      });

      // Check for global app state
      const globalVars = {};
      const varNames = ['movies', 'allMovies', 'movieData', 'appState', 'state', 'content', 'allContent'];
      varNames.forEach(name => {
        if (window[name]) {
          if (Array.isArray(window[name])) {
            const sample = window[name].slice(0, 3).map(m => ({
              title: m.title || m.name || 'unknown',
              _providers: m._providers || m.providers || null,
              watch_providers: m.watch_providers || null,
              streaming: m.streaming || null
            }));
            globalVars[name] = { length: window[name].length, sample };
          } else if (typeof window[name] === 'object') {
            globalVars[name] = 'object with keys: ' + Object.keys(window[name]).slice(0, 10).join(', ');
          }
        }
      });

      return { lsKeys, lsData, globalVars };
    });

    console.log('\n=== PROVIDER DATA INSPECTION ===\n');
    console.log('LocalStorage keys related to providers:');
    console.log(JSON.stringify(providerData.lsData, null, 2));
    console.log('\nGlobal variables with movie data:');
    console.log(JSON.stringify(providerData.globalVars, null, 2));

    // Also check the network requests for provider data
    const providerDataDetailed = await page.evaluate(() => {
      // Try to find the movie data source
      const scripts = document.querySelectorAll('script');
      const scriptSrcs = Array.from(scripts).map(s => s.src || '(inline)').filter(s => s !== '(inline)');

      // Look for data attributes on the page
      const dataEls = document.querySelectorAll('[data-providers], [data-streaming]');

      return {
        scriptSources: scriptSrcs,
        dataElements: dataEls.length,
        bodyClasses: document.body.className,
        appElement: document.querySelector('#app')?.innerHTML?.substring(0, 300) || 'no #app'
      };
    });

    console.log('\nScript sources:', JSON.stringify(providerDataDetailed.scriptSources, null, 2));
    console.log('Body classes:', providerDataDetailed.bodyClasses);
  });

  test('check streaming filter functionality', async ({ page }) => {
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(8000);

    // Find and click on streaming filter pills
    const streamingPills = await page.$$('.streaming-pill');
    console.log(`Found ${streamingPills.length} streaming filter pills`);

    if (streamingPills.length > 0) {
      // Get details of all pills
      const pillInfo = await page.$$eval('.streaming-pill', pills => {
        return pills.map(p => ({
          provider: p.getAttribute('data-provider'),
          text: p.textContent.trim(),
          hasLogo: !!p.querySelector('img'),
          logoSrc: p.querySelector('img')?.src || ''
        }));
      });

      console.log('\nAll streaming pills:');
      pillInfo.forEach(p => console.log(`  ${p.provider}: "${p.text}" logo: ${p.hasLogo ? p.logoSrc.substring(0, 80) : 'NONE'}`));

      // Click on "Amazon Prime Video" pill if it exists
      const primePill = await page.$('.streaming-pill[data-provider="9"], .streaming-pill[data-provider*="Prime"], .streaming-pill[data-provider*="prime"], .streaming-pill[data-provider*="amazon"]');
      if (primePill) {
        console.log('\nClicking Prime Video filter...');
        await primePill.click({ force: true });
        await page.waitForTimeout(3000);

        const filteredCards = await page.$$('.movie-card');
        console.log(`Cards visible after Prime filter: ${filteredCards.length}`);

        // Check if The Wrecking Crew appears in Prime filtered view
        const wreckingInPrime = await page.$$eval('.movie-card', cards => {
          return cards.filter(c =>
            c.querySelector('.movie-card-title')?.textContent?.toLowerCase().includes('wrecking crew')
          ).length;
        });
        console.log(`The Wrecking Crew in Prime filtered view: ${wreckingInPrime > 0 ? 'YES' : 'NO'}`);

        await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/movieshows3-prime-filter.png', fullPage: false });
      } else {
        console.log('\nNo Prime Video filter pill found');
      }
    }
  });
});
