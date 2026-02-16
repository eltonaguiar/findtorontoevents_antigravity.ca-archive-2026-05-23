// @ts-check
const { test, expect } = require('@playwright/test');

const APP_URL = '/MOVIESHOWS2/app.html';

test.describe('MovieShows2 Provider Badges V2', () => {

    test('Deep DOM inspection - find all movie cards and provider elements', async ({ page }) => {
        // Collect console messages
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });

        // Wait for app to fully load (it's a Next.js SSR app with JS hydration)
        await page.waitForTimeout(8000);

        // Deep DOM inspection
        const domInfo = await page.evaluate(() => {
            const info = {
                totalElements: document.querySelectorAll('*').length,
                allImages: document.querySelectorAll('img').length,
                allH4: document.querySelectorAll('h4').length,
                allH3: document.querySelectorAll('h3').length,
                allH2: document.querySelectorAll('h2').length,
                allButtons: document.querySelectorAll('button').length,
                allInputs: document.querySelectorAll('input').length,
                allDivs: document.querySelectorAll('div').length,
                bodyText: document.body?.innerText?.substring(0, 500),
                // Look for any text containing movie titles
                wreckerCrewMentions: document.body?.innerHTML?.match(/Wrecking Crew/gi)?.length || 0,
                // Look for provider-related data in the DOM
                providerMentions: document.body?.innerHTML?.match(/Prime Video|Netflix|Disney\+|Hulu/gi)?.length || 0,
                // Check for tmdb image URLs
                tmdbImages: document.querySelectorAll('img[src*="tmdb"], img[src*="image.tmdb"]').length,
                // Check for Next.js data
                nextData: !!document.querySelector('#__NEXT_DATA__'),
                nextDataContent: document.querySelector('#__NEXT_DATA__')?.textContent?.substring(0, 500),
            };

            // Find all image sources
            const imgSrcs = [];
            document.querySelectorAll('img').forEach(img => {
                imgSrcs.push({ src: img.src?.substring(0, 120), alt: img.alt, size: img.width + 'x' + img.height });
            });
            info.imageSources = imgSrcs.slice(0, 30);

            // Find all visible text blocks that might be movie titles
            const visibleH4s = [];
            document.querySelectorAll('h4').forEach(h4 => {
                visibleH4s.push({ text: h4.textContent?.trim(), visible: h4.offsetParent !== null });
            });
            info.h4Elements = visibleH4s;

            // Look for movie data in script tags
            const scripts = document.querySelectorAll('script');
            let movieDataFound = false;
            scripts.forEach(s => {
                if (s.textContent?.includes('allMoviesData') || s.textContent?.includes('movies')) {
                    movieDataFound = true;
                }
            });
            info.movieDataInScripts = movieDataFound;

            return info;
        });

        console.log('\n=== DOM Inspection Results ===');
        console.log(`Total elements: ${domInfo.totalElements}`);
        console.log(`Images: ${domInfo.allImages}`);
        console.log(`H4: ${domInfo.allH4}, H3: ${domInfo.allH3}, H2: ${domInfo.allH2}`);
        console.log(`Buttons: ${domInfo.allButtons}, Inputs: ${domInfo.allInputs}`);
        console.log(`TMDB images: ${domInfo.tmdbImages}`);
        console.log(`Wrecking Crew mentions in HTML: ${domInfo.wreckerCrewMentions}`);
        console.log(`Provider text mentions: ${domInfo.providerMentions}`);
        console.log(`Has __NEXT_DATA__: ${domInfo.nextData}`);
        console.log(`Movie data in scripts: ${domInfo.movieDataInScripts}`);
        console.log(`\nBody text (first 500 chars): ${domInfo.bodyText}`);
        console.log(`\nImage sources (first 30):`);
        for (const img of domInfo.imageSources) {
            console.log(`  ${img.alt || 'no-alt'}: ${img.src} (${img.size})`);
        }
        console.log(`\nH4 elements:`);
        for (const h4 of domInfo.h4Elements) {
            console.log(`  "${h4.text}" visible=${h4.visible}`);
        }
    });

    test('Scroll down to find movie card rows', async ({ page }) => {
        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(8000);

        // Scroll down progressively and check for movie cards
        for (let i = 0; i < 10; i++) {
            await page.evaluate((scrollY) => window.scrollTo(0, scrollY), i * 500);
            await page.waitForTimeout(500);
        }

        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/scrolled-down.png',
            fullPage: false
        });

        // Check for any lazy-loaded content
        const afterScrollInfo = await page.evaluate(() => {
            return {
                totalH4: document.querySelectorAll('h4').length,
                totalImages: document.querySelectorAll('img').length,
                scrollHeight: document.documentElement.scrollHeight,
                viewportHeight: window.innerHeight,
                // Look for card-like containers
                cardLikeElements: document.querySelectorAll('[class*="card"], [class*="Card"], [class*="movie"], [class*="Movie"]').length,
                // Check for the scroll-fix.js created elements
                movieItems: document.querySelectorAll('[data-movie-id], [data-idx], [data-tmdb]').length,
            };
        });

        console.log('\nAfter scrolling:');
        console.log(`H4 elements: ${afterScrollInfo.totalH4}`);
        console.log(`Total images: ${afterScrollInfo.totalImages}`);
        console.log(`Page scroll height: ${afterScrollInfo.scrollHeight}`);
        console.log(`Card-like elements: ${afterScrollInfo.cardLikeElements}`);
        console.log(`Movie items with data attributes: ${afterScrollInfo.movieItems}`);
    });

    test('Check allMoviesData and provider cache from JS context', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(10000);

        // Try to access the internal movie data through evaluation
        const jsData = await page.evaluate(() => {
            const result = {
                localStorageKeys: Object.keys(localStorage),
                providerCache: null,
                providerCacheSize: 0,
                wreckerCrewInCache: false,
            };

            // Check provider cache
            try {
                const cache = JSON.parse(localStorage.getItem('ms2_providerCache') || '{}');
                result.providerCacheSize = Object.keys(cache).length;

                // Look for any entry that might be The Wrecking Crew
                // Check a few sample entries
                const keys = Object.keys(cache);
                result.sampleCacheEntries = {};
                for (const key of keys.slice(0, 5)) {
                    result.sampleCacheEntries[key] = cache[key];
                }

                // Look for specific TMDB IDs we might know
                // The Wrecking Crew (1968) TMDB ID: 19957
                // The Wrecking Crew (2000) TMDB ID: 320069
                for (const possibleKey of ['movie_19957', 'movie_320069', 'movie_1292085', 'tv_19957']) {
                    if (cache[possibleKey]) {
                        result.wreckerCrewInCache = true;
                        result.wreckerCrewCacheEntry = { key: possibleKey, data: cache[possibleKey] };
                    }
                }
            } catch (e) {
                result.cacheError = e.message;
            }

            return result;
        });

        console.log('\n=== JavaScript Context Data ===');
        console.log(`localStorage keys: ${jsData.localStorageKeys.join(', ')}`);
        console.log(`Provider cache size: ${jsData.providerCacheSize}`);
        console.log(`Wrecking Crew in cache: ${jsData.wreckerCrewInCache}`);
        if (jsData.wreckerCrewCacheEntry) {
            console.log(`Wrecking Crew cache entry:`, JSON.stringify(jsData.wreckerCrewCacheEntry));
        }
        console.log(`Sample cache entries:`, JSON.stringify(jsData.sampleCacheEntries, null, 2));

        // Check all provider-related console logs
        const providerLogs = consoleLogs.filter(l =>
            l.toLowerCase().includes('provider') ||
            l.toLowerCase().includes('movieshows') ||
            l.toLowerCase().includes('streaming') ||
            l.toLowerCase().includes('loaded')
        );
        console.log('\nProvider-related console logs:');
        for (const log of providerLogs) {
            console.log(`  ${log}`);
        }
    });

    test('Interact with the app - click through tabs and search', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(8000);

        // Find the tab bar (Movies, Now Playing, Motivation, etc.)
        const allButtons = await page.evaluate(() => {
            const btns = [];
            document.querySelectorAll('button, [role="button"], [onclick]').forEach(btn => {
                btns.push({
                    text: btn.textContent?.trim()?.substring(0, 50),
                    tag: btn.tagName,
                    classes: btn.className?.substring(0, 80),
                    id: btn.id,
                    visible: btn.offsetParent !== null
                });
            });
            return btns;
        });
        console.log('\nAll buttons/clickable elements:');
        for (const btn of allButtons) {
            console.log(`  [${btn.tag}] "${btn.text}" id="${btn.id}" class="${btn.classes}" visible=${btn.visible}`);
        }

        // Try clicking the search icon or button
        const searchBtn = page.locator('[class*="search"], [id*="search"], button:has-text("search"), svg').first();
        console.log(`Search button found: ${await searchBtn.count() > 0}`);

        // Look for the bottom card row area - the app likely uses TikTok-style vertical scrolling
        // The scroll-fix.js builds cards dynamically via createMovieCard()
        const cardInfo = await page.evaluate(() => {
            // Look for dynamically created cards (the scroll-fix.js creates these)
            const allDivs = document.querySelectorAll('div');
            let cardCandidates = 0;
            let cardsWithH4 = 0;
            let cardsWithPosters = 0;
            const sampleCards = [];

            for (const div of allDivs) {
                // The cards created by scroll-fix.js have inline styles with border-radius, overflow hidden
                const style = div.getAttribute('style') || '';
                if (style.includes('border-radius') && style.includes('overflow') && div.querySelector('img')) {
                    cardCandidates++;
                    const h4 = div.querySelector('h4');
                    if (h4) cardsWithH4++;
                    const poster = div.querySelector('img[src*="tmdb"]');
                    if (poster) cardsWithPosters++;

                    if (sampleCards.length < 3) {
                        sampleCards.push({
                            html: div.outerHTML.substring(0, 600),
                            hasH4: !!h4,
                            h4Text: h4?.textContent?.trim(),
                            imgCount: div.querySelectorAll('img').length,
                            providerImgs: div.querySelectorAll('img[style*="border-radius: 4px"]').length,
                        });
                    }
                }
            }

            return { cardCandidates, cardsWithH4, cardsWithPosters, sampleCards };
        });

        console.log(`\nCard-like elements: ${cardInfo.cardCandidates}`);
        console.log(`Cards with H4 (title): ${cardInfo.cardsWithH4}`);
        console.log(`Cards with TMDB posters: ${cardInfo.cardsWithPosters}`);
        for (const card of cardInfo.sampleCards) {
            console.log(`\nSample card: "${card.h4Text}" | imgs=${card.imgCount} | providerBadges=${card.providerImgs}`);
            console.log(`HTML: ${card.html}`);
        }

        // Screenshot bottom of page
        await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
        await page.waitForTimeout(1000);
        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/bottom-of-page.png',
            fullPage: false
        });
    });

    test('Full page screenshot to see complete layout', async ({ page }) => {
        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(8000);

        // Take full page screenshot
        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/full-page.png',
            fullPage: true
        });

        // Also check what the video-info area contains
        const videoInfo = await page.evaluate(() => {
            // The app seems to show one movie at a time with trailer video
            // Check for the current movie info displayed
            const bodyHTML = document.body.innerHTML;

            // Find provider badge related sections near the currently displayed movie
            const providerSections = [];
            const providerImgs = document.querySelectorAll('img[style*="border-radius: 4px"]');
            providerImgs.forEach(img => {
                providerSections.push({
                    alt: img.alt,
                    src: img.src?.substring(0, 100),
                    parentText: img.parentElement?.textContent?.trim()?.substring(0, 100)
                });
            });

            // Check for any streaming text indicators
            const streamingText = [];
            const allText = document.body.innerText;
            const streamingMatches = allText.match(/(Netflix|Prime Video|Disney\+|Hulu|Max|Apple TV\+|Paramount\+|Crave|Tubi|Peacock|In Theatres?|Streaming Now|Cineplex)/gi);

            return {
                providerBadgeImages: providerSections,
                streamingTextMatches: streamingMatches || [],
                pageTitle: document.title,
                currentMovieTitle: document.querySelector('h1, h2, h3')?.textContent?.trim()?.substring(0, 100),
            };
        });

        console.log('\n=== Current page state ===');
        console.log(`Page title: ${videoInfo.pageTitle}`);
        console.log(`Current movie: ${videoInfo.currentMovieTitle}`);
        console.log(`Provider badge images: ${videoInfo.providerBadgeImages.length}`);
        for (const p of videoInfo.providerBadgeImages) {
            console.log(`  Badge: ${p.alt} | src: ${p.src}`);
        }
        console.log(`Streaming text mentions: ${videoInfo.streamingTextMatches.join(', ')}`);
    });

    test('Examine Next.js rendered content for The Wrecking Crew', async ({ page }) => {
        await page.goto(APP_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(8000);

        const pageAnalysis = await page.evaluate(() => {
            const html = document.body.innerHTML;

            // Count all Wrecking Crew references
            const wcrewMatches = html.match(/[Ww]recking\s*[Cc]rew/g);

            // Find the data payload (Next.js embeds data)
            const nextDataEl = document.getElementById('__NEXT_DATA__');
            let nextData = null;
            let wcrewInNextData = false;
            if (nextDataEl) {
                try {
                    nextData = JSON.parse(nextDataEl.textContent);
                    wcrewInNextData = nextDataEl.textContent.includes('Wrecking Crew');
                } catch (e) {}
            }

            // Search through all script tags
            let wcrewInScripts = false;
            let scriptWithWcrew = null;
            document.querySelectorAll('script').forEach(s => {
                if (s.textContent?.includes('Wrecking Crew')) {
                    wcrewInScripts = true;
                    // Find the context around the mention
                    const idx = s.textContent.indexOf('Wrecking Crew');
                    scriptWithWcrew = s.textContent.substring(Math.max(0, idx - 200), idx + 200);
                }
            });

            // Check inline data/JSON in the HTML
            let wcrewInData = false;
            document.querySelectorAll('script[type="application/json"]').forEach(s => {
                if (s.textContent?.includes('Wrecking Crew')) {
                    wcrewInData = true;
                }
            });

            return {
                wcrewInHTML: wcrewMatches?.length || 0,
                wcrewInNextData,
                wcrewInScripts,
                wcrewInAppJSON: wcrewInData,
                scriptContext: scriptWithWcrew,
                hasNextData: !!nextData,
            };
        });

        console.log('\n=== Wrecking Crew Search ===');
        console.log(`In HTML: ${pageAnalysis.wcrewInHTML} mentions`);
        console.log(`In __NEXT_DATA__: ${pageAnalysis.wcrewInNextData}`);
        console.log(`In script tags: ${pageAnalysis.wcrewInScripts}`);
        console.log(`In app JSON: ${pageAnalysis.wcrewInAppJSON}`);
        if (pageAnalysis.scriptContext) {
            console.log(`Script context: ${pageAnalysis.scriptContext}`);
        }
    });

    test('Wait for full hydration and interact with search overlay', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(10000);

        // The app has a search functionality - check how it's activated
        // Look for search icon in the top bar
        const searchElements = await page.evaluate(() => {
            const results = [];
            // Look for SVG search icons or search-related elements
            document.querySelectorAll('svg, [class*="search"], [id*="search"], [aria-label*="search"]').forEach(el => {
                results.push({
                    tag: el.tagName,
                    id: el.id,
                    class: el.className?.toString()?.substring(0, 80),
                    ariaLabel: el.getAttribute('aria-label'),
                    clickable: el.closest('button, a, [onclick]') !== null,
                    text: el.textContent?.trim()?.substring(0, 30),
                    rect: el.getBoundingClientRect()
                });
            });
            return results;
        });

        console.log('Search-related elements:');
        for (const el of searchElements.slice(0, 20)) {
            console.log(`  [${el.tag}] id="${el.id}" class="${el.class}" aria="${el.ariaLabel}" clickable=${el.clickable} pos=${Math.round(el.rect.x)},${Math.round(el.rect.y)}`);
        }

        // Try pressing Ctrl+K or / to open search (common patterns)
        await page.keyboard.press('/');
        await page.waitForTimeout(1000);

        let searchOpened = await page.evaluate(() => {
            const inputs = document.querySelectorAll('input:not([type="hidden"])');
            for (const input of inputs) {
                if (input.offsetParent !== null) return { found: true, placeholder: input.placeholder, type: input.type };
            }
            return { found: false };
        });
        console.log(`After pressing /: search input visible = ${searchOpened.found}`);

        if (!searchOpened.found) {
            await page.keyboard.press('Escape');
            await page.waitForTimeout(500);
            // Try clicking search icon at top-right area
            await page.click('body', { position: { x: 1200, y: 30 } });
            await page.waitForTimeout(1000);
        }

        // Try the search panel from scroll-fix.js (it creates a search overlay)
        // The search is triggered by clicking a search button in the bottom nav
        const bottomNav = await page.evaluate(() => {
            const btns = [];
            // Look for bottom navigation elements (position fixed/absolute at bottom)
            document.querySelectorAll('button, [role="button"]').forEach(btn => {
                const rect = btn.getBoundingClientRect();
                if (rect.bottom > window.innerHeight - 100) {
                    btns.push({
                        text: btn.textContent?.trim()?.substring(0, 30),
                        x: Math.round(rect.x),
                        y: Math.round(rect.y),
                        width: Math.round(rect.width),
                        height: Math.round(rect.height),
                        id: btn.id,
                    });
                }
            });
            return btns;
        });
        console.log('\nBottom nav buttons:');
        for (const btn of bottomNav) {
            console.log(`  "${btn.text}" at (${btn.x},${btn.y}) ${btn.width}x${btn.height} id=${btn.id}`);
        }

        // Take a screenshot of current state
        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/interaction-state.png',
            fullPage: false
        });
    });

    test('Use search to find Wrecking Crew after triggering provider load', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(10000);

        // Step 1: Find and click the search button/icon in the nav bar
        // The scroll-fix.js creates a bottom nav with icons
        const clickedSearch = await page.evaluate(() => {
            // Try to find search button by looking for magnifying glass icon or search text
            const allEls = document.querySelectorAll('button, [role="button"], [onclick]');
            for (const el of allEls) {
                const text = el.textContent?.trim();
                const ariaLabel = el.getAttribute('aria-label');
                if (text?.includes('Search') || text?.includes('🔍') || ariaLabel?.includes('search') || ariaLabel?.includes('Search')) {
                    el.click();
                    return { clicked: true, text, ariaLabel };
                }
            }
            // Also check SVGs that might be search icons
            const svgs = document.querySelectorAll('svg');
            for (const svg of svgs) {
                const parent = svg.closest('button, [role="button"], [onclick], div[style*="cursor"]');
                if (parent) {
                    // Check if this SVG looks like a search icon (has a circle and line)
                    const paths = svg.querySelectorAll('path, circle, line');
                    if (paths.length >= 2 && paths.length <= 4) {
                        const d = svg.innerHTML;
                        if (d.includes('circle') || d.includes('M21') || d.includes('search')) {
                            parent.click();
                            return { clicked: true, text: 'SVG search icon' };
                        }
                    }
                }
            }
            return { clicked: false };
        });

        console.log(`Clicked search: ${JSON.stringify(clickedSearch)}`);
        await page.waitForTimeout(2000);

        // Step 2: Check if search input appeared
        const searchInput = page.locator('input[type="text"], input[type="search"]').first();
        const inputVisible = await searchInput.isVisible().catch(() => false);
        console.log(`Search input visible: ${inputVisible}`);

        if (inputVisible) {
            await searchInput.fill('Wrecking Crew');
            await page.waitForTimeout(3000);

            await page.screenshot({
                path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/search-for-wrecking-crew.png',
                fullPage: false
            });

            // Check results
            const results = await page.evaluate(() => {
                const cards = [];
                // Look for search result cards
                document.querySelectorAll('h4').forEach(h4 => {
                    if (h4.offsetParent !== null) {
                        const card = h4.closest('div[style*="border-radius"]') || h4.parentElement?.parentElement;
                        const imgs = card ? card.querySelectorAll('img') : [];
                        const providerImgs = card ? card.querySelectorAll('img[style*="border-radius: 4px"]') : [];

                        cards.push({
                            title: h4.textContent?.trim(),
                            totalImgs: imgs.length,
                            providerImgs: providerImgs.length,
                            providerNames: Array.from(providerImgs).map(img => img.alt),
                            cardHTML: card?.innerHTML?.substring(0, 500),
                        });
                    }
                });
                return cards;
            });

            console.log(`\nSearch results: ${results.length} cards`);
            for (const r of results) {
                console.log(`  "${r.title}" | ${r.totalImgs} images | ${r.providerImgs} provider badges | providers: ${r.providerNames.join(', ')}`);
            }
        } else {
            console.log('Search input not found - trying alternative approach');

            // Take screenshot of current state
            await page.screenshot({
                path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/no-search-input.png',
                fullPage: false
            });
        }

        // Filter provider logs
        const providerLogs = consoleLogs.filter(l => l.includes('[MovieShows]'));
        console.log('\nMovieShows console logs:');
        for (const log of providerLogs) {
            console.log(`  ${log}`);
        }
    });
});
