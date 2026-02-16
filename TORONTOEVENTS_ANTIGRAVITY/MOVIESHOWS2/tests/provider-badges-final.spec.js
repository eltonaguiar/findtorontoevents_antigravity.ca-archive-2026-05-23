// @ts-check
const { test, expect } = require('@playwright/test');

const APP_URL = '/MOVIESHOWS2/app.html';

test.describe('MovieShows2 Provider Badges - Final Tests', () => {

    test('Open Search panel and find movies with provider badges', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(12000);

        // Open the search panel by calling the internal function
        await page.evaluate(() => {
            // Find the Search & Browse button via data attribute
            const btns = document.querySelectorAll('button[data-nav-handled="true"], button');
            for (const btn of btns) {
                const text = btn.textContent?.toLowerCase() || '';
                if (text.includes('search') || text.includes('browse')) {
                    btn.click();
                    return 'clicked search button: ' + btn.textContent?.trim();
                }
            }
            // Fallback - try to find any button with a search SVG icon
            for (const btn of btns) {
                const svg = btn.querySelector('svg');
                if (svg) {
                    const d = svg.innerHTML;
                    if (d.includes('21l-6-6') || d.includes('21 21l')) {
                        btn.click();
                        return 'clicked SVG search button';
                    }
                }
            }
            return 'no search button found';
        });

        await page.waitForTimeout(2000);

        // Check if search panel is open
        const searchPanelOpen = await page.evaluate(() => {
            const panel = document.getElementById('search-panel');
            return {
                exists: !!panel,
                rightPos: panel?.style.right,
                visible: panel?.offsetParent !== null,
                hasInput: !!document.getElementById('movie-search-input'),
                hasResults: !!document.getElementById('search-results'),
            };
        });
        console.log('Search panel state:', JSON.stringify(searchPanelOpen));

        // Take screenshot of search panel
        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/search-panel-open.png',
            fullPage: false
        });

        if (searchPanelOpen.hasInput) {
            // Wait for provider data to load
            await page.waitForTimeout(15000);

            // Check initial results (blank search shows all)
            const initialResults = await page.evaluate(() => {
                const results = document.getElementById('search-results');
                if (!results) return { error: 'no results container' };

                const cards = results.querySelectorAll('h4');
                const cardsWithProviders = [];
                const cardsWithoutProviders = [];

                results.querySelectorAll('div[style*="border-radius"]').forEach(card => {
                    const h4 = card.querySelector('h4');
                    const title = h4?.textContent?.trim() || 'unknown';
                    const providerImgs = card.querySelectorAll('img[style*="border-radius: 4px"]');

                    if (providerImgs.length > 0) {
                        cardsWithProviders.push({
                            title,
                            providers: Array.from(providerImgs).map(img => ({ alt: img.alt, src: img.src?.substring(0, 80) }))
                        });
                    } else {
                        cardsWithoutProviders.push(title);
                    }
                });

                return {
                    totalCards: cards.length,
                    withProviders: cardsWithProviders.length,
                    withoutProviders: cardsWithoutProviders.length,
                    providerDetails: cardsWithProviders.slice(0, 10),
                    noBadgeTitles: cardsWithoutProviders.slice(0, 10),
                    rawHTML: results.innerHTML?.substring(0, 2000),
                };
            });

            console.log(`\n=== Initial Search Results ===`);
            console.log(`Total cards: ${initialResults.totalCards}`);
            console.log(`Cards WITH provider badges: ${initialResults.withProviders}`);
            console.log(`Cards WITHOUT provider badges: ${initialResults.withoutProviders}`);

            if (initialResults.providerDetails?.length > 0) {
                console.log(`\nMovies with provider badges:`);
                for (const card of initialResults.providerDetails) {
                    console.log(`  "${card.title}": ${card.providers.map(p => p.alt).join(', ')}`);
                }
            }

            console.log(`\nMovies without badges (first 10): ${initialResults.noBadgeTitles?.join(', ')}`);
            console.log(`\nRaw search results HTML (first 2000): ${initialResults.rawHTML}`);

            await page.screenshot({
                path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/search-results-initial.png',
                fullPage: false
            });
        }
    });

    test('Search for The Wrecking Crew in search panel', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(12000);

        // Wait for all data to load
        await page.waitForFunction(() => {
            const logs = performance.getEntriesByType('resource');
            return logs.length > 20; // Wait for resources
        }, { timeout: 15000 }).catch(() => {});

        // Open search panel by dispatching to the internal handler
        await page.evaluate(() => {
            const btns = document.querySelectorAll('button');
            for (const btn of btns) {
                const text = btn.textContent?.toLowerCase() || '';
                if (text.includes('search') || text.includes('browse')) {
                    btn.click();
                    return;
                }
            }
            // Fallback: look for SVG search icon
            document.querySelectorAll('svg').forEach(svg => {
                const d = svg.innerHTML;
                if (d.includes('21l-6-6') || d.includes('21 21l') || d.includes('M21')) {
                    const parent = svg.closest('button, [role="button"]');
                    if (parent && !parent.textContent?.toLowerCase().includes('filter')) {
                        parent.click();
                    }
                }
            });
        });

        await page.waitForTimeout(3000);

        // Wait for provider data
        await page.waitForTimeout(15000);

        // Type in search
        const searchInput = page.locator('#movie-search-input');
        if (await searchInput.count() > 0) {
            await searchInput.fill('Wrecking Crew');
            await page.waitForTimeout(2000);

            const searchResults = await page.evaluate(() => {
                const results = document.getElementById('search-results');
                if (!results) return { error: 'no results' };

                const items = [];
                results.querySelectorAll('div').forEach(div => {
                    const h4 = div.querySelector('h4');
                    if (h4) {
                        const providerImgs = div.querySelectorAll('img[style*="border-radius: 4px"]');
                        const allImgs = div.querySelectorAll('img');
                        items.push({
                            title: h4.textContent?.trim(),
                            providerBadges: Array.from(providerImgs).map(img => ({
                                alt: img.alt,
                                src: img.src?.substring(0, 100),
                                loaded: img.naturalWidth > 0,
                            })),
                            totalImages: allImgs.length,
                            html: div.outerHTML?.substring(0, 800),
                        });
                    }
                });

                return {
                    resultCount: items.length,
                    items,
                    fullHTML: results.innerHTML?.substring(0, 3000),
                };
            });

            console.log(`\n=== Search for "Wrecking Crew" ===`);
            console.log(`Results found: ${searchResults.resultCount}`);

            if (searchResults.items?.length > 0) {
                for (const item of searchResults.items) {
                    console.log(`\n  Title: "${item.title}"`);
                    console.log(`  Total images: ${item.totalImages}`);
                    console.log(`  Provider badges: ${item.providerBadges.length}`);
                    for (const badge of item.providerBadges) {
                        console.log(`    - ${badge.alt}: loaded=${badge.loaded} src=${badge.src}`);
                    }
                    console.log(`  Card HTML: ${item.html}`);
                }
            } else {
                console.log('No results found for Wrecking Crew');
                console.log(`Full results HTML: ${searchResults.fullHTML}`);
            }

            await page.screenshot({
                path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/wrecking-crew-search-panel.png',
                fullPage: false
            });

            // Also search for other known titles
            for (const title of ['Stranger Things', 'Reacher', 'Severance', 'The Bear', 'The White Lotus']) {
                await searchInput.fill(title);
                await page.waitForTimeout(1500);

                const result = await page.evaluate((searchTitle) => {
                    const results = document.getElementById('search-results');
                    if (!results) return null;
                    const items = [];
                    results.querySelectorAll('h4').forEach(h4 => {
                        const card = h4.closest('div[style*="border-radius"]') || h4.parentElement?.parentElement;
                        const provImgs = card ? card.querySelectorAll('img[style*="border-radius: 4px"]') : [];
                        items.push({
                            title: h4.textContent?.trim(),
                            providers: Array.from(provImgs).map(img => img.alt),
                        });
                    });
                    return items;
                }, title);

                if (result && result.length > 0) {
                    for (const r of result) {
                        console.log(`Search "${title}": "${r.title}" | Providers: ${r.providers.length > 0 ? r.providers.join(', ') : 'NONE'}`);
                    }
                } else {
                    console.log(`Search "${title}": NO RESULTS`);
                }
            }
        } else {
            console.log('Search input not found!');
        }
    });

    test('Check provider data completeness in JavaScript context', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });
        // Wait for full load including staged background loading
        await page.waitForTimeout(30000);

        const providerAnalysis = await page.evaluate(() => {
            const cache = JSON.parse(localStorage.getItem('ms2_providerCache') || '{}');
            const cacheKeys = Object.keys(cache);

            // Analyze provider distribution
            const providerCounts = {};
            for (const key of cacheKeys) {
                const providers = cache[key];
                if (Array.isArray(providers)) {
                    for (const p of providers) {
                        providerCounts[p.name] = (providerCounts[p.name] || 0) + 1;
                    }
                }
            }

            // Check if Prime Video is in cache
            const primeVideoEntries = cacheKeys.filter(key => {
                const providers = cache[key];
                return Array.isArray(providers) && providers.some(p => p.name === 'Prime Video');
            });

            // Get sample Prime Video entries
            const primeVideoSamples = primeVideoEntries.slice(0, 10).map(key => ({
                key,
                providers: cache[key].map(p => p.name),
            }));

            return {
                totalCachedTitles: cacheKeys.length,
                providerDistribution: providerCounts,
                primeVideoCount: primeVideoEntries.length,
                primeVideoSamples,
                sampleEntry: cacheKeys.length > 0 ? { key: cacheKeys[0], data: cache[cacheKeys[0]] } : null,
            };
        });

        console.log('\n=== Provider Data Analysis ===');
        console.log(`Total cached titles: ${providerAnalysis.totalCachedTitles}`);
        console.log(`\nProvider distribution:`);
        for (const [name, count] of Object.entries(providerAnalysis.providerDistribution)) {
            console.log(`  ${name}: ${count} titles`);
        }
        console.log(`\nPrime Video total: ${providerAnalysis.primeVideoCount} titles`);
        console.log(`\nPrime Video samples:`);
        for (const s of providerAnalysis.primeVideoSamples) {
            console.log(`  ${s.key}: ${s.providers.join(', ')}`);
        }
        console.log(`\nSample cache entry: ${JSON.stringify(providerAnalysis.sampleEntry)}`);

        // Also check console logs for provider loading
        const provLogs = consoleLogs.filter(l => l.includes('Provider'));
        console.log(`\nProvider console logs:`);
        for (const l of provLogs) {
            console.log(`  ${l}`);
        }
    });

    test('Screenshot movies with provider badges in search results', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(12000);

        // Open search panel
        await page.evaluate(() => {
            document.querySelectorAll('button').forEach(btn => {
                const text = btn.textContent?.toLowerCase() || '';
                if (text.includes('search') || text.includes('browse')) btn.click();
            });
        });
        await page.waitForTimeout(3000);

        // Wait for provider data to load
        await page.waitForTimeout(20000);

        // Search for popular movies that should have providers
        const searchInput = page.locator('#movie-search-input');
        if (await searchInput.count() > 0) {
            // Search for something generic that should show provider badges
            await searchInput.fill('');
            await page.waitForTimeout(2000);

            await page.screenshot({
                path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/browse-results-with-badges.png',
                fullPage: false
            });

            // Click Prime Video streaming pill
            const primePill = page.locator('[data-sp="9"]');
            if (await primePill.count() > 0) {
                await primePill.click();
                await page.waitForTimeout(3000);

                await page.screenshot({
                    path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/prime-video-results.png',
                    fullPage: false
                });

                // Get the Prime Video filtered results
                const primeResults = await page.evaluate(() => {
                    const results = document.getElementById('search-results');
                    if (!results) return [];
                    const items = [];
                    results.querySelectorAll('h4').forEach(h4 => {
                        const card = h4.closest('div[style*="border-radius"]') || h4.parentElement?.parentElement;
                        const provImgs = card ? card.querySelectorAll('img[style*="border-radius: 4px"]') : [];
                        items.push({
                            title: h4.textContent?.trim(),
                            providers: Array.from(provImgs).map(img => img.alt),
                            cardHTML: card?.outerHTML?.substring(0, 500),
                        });
                    });
                    return items;
                });

                console.log(`\nPrime Video filter results: ${primeResults.length} titles`);
                for (const r of primeResults.slice(0, 15)) {
                    console.log(`  "${r.title}" | Badges: ${r.providers.length > 0 ? r.providers.join(', ') : 'NONE'}`);
                }

                // Show first card HTML for structure analysis
                if (primeResults.length > 0 && primeResults[0].cardHTML) {
                    console.log(`\nFirst card HTML: ${primeResults[0].cardHTML}`);
                }
            }
        }
    });
});
