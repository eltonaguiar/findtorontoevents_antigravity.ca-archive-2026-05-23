// @ts-check
const { test, expect, devices } = require('@playwright/test');

// Test both MOVIESHOWS2 and MOVIESHOWS3 on mobile
const MOVIESHOWS2_URL = '/MOVIESHOWS2/app.html';
const MOVIESHOWS3_URL = '/MOVIESHOWS3/app.html';

// Samsung Galaxy S25 Ultra approximate specs
const SAMSUNG_VIEWPORT = { width: 412, height: 915 };

test.describe('Mobile Performance - Samsung Galaxy S25 Ultra Simulation', () => {

    test.use({
        viewport: SAMSUNG_VIEWPORT,
        userAgent: 'Mozilla/5.0 (Linux; Android 15; SM-S938B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36',
        isMobile: true,
        hasTouch: true,
    });

    test('MOVIESHOWS2 mobile - check iframes and video count', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(MOVIESHOWS2_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(15000);

        const mobileInfo = await page.evaluate(() => {
            const iframes = document.querySelectorAll('iframe');
            const videos = document.querySelectorAll('video');
            const ytIframes = document.querySelectorAll('iframe[src*="youtube"]');

            // Check which iframes are actually loaded (have src)
            let loadedIframes = 0;
            let playingIframes = 0;
            const iframeDetails = [];

            iframes.forEach((iframe, i) => {
                const src = iframe.src || iframe.getAttribute('data-src') || '';
                const isLoaded = src.length > 10;
                const rect = iframe.getBoundingClientRect();
                const isVisible = rect.top < window.innerHeight && rect.bottom > 0;

                if (isLoaded) loadedIframes++;
                iframeDetails.push({
                    index: i,
                    src: src.substring(0, 80),
                    loaded: isLoaded,
                    visible: isVisible,
                    top: Math.round(rect.top),
                    height: Math.round(rect.height),
                });
            });

            // Check memory-related indicators
            const totalDOMNodes = document.querySelectorAll('*').length;
            const imgElements = document.querySelectorAll('img').length;
            const scrollHeight = document.documentElement.scrollHeight;

            return {
                totalIframes: iframes.length,
                loadedIframes,
                ytIframes: ytIframes.length,
                videoElements: videos.length,
                totalDOMNodes,
                imgElements,
                scrollHeight,
                viewportHeight: window.innerHeight,
                slidesRatio: Math.round(scrollHeight / window.innerHeight),
                iframeDetails: iframeDetails.slice(0, 20),
            };
        });

        console.log('\n========================================');
        console.log('   MOVIESHOWS2 MOBILE PERFORMANCE');
        console.log('========================================\n');
        console.log(`Viewport: ${SAMSUNG_VIEWPORT.width}x${SAMSUNG_VIEWPORT.height}`);
        console.log(`Total iframes: ${mobileInfo.totalIframes}`);
        console.log(`Loaded iframes (with src): ${mobileInfo.loadedIframes}`);
        console.log(`YouTube iframes: ${mobileInfo.ytIframes}`);
        console.log(`Video elements: ${mobileInfo.videoElements}`);
        console.log(`Total DOM nodes: ${mobileInfo.totalDOMNodes}`);
        console.log(`Image elements: ${mobileInfo.imgElements}`);
        console.log(`Page scroll height: ${mobileInfo.scrollHeight}px`);
        console.log(`Slides ratio: ~${mobileInfo.slidesRatio} screens`);

        console.log(`\nFirst 20 iframes:`);
        for (const iframe of mobileInfo.iframeDetails) {
            console.log(`  [${iframe.index}] ${iframe.loaded ? 'LOADED' : 'UNLOADED'} ${iframe.visible ? 'VISIBLE' : 'hidden'} top=${iframe.top} h=${iframe.height} src=${iframe.src}`);
        }

        // Check for multiple simultaneous video plays
        const playLogs = consoleLogs.filter(l => l.includes('Playing') || l.includes('playing'));
        console.log(`\nPlayback-related logs:`);
        for (const l of playLogs.slice(0, 15)) {
            console.log(`  ${l}`);
        }

        // Check mute button visibility
        const muteInfo = await page.evaluate(() => {
            const muteBtn = document.getElementById('mute-control');
            const centerMute = document.querySelector('[id*="center-mute"], [id*="mute-overlay"]');

            // Check for elements that might overlap the mute button
            const muteRect = muteBtn?.getBoundingClientRect();
            let overlappingElements = [];

            if (muteRect && muteRect.width > 0) {
                // Check what elements are at the mute button's position
                const elementsAtPoint = document.elementsFromPoint(
                    muteRect.x + muteRect.width / 2,
                    muteRect.y + muteRect.height / 2
                );
                overlappingElements = elementsAtPoint.slice(0, 5).map(el => ({
                    tag: el.tagName,
                    id: el.id,
                    class: el.className?.toString()?.substring(0, 60),
                    text: el.textContent?.trim()?.substring(0, 40),
                }));
            }

            return {
                muteButtonExists: !!muteBtn,
                muteButtonVisible: muteBtn?.offsetParent !== null,
                muteButtonRect: muteRect ? {
                    x: Math.round(muteRect.x),
                    y: Math.round(muteRect.y),
                    w: Math.round(muteRect.width),
                    h: Math.round(muteRect.height),
                } : null,
                centerMuteExists: !!centerMute,
                overlappingElements,
            };
        });

        console.log(`\nMute button status:`);
        console.log(`  Exists: ${muteInfo.muteButtonExists}`);
        console.log(`  Visible: ${muteInfo.muteButtonVisible}`);
        console.log(`  Position: ${JSON.stringify(muteInfo.muteButtonRect)}`);
        console.log(`  Center mute overlay: ${muteInfo.centerMuteExists}`);
        console.log(`  Elements overlapping mute button:`);
        for (const el of muteInfo.overlappingElements) {
            console.log(`    [${el.tag}] id="${el.id}" class="${el.class}" text="${el.text}"`);
        }

        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/mobile-movieshows2.png',
            fullPage: false
        });
    });

    test('MOVIESHOWS3 mobile - check iframes, video count, and mute button', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(MOVIESHOWS3_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(15000);

        const mobileInfo = await page.evaluate(() => {
            const iframes = document.querySelectorAll('iframe');
            const videos = document.querySelectorAll('video');
            const ytIframes = document.querySelectorAll('iframe[src*="youtube"]');

            let loadedIframes = 0;
            const iframeDetails = [];

            iframes.forEach((iframe, i) => {
                const src = iframe.src || iframe.getAttribute('data-src') || '';
                const isLoaded = src.length > 10;
                const rect = iframe.getBoundingClientRect();
                const isVisible = rect.top < window.innerHeight && rect.bottom > 0;
                if (isLoaded) loadedIframes++;
                iframeDetails.push({
                    index: i,
                    src: src.substring(0, 80),
                    loaded: isLoaded,
                    visible: isVisible,
                    top: Math.round(rect.top),
                    height: Math.round(rect.height),
                });
            });

            const totalDOMNodes = document.querySelectorAll('*').length;
            const scrollHeight = document.documentElement.scrollHeight;

            return {
                totalIframes: iframes.length,
                loadedIframes,
                ytIframes: ytIframes.length,
                videoElements: videos.length,
                totalDOMNodes,
                scrollHeight,
                viewportHeight: window.innerHeight,
                slidesRatio: Math.round(scrollHeight / window.innerHeight),
                iframeDetails: iframeDetails.slice(0, 30),
            };
        });

        console.log('\n========================================');
        console.log('   MOVIESHOWS3 MOBILE PERFORMANCE');
        console.log('========================================\n');
        console.log(`Viewport: ${SAMSUNG_VIEWPORT.width}x${SAMSUNG_VIEWPORT.height}`);
        console.log(`Total iframes: ${mobileInfo.totalIframes}`);
        console.log(`Loaded iframes (with src): ${mobileInfo.loadedIframes}`);
        console.log(`YouTube iframes: ${mobileInfo.ytIframes}`);
        console.log(`Video elements: ${mobileInfo.videoElements}`);
        console.log(`Total DOM nodes: ${mobileInfo.totalDOMNodes}`);
        console.log(`Page scroll height: ${mobileInfo.scrollHeight}px`);
        console.log(`Slides ratio: ~${mobileInfo.slidesRatio} screens`);

        if (mobileInfo.loadedIframes > 5) {
            console.log(`\n*** WARNING: ${mobileInfo.loadedIframes} iframes loaded simultaneously!`);
            console.log(`   This will cause HIGH MEMORY usage on mobile devices.`);
            console.log(`   Recommendation: Only load 1-3 iframes at a time (current + next).`);
        }

        console.log(`\nFirst 30 iframes:`);
        for (const iframe of mobileInfo.iframeDetails) {
            console.log(`  [${iframe.index}] ${iframe.loaded ? 'LOADED' : 'UNLOADED'} ${iframe.visible ? 'VISIBLE' : 'hidden'} top=${iframe.top} h=${iframe.height} src=${iframe.src}`);
        }

        // Check mute/unmute button overlap issue
        const muteInfo = await page.evaluate(() => {
            const muteBtn = document.getElementById('mute-control');
            const centerMuteOverlay = document.querySelector('[id*="center-mute"]');

            // Check the movie info/caption text area
            const captionAreas = document.querySelectorAll('.absolute.bottom-4, [class*="bottom"][class*="left"]');
            const captionDetails = [];
            captionAreas.forEach(el => {
                const rect = el.getBoundingClientRect();
                captionDetails.push({
                    class: el.className?.toString()?.substring(0, 80),
                    rect: { x: Math.round(rect.x), y: Math.round(rect.y), w: Math.round(rect.width), h: Math.round(rect.height) },
                    text: el.textContent?.trim()?.substring(0, 100),
                });
            });

            // Check z-index stacking
            const muteRect = muteBtn?.getBoundingClientRect();
            let muteZIndex = null;
            let elementsAboveMute = [];

            if (muteRect && muteRect.width > 0) {
                const cs = window.getComputedStyle(muteBtn);
                muteZIndex = cs.zIndex;

                // Check what's at the mute button position
                const elems = document.elementsFromPoint(
                    muteRect.x + muteRect.width / 2,
                    muteRect.y + muteRect.height / 2
                );
                elementsAboveMute = elems.slice(0, 8).map(el => ({
                    tag: el.tagName,
                    id: el.id,
                    class: el.className?.toString()?.substring(0, 60),
                    zIndex: window.getComputedStyle(el).zIndex,
                    text: el.textContent?.trim()?.substring(0, 50),
                }));
            }

            return {
                muteExists: !!muteBtn,
                muteVisible: muteBtn?.offsetParent !== null,
                muteRect: muteRect ? { x: Math.round(muteRect.x), y: Math.round(muteRect.y), w: Math.round(muteRect.width), h: Math.round(muteRect.height) } : null,
                muteZIndex,
                centerMuteExists: !!centerMuteOverlay,
                captionAreas: captionDetails,
                elementsAboveMute,
            };
        });

        console.log(`\n========================================`);
        console.log(`   MUTE BUTTON OVERLAP ANALYSIS`);
        console.log(`========================================\n`);
        console.log(`Mute button exists: ${muteInfo.muteExists}`);
        console.log(`Mute button visible: ${muteInfo.muteVisible}`);
        console.log(`Mute button position: ${JSON.stringify(muteInfo.muteRect)}`);
        console.log(`Mute button z-index: ${muteInfo.muteZIndex}`);
        console.log(`Center mute overlay: ${muteInfo.centerMuteExists}`);

        console.log(`\nCaption/text areas near bottom:`);
        for (const c of muteInfo.captionAreas) {
            console.log(`  class="${c.class}" rect=${JSON.stringify(c.rect)} text="${c.text}"`);
        }

        console.log(`\nElements stacked above mute button (top to bottom):`);
        for (const el of muteInfo.elementsAboveMute) {
            console.log(`  [${el.tag}] z=${el.zIndex} id="${el.id}" class="${el.class}" text="${el.text}"`);
        }

        // Check multiple video playing issue
        const playLogs = consoleLogs.filter(l => l.includes('Playing') || l.includes('playing') || l.includes('playerState'));
        console.log(`\nPlayback-related logs (${playLogs.length} total):`);
        for (const l of playLogs.slice(0, 20)) {
            console.log(`  ${l}`);
        }

        // Performance metrics
        const perfMetrics = await page.evaluate(() => {
            const perf = performance.getEntriesByType('navigation')[0];
            const resources = performance.getEntriesByType('resource');

            const totalTransfer = resources.reduce((sum, r) => sum + (r.transferSize || 0), 0);
            const jsResources = resources.filter(r => r.name.endsWith('.js') || r.initiatorType === 'script');
            const cssResources = resources.filter(r => r.name.endsWith('.css') || r.initiatorType === 'css');
            const imgResources = resources.filter(r => r.initiatorType === 'img');

            return {
                domContentLoaded: Math.round(perf?.domContentLoadedEventEnd || 0),
                loadEvent: Math.round(perf?.loadEventEnd || 0),
                totalResources: resources.length,
                totalTransferMB: Math.round(totalTransfer / 1024 / 1024 * 100) / 100,
                jsFiles: jsResources.length,
                cssFiles: cssResources.length,
                imgFiles: imgResources.length,
            };
        });

        console.log(`\n========================================`);
        console.log(`   PERFORMANCE METRICS`);
        console.log(`========================================\n`);
        console.log(`DOM Content Loaded: ${perfMetrics.domContentLoaded}ms`);
        console.log(`Load Event: ${perfMetrics.loadEvent}ms`);
        console.log(`Total resources: ${perfMetrics.totalResources}`);
        console.log(`Total transfer: ${perfMetrics.totalTransferMB}MB`);
        console.log(`JS files: ${perfMetrics.jsFiles}`);
        console.log(`CSS files: ${perfMetrics.cssFiles}`);
        console.log(`Image files: ${perfMetrics.imgFiles}`);

        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/mobile-movieshows3.png',
            fullPage: false
        });
    });

    test('MOVIESHOWS3 mobile - scroll and check video lifecycle', async ({ page }) => {
        const consoleLogs = [];
        page.on('console', msg => consoleLogs.push(msg.text()));

        await page.goto(MOVIESHOWS3_URL, { waitUntil: 'networkidle', timeout: 60000 });
        await page.waitForTimeout(15000);

        // Simulate scrolling through 5 slides
        for (let i = 0; i < 5; i++) {
            // Swipe up to next slide
            await page.evaluate((slideIndex) => {
                window.scrollTo(0, slideIndex * window.innerHeight);
            }, i);
            await page.waitForTimeout(3000);

            // Check loaded iframes at this point
            const state = await page.evaluate((idx) => {
                const iframes = document.querySelectorAll('iframe');
                let loaded = 0;
                let withAutoplay = 0;
                iframes.forEach(iframe => {
                    if (iframe.src && iframe.src.length > 10) {
                        loaded++;
                        if (iframe.src.includes('autoplay=1')) withAutoplay++;
                    }
                });
                return { slide: idx, loadedIframes: loaded, autoplayIframes: withAutoplay, totalIframes: iframes.length };
            }, i);

            console.log(`Slide ${i}: ${state.loadedIframes} loaded / ${state.totalIframes} total iframes (${state.autoplayIframes} with autoplay)`);
        }

        // Check if old iframes get cleaned up
        const finalState = await page.evaluate(() => {
            const iframes = document.querySelectorAll('iframe');
            let loaded = 0;
            iframes.forEach(iframe => {
                if (iframe.src && iframe.src.length > 10) loaded++;
            });
            return {
                totalIframes: iframes.length,
                loadedIframes: loaded,
                scrollHeight: document.documentElement.scrollHeight,
            };
        });

        console.log(`\nAfter scrolling 5 slides:`);
        console.log(`  Total iframes: ${finalState.totalIframes}`);
        console.log(`  Loaded iframes: ${finalState.loadedIframes}`);
        console.log(`  Scroll height: ${finalState.scrollHeight}px`);

        if (finalState.loadedIframes > 5) {
            console.log(`\n*** MEMORY ISSUE CONFIRMED: ${finalState.loadedIframes} YouTube iframes still loaded!`);
            console.log(`   Mobile devices struggle with >3 simultaneous YouTube iframes.`);
            console.log(`   Each iframe = ~50-100MB of memory.`);
            console.log(`   ${finalState.loadedIframes} iframes = ~${finalState.loadedIframes * 75}MB+ memory usage.`);
        }

        // Check for the "multiple videos playing" issue
        const playingVideos = consoleLogs.filter(l =>
            l.includes('Playing:') || l.includes('Playing ONLY:')
        );
        const stoppedVideos = consoleLogs.filter(l =>
            l.includes('Stopping') || l.includes('pausing') || l.includes('stopped')
        );

        console.log(`\nVideo play commands: ${playingVideos.length}`);
        console.log(`Video stop commands: ${stoppedVideos.length}`);

        if (playingVideos.length > stoppedVideos.length + 1) {
            console.log(`*** ISSUE: More play than stop commands - videos may be playing simultaneously!`);
        }

        await page.screenshot({
            path: 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS2/tests/screenshots/mobile-movieshows3-scrolled.png',
            fullPage: false
        });
    });
});
