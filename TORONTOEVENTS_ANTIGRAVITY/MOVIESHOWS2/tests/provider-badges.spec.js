// @ts-check
const { test, expect } = require('@playwright/test');

const APP_URL = '/MOVIESHOWS2/app.html';

// Movies/shows to test for provider badges
const TEST_TITLES = [
    { title: 'The Wrecking Crew', expectProvider: 'Prime Video', priority: true },
    { title: 'Stranger Things', expectProvider: 'Netflix' },
    { title: 'The Bear', expectProvider: 'Hulu' },
    { title: 'Severance', expectProvider: 'Apple TV+' },
    { title: 'Reacher', expectProvider: 'Prime Video' },
    { title: 'The Mandalorian', expectProvider: 'Disney+' },
    { title: 'Yellowjackets', expectProvider: 'Paramount+' },
    { title: 'Hacks', expectProvider: 'Max' },
    { title: 'Suits LA', expectProvider: null },
    { title: 'The White Lotus', expectProvider: 'Max' },
];

test.describe('MovieShows2 Provider Badges', () => {

    test('Page loads successfully', async ({ page }) => {
        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        // Wait for the app content to render
        await page.waitForTimeout(3000);

        // Check that movie cards are present
        const cards = page.locator('[data-movie-id], .movie-card, [style*="border-radius"][style*="overflow: hidden"]');
        const cardCount = await cards.count();
        console.log(`Found ${cardCount} potential movie cards on page`);

        // Take full page screenshot
        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/page-load.png',
            fullPage: false
        });
    });

    test('Provider data loads and badges appear', async ({ page }) => {
        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });

        // Wait for initial render
        await page.waitForTimeout(5000);

        // Check if provider data is being loaded (look for console messages)
        const consoleLogs = [];
        page.on('console', msg => {
            if (msg.text().includes('provider') || msg.text().includes('Provider') || msg.text().includes('streaming')) {
                consoleLogs.push(msg.text());
            }
        });

        // Trigger provider data loading by opening filter panel
        // The filter button should trigger provider data fetch
        const filterBtn = page.locator('button, [role="button"]').filter({ hasText: /filter/i }).first();
        if (await filterBtn.count() > 0) {
            await filterBtn.click();
            console.log('Clicked filter button to trigger provider data load');
            await page.waitForTimeout(3000);
        }

        // Wait longer for provider data to load from TMDB API
        await page.waitForTimeout(10000);

        // Check for provider badge images on movie cards
        const providerBadges = page.locator('img[alt="Netflix"], img[alt="Prime Video"], img[alt="Disney+"], img[alt="Hulu"], img[alt="Apple TV+"], img[alt="Max"], img[alt="Paramount+"], img[alt="Crave"], img[alt="Tubi"], img[alt="Peacock"]');
        const badgeCount = await providerBadges.count();
        console.log(`Found ${badgeCount} provider badge images on page`);

        // Check localStorage for provider cache
        const cacheData = await page.evaluate(() => {
            const cache = localStorage.getItem('ms2_providerCache');
            const ts = localStorage.getItem('ms2_providerCacheTs');
            return {
                hasCache: !!cache,
                cacheSize: cache ? Object.keys(JSON.parse(cache)).length : 0,
                cacheTimestamp: ts,
                cacheAge: ts ? (Date.now() - parseInt(ts)) / 1000 : null
            };
        });
        console.log('Provider cache status:', JSON.stringify(cacheData));

        // Print provider data status from JS context
        const providerStatus = await page.evaluate(() => {
            // Look for movies with _providers in the global data
            const movieCards = document.querySelectorAll('img[style*="border-radius: 4px"]');
            return {
                providerImagesOnPage: movieCards.length,
            };
        });
        console.log('Provider images with border-radius 4px:', providerStatus.providerImagesOnPage);

        // Log all console messages about providers
        console.log('Provider-related console logs:', consoleLogs);

        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/after-provider-load.png',
            fullPage: false
        });
    });

    test('Find "The Wrecking Crew" and check for Prime Video badge', async ({ page }) => {
        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(5000);

        // Use search to find The Wrecking Crew
        const searchInput = page.locator('input[type="text"], input[type="search"], input[placeholder*="earch"]').first();
        if (await searchInput.count() > 0) {
            await searchInput.click();
            await searchInput.fill('The Wrecking Crew');
            await page.waitForTimeout(3000);
            console.log('Searched for "The Wrecking Crew"');
        }

        // Screenshot the search results
        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/wrecking-crew-search.png',
            fullPage: false
        });

        // Look for the movie title on the page
        const titleEl = page.locator('h4, h3, .movie-title, [class*="title"]').filter({ hasText: 'Wrecking Crew' });
        const found = await titleEl.count();
        console.log(`Found ${found} elements matching "Wrecking Crew"`);

        if (found > 0) {
            // Get the parent card element
            const card = titleEl.first().locator('..').locator('..');

            // Check for Prime Video badge image within the card
            const primeVideoBadge = card.locator('img[alt="Prime Video"]');
            const hasPrimeBadge = await primeVideoBadge.count();
            console.log(`Prime Video badge found in card: ${hasPrimeBadge > 0}`);

            // Check for ANY provider badges in the card
            const anyBadges = card.locator('img[style*="border-radius: 4px"]');
            const anyBadgeCount = await anyBadges.count();
            console.log(`Total provider badges in Wrecking Crew card: ${anyBadgeCount}`);

            // Screenshot just the card area
            try {
                await titleEl.first().scrollIntoViewIfNeeded();
                await page.waitForTimeout(500);
                await page.screenshot({
                    path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/wrecking-crew-card.png',
                    fullPage: false
                });
            } catch (e) {
                console.log('Could not screenshot card:', e.message);
            }
        }

        // Also check the full page HTML for Wrecking Crew context
        const pageHTML = await page.evaluate(() => {
            const els = document.querySelectorAll('h4');
            for (const el of els) {
                if (el.textContent.includes('Wrecking Crew')) {
                    // Get the parent card's full HTML
                    let parent = el.parentElement;
                    for (let i = 0; i < 3 && parent; i++) parent = parent.parentElement;
                    return parent ? parent.outerHTML.substring(0, 2000) : el.parentElement?.outerHTML || 'not found';
                }
            }
            return 'Wrecking Crew not found in any h4 element';
        });
        console.log('Wrecking Crew card HTML (truncated):', pageHTML.substring(0, 1500));
    });

    test('Inspect HTML structure of provider badges', async ({ page }) => {
        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(8000);

        // Trigger provider loading
        const filterBtns = page.locator('button').filter({ hasText: /filter/i });
        if (await filterBtns.count() > 0) {
            await filterBtns.first().click();
            await page.waitForTimeout(2000);
        }

        // Wait for provider data
        await page.waitForTimeout(15000);

        // Get detailed HTML structure of first few movie cards with providers
        const cardStructures = await page.evaluate(() => {
            const results = [];
            const allH4 = document.querySelectorAll('h4');
            let found = 0;

            for (const h4 of allH4) {
                if (found >= 5) break;
                // Look for sibling/nearby provider images
                const card = h4.closest('[style*="border-radius"]') || h4.parentElement?.parentElement;
                if (!card) continue;

                const providerImgs = card.querySelectorAll('img[style*="border-radius: 4px"], img[alt="Netflix"], img[alt="Prime Video"], img[alt="Disney+"]');
                if (providerImgs.length > 0) {
                    found++;
                    const providers = Array.from(providerImgs).map(img => ({
                        alt: img.alt,
                        src: img.src,
                        style: img.getAttribute('style'),
                        width: img.width,
                        height: img.height
                    }));
                    results.push({
                        title: h4.textContent.trim(),
                        providerCount: providerImgs.length,
                        providers: providers,
                        cardHTML: card.outerHTML.substring(0, 800)
                    });
                }
            }

            return {
                cardsWithProviders: found,
                totalH4: allH4.length,
                details: results
            };
        });

        console.log(`Total h4 elements (movie titles): ${cardStructures.totalH4}`);
        console.log(`Cards with provider badges: ${cardStructures.cardsWithProviders}`);

        for (const card of cardStructures.details) {
            console.log(`\n--- ${card.title} ---`);
            console.log(`Provider count: ${card.providerCount}`);
            for (const p of card.providers) {
                console.log(`  Badge: ${p.alt} | src: ${p.src} | ${p.width}x${p.height}`);
            }
        }

        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/provider-structure.png',
            fullPage: false
        });
    });

    test('Check provider data for multiple specific movies', async ({ page }) => {
        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(5000);

        // Trigger provider data loading
        const filterBtns = page.locator('button').filter({ hasText: /filter/i });
        if (await filterBtns.count() > 0) {
            await filterBtns.first().click();
            await page.waitForTimeout(2000);
        }

        // Wait for provider data to load
        await page.waitForTimeout(15000);

        // Check provider data availability in JS context
        const movieProviderData = await page.evaluate((titles) => {
            // Access allMoviesData from the global scope if available
            const results = {};

            // Check localStorage cache
            const cache = JSON.parse(localStorage.getItem('ms2_providerCache') || '{}');
            const cacheKeys = Object.keys(cache);

            results._cacheInfo = {
                totalCachedTitles: cacheKeys.length,
                sampleKeys: cacheKeys.slice(0, 10),
                sampleData: cacheKeys.length > 0 ? cache[cacheKeys[0]] : null
            };

            // Search for each title in the DOM
            const allH4 = document.querySelectorAll('h4');
            for (const titleObj of titles) {
                const searchTerm = titleObj.title.toLowerCase();
                let found = false;

                for (const h4 of allH4) {
                    if (h4.textContent.toLowerCase().includes(searchTerm.toLowerCase().substring(0, 10))) {
                        found = true;
                        const card = h4.closest('[style*="border-radius"]') || h4.parentElement?.parentElement;
                        const provImgs = card ? card.querySelectorAll('img[style*="border-radius: 4px"]') : [];

                        results[titleObj.title] = {
                            found: true,
                            providerBadgeCount: provImgs.length,
                            providers: Array.from(provImgs).map(img => img.alt || img.title || 'unknown'),
                            expectedProvider: titleObj.expectProvider
                        };
                        break;
                    }
                }

                if (!found) {
                    results[titleObj.title] = {
                        found: false,
                        note: 'Title not found in current view'
                    };
                }
            }

            return results;
        }, TEST_TITLES);

        console.log('\n=== Provider Badge Report ===\n');
        console.log('Cache info:', JSON.stringify(movieProviderData._cacheInfo, null, 2));

        for (const titleObj of TEST_TITLES) {
            const data = movieProviderData[titleObj.title];
            if (!data) continue;

            const status = data.found
                ? (data.providerBadgeCount > 0 ? 'HAS BADGES' : 'NO BADGES')
                : 'NOT IN VIEW';
            const providerList = data.providers?.join(', ') || 'none';

            console.log(`${titleObj.priority ? '>>> ' : ''}${titleObj.title}: ${status} | Badges: ${providerList} | Expected: ${titleObj.expectProvider || 'any'}`);
        }

        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/multi-movie-check.png',
            fullPage: false
        });
    });

    test('Search and screenshot The Wrecking Crew individually', async ({ page }) => {
        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(5000);

        // First trigger provider data loading
        const filterBtns = page.locator('button').filter({ hasText: /filter/i });
        if (await filterBtns.count() > 0) {
            await filterBtns.first().click();
            await page.waitForTimeout(2000);
            // Close filter panel
            const closeBtns = page.locator('button').filter({ hasText: /close|x|✕/i });
            if (await closeBtns.count() > 0) await closeBtns.first().click();
        }

        // Wait for provider data to fully load
        await page.waitForTimeout(15000);

        // Now search for The Wrecking Crew
        const searchInput = page.locator('input[type="text"], input[type="search"], input[placeholder*="earch"]').first();
        if (await searchInput.count() > 0) {
            await searchInput.click();
            await searchInput.fill('Wrecking Crew');
            await page.waitForTimeout(3000);
        }

        // Get detailed info about the Wrecking Crew card
        const wcrewInfo = await page.evaluate(() => {
            const allH4 = document.querySelectorAll('h4');
            for (const h4 of allH4) {
                if (h4.textContent.toLowerCase().includes('wrecking crew')) {
                    // Navigate up to find the card container
                    let container = h4;
                    for (let i = 0; i < 5; i++) {
                        container = container.parentElement;
                        if (!container) break;
                    }

                    // Check for provider images
                    const provImgs = container ? container.querySelectorAll('img') : [];
                    const imgDetails = Array.from(provImgs).map(img => ({
                        alt: img.alt,
                        src: img.src?.substring(0, 100),
                        style: img.getAttribute('style'),
                        naturalWidth: img.naturalWidth,
                        naturalHeight: img.naturalHeight,
                        rendered: img.offsetWidth + 'x' + img.offsetHeight
                    }));

                    return {
                        found: true,
                        title: h4.textContent.trim(),
                        parentHTML: container?.outerHTML?.substring(0, 3000) || 'N/A',
                        allImages: imgDetails,
                        providerImages: imgDetails.filter(img =>
                            img.style?.includes('border-radius: 4px') ||
                            ['Netflix','Prime Video','Disney+','Hulu','Max','Apple TV+','Paramount+','Crave','Tubi','Peacock'].includes(img.alt)
                        )
                    };
                }
            }
            return { found: false };
        });

        if (wcrewInfo.found) {
            console.log('\n=== The Wrecking Crew Card Details ===');
            console.log('Title text:', wcrewInfo.title);
            console.log('Total images in card:', wcrewInfo.allImages.length);
            console.log('Provider badge images:', wcrewInfo.providerImages.length);

            for (const img of wcrewInfo.allImages) {
                console.log(`  IMG: alt="${img.alt}" | rendered=${img.rendered} | src=${img.src}`);
            }

            if (wcrewInfo.providerImages.length > 0) {
                console.log('\nProvider badges found:');
                for (const p of wcrewInfo.providerImages) {
                    console.log(`  ${p.alt}: ${p.src} (${p.rendered})`);
                }
            } else {
                console.log('\nNO PROVIDER BADGES found for The Wrecking Crew!');
            }

            console.log('\nCard HTML (truncated):', wcrewInfo.parentHTML.substring(0, 2000));
        } else {
            console.log('The Wrecking Crew was NOT FOUND in the search results!');
        }

        // Screenshot
        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/wrecking-crew-with-providers.png',
            fullPage: false
        });
    });

    test('Verify streaming filter buttons work', async ({ page }) => {
        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(5000);

        // Open filter panel
        const filterBtns = page.locator('button').filter({ hasText: /filter/i });
        if (await filterBtns.count() > 0) {
            await filterBtns.first().click();
            await page.waitForTimeout(2000);
        }

        // Check for streaming filter buttons
        const streamingBtns = page.locator('.streaming-btn, [data-provider]');
        const btnCount = await streamingBtns.count();
        console.log(`Found ${btnCount} streaming filter buttons`);

        // List all streaming filter buttons
        for (let i = 0; i < btnCount; i++) {
            const text = await streamingBtns.nth(i).textContent();
            const provider = await streamingBtns.nth(i).getAttribute('data-provider');
            console.log(`  Button: "${text}" (provider=${provider})`);
        }

        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/filter-panel.png',
            fullPage: false
        });

        // Click Prime Video filter
        const primeBtns = page.locator('[data-provider="9"]');
        if (await primeBtns.count() > 0) {
            await primeBtns.first().click();
            console.log('Clicked Prime Video filter');

            // Wait for provider data to load
            await page.waitForTimeout(15000);

            await page.screenshot({
                path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/prime-video-filter.png',
                fullPage: false
            });

            // Check what movies show up
            const primeMovies = await page.evaluate(() => {
                const titles = [];
                document.querySelectorAll('h4').forEach(h4 => {
                    if (h4.offsetParent !== null) { // visible
                        titles.push(h4.textContent.trim());
                    }
                });
                return titles.slice(0, 20);
            });
            console.log(`Prime Video filtered movies (first 20): ${primeMovies.join(', ')}`);
        }
    });
});
