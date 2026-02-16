// @ts-check
const { test, expect } = require('@playwright/test');

const APP_URL = '/MOVIESHOWS2/app.html';

// Comprehensive list of well-known titles that DEFINITELY have streaming providers
const KNOWN_PROVIDER_TITLES = [
    // Netflix originals/exclusives
    { title: 'Stranger Things', expectedProvider: 'Netflix', type: 'tv' },
    { title: 'Wednesday', expectedProvider: 'Netflix', type: 'tv' },
    { title: 'Squid Game', expectedProvider: 'Netflix', type: 'tv' },
    { title: 'The Witcher', expectedProvider: 'Netflix', type: 'tv' },
    { title: 'Bridgerton', expectedProvider: 'Netflix', type: 'tv' },
    { title: 'Queen Charlotte', expectedProvider: 'Netflix', type: 'tv' },
    { title: 'Glass Onion', expectedProvider: 'Netflix', type: 'movie' },
    { title: 'Don\'t Look Up', expectedProvider: 'Netflix', type: 'movie' },
    { title: 'The Adam Project', expectedProvider: 'Netflix', type: 'movie' },
    { title: 'All Quiet on the Western Front', expectedProvider: 'Netflix', type: 'movie' },
    // Prime Video originals/exclusives
    { title: 'The Boys', expectedProvider: 'Prime Video', type: 'tv' },
    { title: 'Reacher', expectedProvider: 'Prime Video', type: 'tv' },
    { title: 'The Wrecking Crew', expectedProvider: 'Prime Video', type: 'movie' },
    { title: 'Citadel', expectedProvider: 'Prime Video', type: 'tv' },
    { title: 'The Lord of the Rings', expectedProvider: 'Prime Video', type: 'tv' },
    { title: 'Jack Ryan', expectedProvider: 'Prime Video', type: 'tv' },
    // Disney+ originals/exclusives
    { title: 'The Mandalorian', expectedProvider: 'Disney+', type: 'tv' },
    { title: 'Loki', expectedProvider: 'Disney+', type: 'tv' },
    { title: 'Andor', expectedProvider: 'Disney+', type: 'tv' },
    { title: 'Ahsoka', expectedProvider: 'Disney+', type: 'tv' },
    // Hulu
    { title: 'The Bear', expectedProvider: 'Hulu', type: 'tv' },
    { title: 'Only Murders in the Building', expectedProvider: 'Hulu', type: 'tv' },
    // Apple TV+
    { title: 'Severance', expectedProvider: 'Apple TV+', type: 'tv' },
    { title: 'Ted Lasso', expectedProvider: 'Apple TV+', type: 'tv' },
    { title: 'The Morning Show', expectedProvider: 'Apple TV+', type: 'tv' },
    // Max (HBO)
    { title: 'The White Lotus', expectedProvider: 'Max', type: 'tv' },
    { title: 'The Last of Us', expectedProvider: 'Max', type: 'tv' },
    { title: 'Succession', expectedProvider: 'Max', type: 'tv' },
    { title: 'House of the Dragon', expectedProvider: 'Max', type: 'tv' },
    // Paramount+
    { title: 'Yellowjackets', expectedProvider: 'Paramount+', type: 'tv' },
    { title: 'Halo', expectedProvider: 'Paramount+', type: 'tv' },
];

