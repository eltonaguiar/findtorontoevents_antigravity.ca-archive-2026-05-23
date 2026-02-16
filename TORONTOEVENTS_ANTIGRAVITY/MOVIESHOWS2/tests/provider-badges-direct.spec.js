// @ts-check
const { test, expect } = require('@playwright/test');

const APP_URL = '/MOVIESHOWS2/app.html';

test.describe('MovieShows2 Provider Badges - Direct Tests', () => {

    test('Use keyboard / to open search, type, and check badges', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });

        // Wait for full initialization + staged loading + provider data
        console.log('Waiting 35s for full data load (staged loading + provider data)...');
        await page.waitForTimeout(35000);

        // Press / to open search (we confirmed this works in earlier test)
        await page.keyboard.press('/');
        await page.waitForTimeout(2000);

        // Check if we can find the search input
        const inputStatus = await page.evaluate(() => {
            // Check for search-panel and movie-search-input
            const panel = document.getElementById('search-panel');
            const input = document.getElementById('movie-search-input');

            // Also check all visible inputs
            const allInputs = [];
            document.querySelectorAll('input').forEach(inp => {
                allInputs.push({
                    id: inp.id,
                    type: inp.type,
                    placeholder: inp.placeholder,
                    visible: inp.offsetParent !== null,
                    value: inp.value,
                });
            });

            return {
                searchPanelExists: !!panel,
                searchPanelRight: panel?.style.right,
                searchInputExists: !!input,
                searchInputVisible: input?.offsetParent !== null,
                allInputs,
            };
        });

        console.log('After pressing /:', JSON.stringify(inputStatus, null, 2));

        // If search input exists, use it
        if (inputStatus.searchInputExists) {
            const input = page.locator('#movie-search-input');
            await input.fill('');
            await page.waitForTimeout(1000);

            // Get browse results (empty search = browse all)
            const browseResults = await page.evaluate(() => {
                const r = document.getElementById('search-results');
                if (!r) return { error: 'no results container' };
                const h4s = r.querySelectorAll('h4');
                const items = [];
                h4s.forEach(h4 => {
                    const card = h4.closest('div') || h4.parentElement;
                    const container = card?.parentElement;
                    const provImgs = container ? container.querySelectorAll('img[style*="border-radius: 4px"]') : [];
                    items.push({
                        title: h4.textContent?.trim(),
                        provBadges: Array.from(provImgs).map(img => img.alt),
                    });
                });
                return { count: items.length, items: items.slice(0, 20) };
            });

            console.log(`\nBrowse results: ${browseResults.count} items`);
            for (const item of (browseResults.items || [])) {
                const badgeStr = item.provBadges.length > 0 ? item.provBadges.join(', ') : 'NO BADGES';
                console.log(`  "${item.title}": ${badgeStr}`);
            }

            // Search for Wrecking Crew
            await input.fill('Wrecking Crew');
            await page.waitForTimeout(2000);

            const wcrewResults = await page.evaluate(() => {
                const r = document.getElementById('search-results');
                return r ? r.innerHTML?.substring(0, 3000) : 'no results container';
            });
            console.log(`\n=== Wrecking Crew Search Results HTML ===\n${wcrewResults}`);

            await page.screenshot({
                path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/search-via-slash-wrecking-crew.png',
                fullPage: false
            });
        } else {
            // Try to find any focused input
            console.log('movie-search-input not found. Trying focused element...');

            const focused = await page.evaluate(() => {
                const el = document.activeElement;
                return {
                    tag: el?.tagName,
                    id: el?.id,
                    type: el?.getAttribute('type'),
                    placeholder: el?.getAttribute('placeholder'),
                };
            });
            console.log('Focused element:', JSON.stringify(focused));

            // If we have a focused input, use it
            if (focused.tag === 'INPUT') {
                await page.keyboard.type('Wrecking Crew');
                await page.waitForTimeout(2000);
            }

            await page.screenshot({
                path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/search-fallback.png',
                fullPage: false
            });
        }
    });

    test('Navigate to search by clicking exact bottom-bar button', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(35000);

        // Find and click the search button by examining the bottom navigation bar
        const navInfo = await page.evaluate(() => {
            // The scroll-fix.js builds the bottom nav with icons
            // Look for the bottom bar nav buttons
            const navBtns = [];
            document.querySelectorAll('button, nav button, [role="button"]').forEach(btn => {
                const rect = btn.getBoundingClientRect();
                // Bottom bar is typically within last 80px of viewport
                if (rect.bottom >= window.innerHeight - 100 && rect.height < 100) {
                    navBtns.push({
                        text: btn.textContent?.trim()?.substring(0, 40),
                        x: Math.round(rect.x + rect.width / 2),
                        y: Math.round(rect.y + rect.height / 2),
                        id: btn.id,
                        handled: btn.dataset.navHandled,
                    });
                }
            });

            // Also look for elements with text "Search" or "Browse" at ANY position
            const searchBtns = [];
            document.querySelectorAll('*').forEach(el => {
                const text = el.textContent?.toLowerCase() || '';
                if ((text === 'search' || text === 'browse' || text === 'search & browse') && el.tagName !== 'SCRIPT') {
                    const rect = el.getBoundingClientRect();
                    searchBtns.push({
                        text: el.textContent?.trim()?.substring(0, 40),
                        tag: el.tagName,
                        x: Math.round(rect.x + rect.width / 2),
                        y: Math.round(rect.y + rect.height / 2),
                        id: el.id,
                    });
                }
            });

            return { bottomNavBtns: navBtns, searchBtns };
        });

        console.log('Bottom nav buttons:', JSON.stringify(navInfo.bottomNavBtns, null, 2));
        console.log('Search-text elements:', JSON.stringify(navInfo.searchBtns, null, 2));

        // Try a different approach: find the Next.js bottom navigation
        // The app.html has a bottom nav bar from the Next.js app with icons
        const nextNavInfo = await page.evaluate(() => {
            // Look for nav elements or bottom bars
            const navs = document.querySelectorAll('nav, [class*="nav"], [class*="bottom"], footer');
            const navDetails = [];
            navs.forEach(nav => {
                const rect = nav.getBoundingClientRect();
                const btns = nav.querySelectorAll('button, a');
                navDetails.push({
                    tag: nav.tagName,
                    class: nav.className?.toString()?.substring(0, 100),
                    pos: `${Math.round(rect.x)},${Math.round(rect.y)} ${Math.round(rect.width)}x${Math.round(rect.height)}`,
                    childButtons: Array.from(btns).map(b => b.textContent?.trim()?.substring(0, 30)),
                });
            });

            // Check all elements with fixed/sticky positioning
            const fixedEls = [];
            document.querySelectorAll('*').forEach(el => {
                const style = window.getComputedStyle(el);
                if ((style.position === 'fixed' || style.position === 'sticky') && el.tagName !== 'SCRIPT') {
                    const rect = el.getBoundingClientRect();
                    if (rect.height > 0 && rect.height < 200 && rect.bottom > window.innerHeight - 150) {
                        fixedEls.push({
                            tag: el.tagName,
                            class: el.className?.toString()?.substring(0, 80),
                            text: el.textContent?.trim()?.substring(0, 100),
                            pos: `${Math.round(rect.x)},${Math.round(rect.y)} ${Math.round(rect.width)}x${Math.round(rect.height)}`,
                        });
                    }
                }
            });

            return { navElements: navDetails, fixedBottomElements: fixedEls };
        });

        console.log('\nNav elements:', JSON.stringify(nextNavInfo.navElements, null, 2));
        console.log('\nFixed bottom elements:', JSON.stringify(nextNavInfo.fixedBottomElements, null, 2));

        // Try clicking on the bottom bar area directly where nav buttons would be
        // The app has 5 icon buttons in bottom bar: Home, Search, Filters, Queue, Now Playing
        // Try clicking at known positions in the bottom bar
        const viewportSize = page.viewportSize();
        const bottomY = viewportSize.height - 30; // Near bottom of viewport

        // Click in the area where Search button would be (second icon from left)
        await page.click('body', { position: { x: viewportSize.width / 5, y: bottomY }, force: true });
        await page.waitForTimeout(2000);

        // Check if search panel opened
        let panelOpened = await page.evaluate(() => !!document.getElementById('search-panel'));
        console.log(`After clicking bottom bar (1/5): panel opened = ${panelOpened}`);

        if (!panelOpened) {
            // Try position 2/5
            await page.click('body', { position: { x: (viewportSize.width / 5) * 2, y: bottomY }, force: true });
            await page.waitForTimeout(2000);
            panelOpened = await page.evaluate(() => !!document.getElementById('search-panel'));
            console.log(`After clicking bottom bar (2/5): panel opened = ${panelOpened}`);
        }

        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/bottom-nav-click.png',
            fullPage: false
        });

        // Also get the full page screenshot for visual analysis
        const provLogs = consoleLogs.filter(l => l.includes('[MovieShows]'));
        console.log('\nRelevant console logs:');
        for (const l of provLogs.filter(l => l.includes('button') || l.includes('Search') || l.includes('click') || l.includes('panel'))) {
            console.log(`  ${l}`);
        }
    });

    test('Directly invoke search panel creation from JS', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(APP_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(35000);

        // Directly invoke the search panel by dispatching a click event on the right button
        const result = await page.evaluate(() => {
            // Find the button that has data-nav-handled and is the search button
            const btns = document.querySelectorAll('button[data-nav-handled]');
            for (const btn of btns) {
                // Dispatch a raw DOM click (not the captured/propagation-stopped one)
                const text = btn.textContent?.toLowerCase() || '';
                if (text.includes('search') || text.includes('browse')) {
                    // Create and dispatch a new click event
                    btn.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
                    return { clickedText: btn.textContent?.trim(), method: 'dispatchEvent' };
                }
            }

            // Fallback: find buttons with SVG containing search icon path
            const allBtns = document.querySelectorAll('button');
            for (const btn of allBtns) {
                const svg = btn.querySelector('svg');
                if (svg) {
                    const pathD = svg.querySelector('path')?.getAttribute('d') || '';
                    // Search icon typically has the magnifying glass path
                    if (pathD.includes('21 21l') || pathD.includes('21l-6-6')) {
                        btn.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
                        return { clickedText: btn.textContent?.trim() || 'SVG icon', method: 'SVG path match', pathD: pathD.substring(0, 50) };
                    }
                }
            }

            return { error: 'No search button found' };
        });

        console.log('Click result:', JSON.stringify(result));
        await page.waitForTimeout(3000);

        // Check panel state
        const panelState = await page.evaluate(() => {
            const panel = document.getElementById('search-panel');
            const input = document.getElementById('movie-search-input');
            return {
                panelExists: !!panel,
                panelRight: panel?.style.right,
                inputExists: !!input,
                inputVisible: input ? input.offsetParent !== null : false,
            };
        });
        console.log('Panel state:', JSON.stringify(panelState));

        if (!panelState.panelExists) {
            // Last resort: try to find which element got the "Search & Browse" binding
            // The console log said "[MovieShows] Bound Search & Browse button"
            // Let's look for the exact bottom nav bar structure from app.html
            const navStructure = await page.evaluate(() => {
                // Look for the bottom navigation (usually a fixed bar with icons)
                const fixedElements = [];
                document.querySelectorAll('*').forEach(el => {
                    const cs = window.getComputedStyle(el);
                    if (cs.position === 'fixed' && el.querySelector('button')) {
                        const rect = el.getBoundingClientRect();
                        if (rect.bottom >= window.innerHeight - 5 && rect.width > 200) {
                            const buttons = el.querySelectorAll('button');
                            fixedElements.push({
                                tag: el.tagName,
                                class: el.className?.toString()?.substring(0, 100),
                                pos: `y=${Math.round(rect.y)} h=${Math.round(rect.height)}`,
                                buttons: Array.from(buttons).map(b => ({
                                    text: b.textContent?.trim()?.substring(0, 30),
                                    handled: b.dataset.navHandled,
                                    rect: {
                                        x: Math.round(b.getBoundingClientRect().x),
                                        y: Math.round(b.getBoundingClientRect().y),
                                        w: Math.round(b.getBoundingClientRect().width),
                                        h: Math.round(b.getBoundingClientRect().height),
                                    }
                                })),
                            });
                        }
                    }
                });
                return fixedElements;
            });
            console.log('Fixed bottom nav structure:', JSON.stringify(navStructure, null, 2));

            // Try clicking each nav-handled button
            const handled = await page.evaluate(() => {
                const btns = document.querySelectorAll('button[data-nav-handled="true"]');
                return Array.from(btns).map(b => ({
                    text: b.textContent?.trim()?.substring(0, 40),
                    rect: b.getBoundingClientRect(),
                }));
            });
            console.log('Nav-handled buttons:', JSON.stringify(handled, null, 2));

            // Click each one and check
            for (let i = 0; i < handled.length; i++) {
                const btn = handled[i];
                console.log(`Trying button ${i}: "${btn.text}" at (${Math.round(btn.rect.x)},${Math.round(btn.rect.y)})`);

                await page.click('body', {
                    position: { x: btn.rect.x + btn.rect.width / 2, y: btn.rect.y + btn.rect.height / 2 },
                    force: true
                });
                await page.waitForTimeout(1500);

                const opened = await page.evaluate(() => {
                    return {
                        searchPanel: !!document.getElementById('search-panel'),
                        filterPanel: !!document.getElementById('filter-panel'),
                        queuePanel: !!document.getElementById('queue-panel'),
                    };
                });
                console.log(`  Result: ${JSON.stringify(opened)}`);

                // Close any opened panel
                if (opened.searchPanel || opened.filterPanel || opened.queuePanel) {
                    await page.keyboard.press('Escape');
                    await page.waitForTimeout(500);
                }
            }
        }

        // If we finally got the panel open, do the full search test
        if (panelState.inputExists || await page.evaluate(() => !!document.getElementById('movie-search-input'))) {
            const input = page.locator('#movie-search-input');
            await input.fill('Wrecking');
            await page.waitForTimeout(2000);

            const searchHTML = await page.evaluate(() => {
                return document.getElementById('search-results')?.innerHTML?.substring(0, 3000) || 'not found';
            });
            console.log('\n=== Wrecking search results HTML ===');
            console.log(searchHTML);

            await page.screenshot({
                path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/direct-search-wrecking.png',
                fullPage: false
            });
        }
    });
});