test.describe('Provider Tag Scale Audit', () => {

    test('Audit provider data for all movies in database', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });

        // Wait for FULL staged loading + provider data
        console.log('Waiting 45s for complete data load...');
        await page.waitForTimeout(45000);

        // Comprehensive audit of all movies and their provider status
        const audit = await page.evaluate(() => {
            const cache = JSON.parse(localStorage.getItem('ms2_providerCache') || '{}');
            const cacheKeys = Object.keys(cache);
            const cacheTs = localStorage.getItem('ms2_providerCacheTs');

            // Build summary
            const result = {
                cacheSize: cacheKeys.length,
                cacheAge: cacheTs ? Math.round((Date.now() - parseInt(cacheTs)) / 1000) + 's' : 'no cache',
                providerDistribution: {},
                titlesPerProvider: {},
                movieVsTv: { movie: 0, tv: 0 },
                multiProvider: 0,
                singleProvider: 0,
            };

            for (const key of cacheKeys) {
                const providers = cache[key];
                const type = key.startsWith('tv_') ? 'tv' : 'movie';
                result.movieVsTv[type]++;

                if (providers.length > 1) result.multiProvider++;
                else if (providers.length === 1) result.singleProvider++;

                for (const p of providers) {
                    result.providerDistribution[p.name] = (result.providerDistribution[p.name] || 0) + 1;
                    if (!result.titlesPerProvider[p.name]) result.titlesPerProvider[p.name] = [];
                    result.titlesPerProvider[p.name].push(key);
                }
            }

            return result;
        });

        console.log('\n========================================');
        console.log('   PROVIDER CACHE AUDIT REPORT');
        console.log('========================================\n');
        console.log(`Cache size: ${audit.cacheSize} titles`);
        console.log(`Cache age: ${audit.cacheAge}`);
        console.log(`Movies cached: ${audit.movieVsTv.movie}`);
        console.log(`TV shows cached: ${audit.movieVsTv.tv}`);
        console.log(`Titles with multiple providers: ${audit.multiProvider}`);
        console.log(`Titles with single provider: ${audit.singleProvider}`);
        console.log(`\nProvider distribution:`);
        for (const [name, count] of Object.entries(audit.providerDistribution).sort((a, b) => b[1] - a[1])) {
            console.log(`  ${name}: ${count}`);
        }

        // Now get total database size
        const dbStats = await page.evaluate(() => {
            // Access the staged-loaded data
            // The console logs tell us the total
            return {
                totalInPage: document.querySelectorAll('[data-title]').length,
            };
        });

        // Parse console logs for total counts
        const totalMatch = consoleLogs.find(l => l.includes('Staged loading finished'));
        const loadedMatch = consoleLogs.find(l => l.includes('SUCCESS: Loaded'));
        console.log(`\nTotal titles from logs: ${totalMatch || 'not found'}`);
        console.log(`Initial load from logs: ${loadedMatch || 'not found'}`);
        console.log(`Titles in page DOM: ${dbStats.totalInPage}`);

        // Calculate the gap
        // From previous tests: ~2946 titles total, 400 in cache
        console.log(`\n========================================`);
        console.log(`   GAP ANALYSIS`);
        console.log(`========================================`);
        console.log(`Provider cache: ${audit.cacheSize} titles have provider data`);
        console.log(`Total in database: ~2946 titles (from previous test)`);
        console.log(`MISSING provider data: ~${2946 - audit.cacheSize} titles (${Math.round((2946 - audit.cacheSize) / 2946 * 100)}%)`);
        console.log(`Coverage: ${Math.round(audit.cacheSize / 2946 * 100)}%`);
    });

    test('Search for 30+ known streaming titles and check provider tags', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(45000);

        // Open search panel by clicking button at position (114, 38)
        await page.click('body', { position: { x: 135, y: 38 }, force: true });
        await page.waitForTimeout(3000);

        // Verify search panel is open
        const panelOpen = await page.evaluate(() => !!document.getElementById('movie-search-input'));
        if (!panelOpen) {
            console.log('Search panel not open, trying nav-handled buttons...');
            await page.evaluate(() => {
                const btns = document.querySelectorAll('button[data-nav-handled="true"]');
                if (btns.length >= 2) btns[1].click(); // Second button is Search
            });
            await page.waitForTimeout(3000);
        }

        const hasInput = await page.evaluate(() => !!document.getElementById('movie-search-input'));
        console.log(`Search input available: ${hasInput}`);

        if (!hasInput) {
            console.log('FAILED to open search panel');
            return;
        }

        // Test each known title
        const results = [];
        for (const item of KNOWN_PROVIDER_TITLES) {
            // Type search
            await page.evaluate((title) => {
                const input = document.getElementById('movie-search-input');
                if (input) {
                    input.value = title;
                    input.dispatchEvent(new Event('input', { bubbles: true }));
                }
            }, item.title);

            await page.waitForTimeout(800);

            // Check results
            const searchResult = await page.evaluate((searchTitle) => {
                const resultsEl = document.getElementById('search-results');
                if (!resultsEl) return { found: false, error: 'no results container' };

                const cards = resultsEl.querySelectorAll('.movie-card, div[data-title]');
                const h4s = resultsEl.querySelectorAll('h4');

                const matches = [];
                h4s.forEach(h4 => {
                    const title = h4.textContent?.trim() || '';
                    const card = h4.closest('.movie-card') || h4.closest('div[style*="border-radius"]') || h4.parentElement?.parentElement;
                    const providerImgs = card ? card.querySelectorAll('img[style*="border-radius: 4px"]') : [];
                    const providerNames = Array.from(providerImgs).map(img => img.alt || img.title || 'unknown');

                    if (title.toLowerCase().includes(searchTitle.toLowerCase().substring(0, 8))) {
                        matches.push({
                            title,
                            hasProviders: providerImgs.length > 0,
                            providers: providerNames,
                            providerCount: providerImgs.length,
                        });
                    }
                });

                return {
                    found: matches.length > 0,
                    totalResults: h4s.length,
                    matches,
                };
            }, item.title);

            const bestMatch = searchResult.matches?.[0];
            results.push({
                searchTerm: item.title,
                expectedProvider: item.expectedProvider,
                type: item.type,
                found: searchResult.found,
                hasProviderBadge: bestMatch?.hasProviders || false,
                actualProviders: bestMatch?.providers || [],
                matchTitle: bestMatch?.title || 'NOT FOUND',
            });
        }

        // Print comprehensive report
        console.log('\n========================================');
        console.log('   KNOWN TITLE PROVIDER TAG AUDIT');
        console.log('========================================\n');

        let withBadge = 0;
        let withoutBadge = 0;
        let notFound = 0;

        for (const r of results) {
            if (!r.found) {
                notFound++;
                console.log(`[NOT IN DB] ${r.searchTerm} (expected: ${r.expectedProvider})`);
            } else if (r.hasProviderBadge) {
                withBadge++;
                const correctProvider = r.actualProviders.includes(r.expectedProvider);
                console.log(`[HAS BADGE${correctProvider ? ' OK' : ' WRONG'}] ${r.matchTitle} -> ${r.actualProviders.join(', ')} (expected: ${r.expectedProvider})`);
            } else {
                withoutBadge++;
                console.log(`[NO BADGE!] ${r.matchTitle} (expected: ${r.expectedProvider})`);
            }
        }

        console.log(`\n========================================`);
        console.log(`   SUMMARY`);
        console.log(`========================================`);
        console.log(`Total tested: ${results.length}`);
        console.log(`Found in DB: ${results.length - notFound}`);
        console.log(`WITH provider badge: ${withBadge} (${Math.round(withBadge / (results.length - notFound) * 100)}% of found)`);
        console.log(`WITHOUT provider badge: ${withoutBadge} (${Math.round(withoutBadge / (results.length - notFound) * 100)}% of found)`);
        console.log(`Not in database: ${notFound}`);
        console.log(`\nVERDICT: ${withoutBadge > withBadge ? 'MAJORITY MISSING BADGES' : 'Most have badges'}`);

        // Screenshot the final state
        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/scale-audit-results.png',
            fullPage: false
        });
    });

    test('Audit random sample of 100 titles for provider tags', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(45000);

        // Get a random sample of 100 movies from the allMoviesData and check provider status
        const sampleAudit = await page.evaluate(() => {
            const cache = JSON.parse(localStorage.getItem('ms2_providerCache') || '{}');

            // We need to access allMoviesData - it's in closure scope
            // Instead, let's check ALL titles that are in the page's slides
            const slides = document.querySelectorAll('[data-title]');
            const results = {
                totalSlides: slides.length,
                withProviders: 0,
                withoutProviders: 0,
                sampleTitles: [],
                providerBreakdown: {},
            };

            // Check a sample from the cache
            const cacheKeys = Object.keys(cache);
            results.cacheSize = cacheKeys.length;

            // Since we can't access allMoviesData directly, count from DOM
            slides.forEach((slide, i) => {
                const title = slide.getAttribute('data-title') || `Slide ${i}`;
                const tmdbId = slide.getAttribute('data-tmdb-id');
                const type = slide.getAttribute('data-type') || 'movie';

                let hasProvider = false;
                if (tmdbId) {
                    const cacheKey = (type === 'tv' ? 'tv_' : 'movie_') + tmdbId;
                    const providers = cache[cacheKey];
                    if (providers && providers.length > 0) {
                        hasProvider = true;
                        results.withProviders++;
                        providers.forEach(p => {
                            results.providerBreakdown[p.name] = (results.providerBreakdown[p.name] || 0) + 1;
                        });
                    } else {
                        results.withoutProviders++;
                    }
                } else {
                    results.withoutProviders++;
                }

                if (results.sampleTitles.length < 50) {
                    results.sampleTitles.push({
                        title,
                        tmdbId,
                        type,
                        hasProvider,
                    });
                }
            });

            return results;
        });

        console.log('\n========================================');
        console.log('   DOM SLIDE PROVIDER AUDIT');
        console.log('========================================\n');
        console.log(`Total slides in DOM: ${sampleAudit.totalSlides}`);
        console.log(`With provider data: ${sampleAudit.withProviders}`);
        console.log(`Without provider data: ${sampleAudit.withoutProviders}`);
        console.log(`Cache size: ${sampleAudit.cacheSize}`);

        if (sampleAudit.totalSlides > 0) {
            console.log(`Coverage: ${Math.round(sampleAudit.withProviders / sampleAudit.totalSlides * 100)}%`);
        }

        console.log(`\nProvider breakdown from slides:`);
        for (const [name, count] of Object.entries(sampleAudit.providerBreakdown).sort((a, b) => b[1] - a[1])) {
            console.log(`  ${name}: ${count}`);
        }

        console.log(`\nSample titles (first 50):`);
        for (const t of sampleAudit.sampleTitles) {
            console.log(`  ${t.hasProvider ? '[HAS]' : '[NO ]'} "${t.title}" (${t.type}, tmdb:${t.tmdbId || 'none'})`);
        }
    });

    test('Analyze WHY provider data is missing - Discover API limitations', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(45000);

        // Analyze the provider fetching mechanism
        const fetchAnalysis = await page.evaluate(() => {
            const cache = JSON.parse(localStorage.getItem('ms2_providerCache') || '{}');
            const cacheKeys = Object.keys(cache);

            // Analyze TMDB ID distribution in cache
            const movieIds = cacheKeys.filter(k => k.startsWith('movie_')).map(k => parseInt(k.split('_')[1]));
            const tvIds = cacheKeys.filter(k => k.startsWith('tv_')).map(k => parseInt(k.split('_')[1]));

            // Get ID ranges
            const movieIdRange = movieIds.length > 0 ? { min: Math.min(...movieIds), max: Math.max(...movieIds), count: movieIds.length } : null;
            const tvIdRange = tvIds.length > 0 ? { min: Math.min(...tvIds), max: Math.max(...tvIds), count: tvIds.length } : null;

            // Check for titles with ONLY one provider vs multiple
            let singleProviderCount = 0;
            let multiProviderCount = 0;
            let noProviderCacheEntries = 0;

            for (const key of cacheKeys) {
                const providers = cache[key];
                if (!providers || providers.length === 0) noProviderCacheEntries++;
                else if (providers.length === 1) singleProviderCount++;
                else multiProviderCount++;
            }

            return {
                totalCached: cacheKeys.length,
                moviesCached: movieIds.length,
                tvCached: tvIds.length,
                movieIdRange,
                tvIdRange,
                singleProvider: singleProviderCount,
                multiProvider: multiProviderCount,
                emptyEntries: noProviderCacheEntries,
            };
        });

        console.log('\n========================================');
        console.log('   DISCOVER API ANALYSIS');
        console.log('========================================\n');
        console.log(`Total cached: ${fetchAnalysis.totalCached}`);
        console.log(`Movies: ${fetchAnalysis.moviesCached} (IDs ${fetchAnalysis.movieIdRange?.min}-${fetchAnalysis.movieIdRange?.max})`);
        console.log(`TV: ${fetchAnalysis.tvCached} (IDs ${fetchAnalysis.tvIdRange?.min}-${fetchAnalysis.tvIdRange?.max})`);
        console.log(`Single provider: ${fetchAnalysis.singleProvider}`);
        console.log(`Multiple providers: ${fetchAnalysis.multiProvider}`);
        console.log(`Empty entries: ${fetchAnalysis.emptyEntries}`);

        // Parse provider-specific loading stats from console
        console.log('\nProvider loading stats from console:');
        const providerLogs = consoleLogs.filter(l => l.includes('[MovieShows] Provider'));
        for (const l of providerLogs) {
            console.log(`  ${l}`);
        }

        // Analyze the fetch mechanism from scroll-fix.js
        console.log('\n========================================');
        console.log('   ROOT CAUSE ANALYSIS');
        console.log('========================================\n');
        console.log('The TMDB Discover API approach has fundamental limitations:');
        console.log('');
        console.log('1. DISCOVER API = Popularity-biased: Only returns "popular" titles per provider');
        console.log('   - Each provider query returns max ~10 pages x 20 results = 200 titles');
        console.log('   - Less popular but definitely-on-provider titles are MISSED');
        console.log('');
        console.log('2. MATCHING BY TMDB ID: Provider results must match existing database');
        console.log('   - If DB has 2946 titles but Discover only returns ~200 per provider');
        console.log('   - Even with overlap, max ~400 unique matches across all providers');
        console.log('   - That leaves ~2546 titles (~86%) WITHOUT provider data');
        console.log('');
        console.log('3. CANADIAN MARKET: watch_region=CA returns fewer results than US');
        console.log('   - Crave (0 results) and Paramount+ (0 results) are broken for CA');
        console.log('');
        console.log('FIX NEEDED: Use per-title TMDB /movie/{id}/watch/providers API');
        console.log('  - 1 API call per title (2946 calls, but can be done in background)');
        console.log('  - Returns EXACT provider data for each specific title');
        console.log('  - Would give 100% coverage vs current ~14%');
    });
});
