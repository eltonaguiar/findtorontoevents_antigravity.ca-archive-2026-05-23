const { test, expect } = require('@playwright/test');

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';

// Samsung Galaxy S25 Ultra viewport
const SAMSUNG_S25_ULTRA = {
  viewport: { width: 412, height: 915 },
  userAgent: 'Mozilla/5.0 (Linux; Android 15; SM-S938B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36',
  hasTouch: true,
  isMobile: true,
  deviceScaleFactor: 3.5
};

test.describe('MOVIESHOWS3 Mobile Performance & UX', () => {

  test('mobile load - Samsung Galaxy S25 Ultra', async ({ browser }) => {
    test.setTimeout(120000);
    const context = await browser.newContext({
      ...SAMSUNG_S25_ULTRA
    });
    const page = await context.newPage();

    // Track resource loading
    const resources = [];
    page.on('response', response => {
      resources.push({
        url: response.url().substring(0, 120),
        status: response.status(),
        type: response.request().resourceType(),
        size: parseInt(response.headers()['content-length'] || '0')
      });
    });

    // Track console errors and warnings
    const consoleMessages = [];
    page.on('console', msg => {
      if (msg.type() === 'error' || msg.type() === 'warning') {
        consoleMessages.push({ type: msg.type(), text: msg.text().substring(0, 200) });
      }
    });

    const startTime = Date.now();
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    const domContentLoaded = Date.now() - startTime;

    await page.waitForTimeout(8000);
    const fullyLoaded = Date.now() - startTime;

    console.log('\n================================================');
    console.log('  MOBILE PERFORMANCE - Samsung Galaxy S25 Ultra');
    console.log('================================================\n');

    console.log(`DOM Content Loaded: ${domContentLoaded}ms`);
    console.log(`Fully loaded (8s wait): ${fullyLoaded}ms`);
    console.log(`Total resources loaded: ${resources.length}`);

    // Resource breakdown
    const videoResources = resources.filter(r => r.type === 'media' || r.url.includes('youtube') || r.url.includes('video'));
    const imageResources = resources.filter(r => r.type === 'image');
    const scriptResources = resources.filter(r => r.type === 'script');
    const totalSize = resources.reduce((sum, r) => sum + r.size, 0);

    console.log(`\n--- Resource Breakdown ---`);
    console.log(`Videos/media: ${videoResources.length} requests`);
    console.log(`Images: ${imageResources.length} requests`);
    console.log(`Scripts: ${scriptResources.length} requests`);
    console.log(`Total estimated size: ${(totalSize / 1024 / 1024).toFixed(2)} MB`);

    console.log(`\nConsole errors: ${consoleMessages.filter(m => m.type === 'error').length}`);
    console.log(`Console warnings: ${consoleMessages.filter(m => m.type === 'warning').length}`);
    consoleMessages.slice(0, 10).forEach(m => console.log(`  [${m.type}] ${m.text}`));

    await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/mobile-initial-load.png', fullPage: false });

    await context.close();
  });

  test('mobile - check for multiple simultaneous videos', async ({ browser }) => {
    test.setTimeout(120000);
    const context = await browser.newContext({
      ...SAMSUNG_S25_ULTRA
    });
    const page = await context.newPage();

    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(10000);

    const videoAnalysis = await page.evaluate(() => {
      // Find all video elements
      const videos = document.querySelectorAll('video');
      const iframes = document.querySelectorAll('iframe');
      const youtubeIframes = Array.from(iframes).filter(f =>
        f.src && (f.src.includes('youtube') || f.src.includes('youtu.be'))
      );

      // Check which videos are actively playing
      const videoDetails = Array.from(videos).map((v, idx) => ({
        idx,
        src: v.src?.substring(0, 100) || v.querySelector('source')?.src?.substring(0, 100) || 'no-src',
        paused: v.paused,
        muted: v.muted,
        autoplay: v.autoplay,
        playing: !v.paused && !v.ended,
        visible: v.offsetParent !== null,
        width: v.offsetWidth,
        height: v.offsetHeight,
        readyState: v.readyState,
        currentTime: v.currentTime
      }));

      const iframeDetails = youtubeIframes.map((f, idx) => ({
        idx,
        src: f.src?.substring(0, 150) || 'no-src',
        visible: f.offsetParent !== null,
        width: f.offsetWidth,
        height: f.offsetHeight,
        hasAutoplay: f.src?.includes('autoplay=1') || false,
        title: f.title || ''
      }));

      // Check for video containers/players
      const playerContainers = document.querySelectorAll('[class*="player"], [class*="video"], [id*="player"], [id*="video"]');
      const playerDetails = Array.from(playerContainers).slice(0, 20).map(el => ({
        tag: el.tagName,
        id: el.id,
        className: el.className?.toString()?.substring(0, 80),
        hasVideo: !!el.querySelector('video'),
        hasIframe: !!el.querySelector('iframe'),
        visible: el.offsetParent !== null
      }));

      return {
        htmlVideoCount: videos.length,
        iframeCount: iframes.length,
        youtubeIframeCount: youtubeIframes.length,
        activelyPlayingVideos: videoDetails.filter(v => v.playing).length,
        autoplayingYouTube: iframeDetails.filter(f => f.hasAutoplay).length,
        videoDetails,
        iframeDetails,
        playerDetails,
        memoryEstimate: performance?.memory ? {
          usedJSHeapSize: Math.round(performance.memory.usedJSHeapSize / 1024 / 1024),
          totalJSHeapSize: Math.round(performance.memory.totalJSHeapSize / 1024 / 1024),
          jsHeapSizeLimit: Math.round(performance.memory.jsHeapSizeLimit / 1024 / 1024)
        } : 'not available'
      };
    });

    console.log('\n================================================');
    console.log('  MOBILE - SIMULTANEOUS VIDEO ANALYSIS');
    console.log('================================================\n');

    console.log(`HTML <video> elements: ${videoAnalysis.htmlVideoCount}`);
    console.log(`Total <iframe> elements: ${videoAnalysis.iframeCount}`);
    console.log(`YouTube iframes: ${videoAnalysis.youtubeIframeCount}`);
    console.log(`Actively playing <video>: ${videoAnalysis.activelyPlayingVideos}`);
    console.log(`Autoplaying YouTube iframes: ${videoAnalysis.autoplayingYouTube}`);

    console.log('\n--- HTML Video Details ---');
    videoAnalysis.videoDetails.forEach(v => {
      console.log(`  Video ${v.idx}: ${v.playing ? 'PLAYING' : 'PAUSED'} | muted:${v.muted} | visible:${v.visible} | ${v.width}x${v.height} | src: ${v.src}`);
    });

    console.log('\n--- YouTube Iframe Details ---');
    videoAnalysis.iframeDetails.forEach(f => {
      console.log(`  YT ${f.idx}: autoplay:${f.hasAutoplay} | visible:${f.visible} | ${f.width}x${f.height} | "${f.title}" | ${f.src}`);
    });

    console.log('\n--- Player Containers ---');
    videoAnalysis.playerDetails.forEach(p => {
      console.log(`  ${p.tag}#${p.id} class="${p.className}" video:${p.hasVideo} iframe:${p.hasIframe} visible:${p.visible}`);
    });

    console.log('\n--- Memory ---');
    console.log(JSON.stringify(videoAnalysis.memoryEstimate, null, 2));

    // Scroll down and check if more videos start playing
    await page.evaluate(() => window.scrollTo(0, 2000));
    await page.waitForTimeout(5000);

    const afterScroll = await page.evaluate(() => {
      const videos = document.querySelectorAll('video');
      const iframes = document.querySelectorAll('iframe[src*="youtube"]');
      return {
        videoCount: videos.length,
        playingVideos: Array.from(videos).filter(v => !v.paused && !v.ended).length,
        youtubeIframes: iframes.length,
        autoplayIframes: Array.from(iframes).filter(f => f.src.includes('autoplay=1')).length
      };
    });

    console.log('\n--- After Scrolling Down ---');
    console.log(`Videos: ${afterScroll.videoCount} (playing: ${afterScroll.playingVideos})`);
    console.log(`YouTube iframes: ${afterScroll.youtubeIframes} (autoplay: ${afterScroll.autoplayIframes})`);

    await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/mobile-after-scroll.png', fullPage: false });

    await context.close();
  });

  test('mobile - unmute button visibility check', async ({ browser }) => {
    test.setTimeout(120000);
    const context = await browser.newContext({
      ...SAMSUNG_S25_ULTRA
    });
    const page = await context.newPage();

    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(8000);

    const unmuteAnalysis = await page.evaluate(() => {
      // Find unmute/mute buttons
      const muteOverlay = document.querySelector('#muteOverlay, .mute-overlay');
      const unmuteBtn = document.querySelector('#persistentUnmuteBtn, .persistent-unmute-btn');
      const clickToUnmute = document.querySelector('[class*="unmute"], [id*="unmute"]');

      // Check captions/subtitles
      const captions = document.querySelectorAll('[class*="caption"], [class*="subtitle"], .caption, .subtitle-text');

      // Get positioning info
      const getRect = (el) => {
        if (!el) return null;
        const rect = el.getBoundingClientRect();
        return {
          top: Math.round(rect.top),
          left: Math.round(rect.left),
          bottom: Math.round(rect.bottom),
          right: Math.round(rect.right),
          width: Math.round(rect.width),
          height: Math.round(rect.height),
          visible: el.offsetParent !== null,
          zIndex: getComputedStyle(el).zIndex,
          position: getComputedStyle(el).position,
          display: getComputedStyle(el).display,
          opacity: getComputedStyle(el).opacity
        };
      };

      // Check what elements are at the unmute button position
      let elementsAtUnmutePos = [];
      if (unmuteBtn) {
        const rect = unmuteBtn.getBoundingClientRect();
        const centerX = rect.left + rect.width / 2;
        const centerY = rect.top + rect.height / 2;
        const topEl = document.elementFromPoint(centerX, centerY);
        elementsAtUnmutePos = [];
        let el = topEl;
        while (el && elementsAtUnmutePos.length < 5) {
          elementsAtUnmutePos.push({
            tag: el.tagName,
            id: el.id,
            className: el.className?.toString()?.substring(0, 60),
            zIndex: getComputedStyle(el).zIndex
          });
          el = el.parentElement;
        }
      }

      return {
        muteOverlay: muteOverlay ? {
          exists: true,
          ...getRect(muteOverlay),
          innerHTML: muteOverlay.innerHTML.substring(0, 300)
        } : { exists: false },
        unmuteBtn: unmuteBtn ? {
          exists: true,
          text: unmuteBtn.textContent.trim(),
          ...getRect(unmuteBtn)
        } : { exists: false },
        clickToUnmute: clickToUnmute ? {
          exists: true,
          text: clickToUnmute.textContent?.trim()?.substring(0, 50),
          ...getRect(clickToUnmute)
        } : { exists: false },
        captionElements: Array.from(captions).map(c => ({
          text: c.textContent.trim().substring(0, 100),
          ...getRect(c)
        })),
        elementsAtUnmutePos,
        viewportHeight: window.innerHeight,
        viewportWidth: window.innerWidth
      };
    });

    console.log('\n================================================');
    console.log('  MOBILE - UNMUTE BUTTON VISIBILITY');
    console.log('================================================\n');

    console.log(`Viewport: ${unmuteAnalysis.viewportWidth}x${unmuteAnalysis.viewportHeight}`);

    console.log('\n--- Mute Overlay ---');
    console.log(JSON.stringify(unmuteAnalysis.muteOverlay, null, 2));

    console.log('\n--- Persistent Unmute Button ---');
    console.log(JSON.stringify(unmuteAnalysis.unmuteBtn, null, 2));

    console.log('\n--- Click to Unmute Element ---');
    console.log(JSON.stringify(unmuteAnalysis.clickToUnmute, null, 2));

    console.log('\n--- Caption Elements ---');
    unmuteAnalysis.captionElements.forEach(c => {
      console.log(`  "${c.text}" at top:${c.top} left:${c.left} ${c.width}x${c.height} z:${c.zIndex} visible:${c.visible}`);
    });

    console.log('\n--- Elements at Unmute Button Position (top to bottom) ---');
    unmuteAnalysis.elementsAtUnmutePos.forEach(el => {
      console.log(`  ${el.tag}#${el.id} class="${el.className}" z-index:${el.zIndex}`);
    });

    // Check for overlap: is caption text overlapping the unmute button?
    if (unmuteAnalysis.unmuteBtn.exists && unmuteAnalysis.captionElements.length > 0) {
      const btnRect = unmuteAnalysis.unmuteBtn;
      unmuteAnalysis.captionElements.forEach(cap => {
        const overlaps = !(cap.right < btnRect.left || cap.left > btnRect.right ||
                          cap.bottom < btnRect.top || cap.top > btnRect.bottom);
        if (overlaps) {
          console.log(`\n*** OVERLAP DETECTED: Caption "${cap.text}" overlaps unmute button! ***`);
          console.log(`  Button: top=${btnRect.top} left=${btnRect.left} bottom=${btnRect.bottom} right=${btnRect.right}`);
          console.log(`  Caption: top=${cap.top} left=${cap.left} bottom=${cap.bottom} right=${cap.right}`);
        }
      });
    }

    await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/mobile-unmute-button.png', fullPage: false });

    // Also check with scrolling - does the unmute button stay visible?
    await page.evaluate(() => window.scrollTo(0, 500));
    await page.waitForTimeout(2000);
    await page.screenshot({ path: 'e:/findtorontoevents_antigravity.ca/screenshots/mobile-unmute-scrolled.png', fullPage: false });

    const afterScrollUnmute = await page.evaluate(() => {
      const btn = document.querySelector('#persistentUnmuteBtn, .persistent-unmute-btn');
      if (!btn) return { exists: false };
      const rect = btn.getBoundingClientRect();
      return {
        exists: true,
        visible: btn.offsetParent !== null,
        top: rect.top,
        inViewport: rect.top >= 0 && rect.bottom <= window.innerHeight
      };
    });

    console.log('\n--- Unmute button after scroll ---');
    console.log(JSON.stringify(afterScrollUnmute, null, 2));

    await context.close();
  });

  test('mobile - DOM size and performance metrics', async ({ browser }) => {
    test.setTimeout(120000);
    const context = await browser.newContext({
      ...SAMSUNG_S25_ULTRA
    });
    const page = await context.newPage();

    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(10000);

    const perfMetrics = await page.evaluate(() => {
      // DOM size
      const allElements = document.querySelectorAll('*');
      const allImages = document.querySelectorAll('img');
      const loadedImages = Array.from(allImages).filter(img => img.complete && img.naturalWidth > 0);
      const brokenImages = Array.from(allImages).filter(img => img.complete && img.naturalWidth === 0);

      // Event listeners estimate
      const heavyElements = document.querySelectorAll('[onclick], [onscroll], [onmouseover]');

      // Check for large DOM trees (memory issue indicator)
      const maxDepth = (el, depth = 0) => {
        if (depth > 30) return depth; // safety
        let max = depth;
        for (const child of el.children) {
          max = Math.max(max, maxDepth(child, depth + 1));
        }
        return max;
      };
      const domDepth = maxDepth(document.body);

      // Performance entries
      const perfEntries = performance.getEntriesByType('navigation');
      const navTiming = perfEntries.length > 0 ? {
        domContentLoaded: Math.round(perfEntries[0].domContentLoadedEventEnd),
        loadComplete: Math.round(perfEntries[0].loadEventEnd),
        domInteractive: Math.round(perfEntries[0].domInteractive),
        responseEnd: Math.round(perfEntries[0].responseEnd),
        transferSize: perfEntries[0].transferSize
      } : null;

      // Memory (Chrome only)
      const memory = performance.memory ? {
        usedMB: Math.round(performance.memory.usedJSHeapSize / 1024 / 1024),
        totalMB: Math.round(performance.memory.totalJSHeapSize / 1024 / 1024),
        limitMB: Math.round(performance.memory.jsHeapSizeLimit / 1024 / 1024)
      } : null;

      return {
        domElements: allElements.length,
        domDepth,
        totalImages: allImages.length,
        loadedImages: loadedImages.length,
        brokenImages: brokenImages.length,
        inlineHandlers: heavyElements.length,
        navTiming,
        memory,
        iframeCount: document.querySelectorAll('iframe').length,
        scriptCount: document.querySelectorAll('script').length,
        styleCount: document.querySelectorAll('style, link[rel="stylesheet"]').length
      };
    });

    console.log('\n================================================');
    console.log('  MOBILE - DOM SIZE & PERFORMANCE METRICS');
    console.log('================================================\n');

    console.log(`DOM Elements: ${perfMetrics.domElements}`);
    console.log(`DOM Max Depth: ${perfMetrics.domDepth}`);
    console.log(`Total Images: ${perfMetrics.totalImages} (loaded: ${perfMetrics.loadedImages}, broken: ${perfMetrics.brokenImages})`);
    console.log(`Iframes: ${perfMetrics.iframeCount}`);
    console.log(`Scripts: ${perfMetrics.scriptCount}`);
    console.log(`Styles: ${perfMetrics.styleCount}`);
    console.log(`Inline event handlers: ${perfMetrics.inlineHandlers}`);

    if (perfMetrics.navTiming) {
      console.log('\n--- Navigation Timing ---');
      console.log(`  Response end: ${perfMetrics.navTiming.responseEnd}ms`);
      console.log(`  DOM Interactive: ${perfMetrics.navTiming.domInteractive}ms`);
      console.log(`  DOM Content Loaded: ${perfMetrics.navTiming.domContentLoaded}ms`);
      console.log(`  Load Complete: ${perfMetrics.navTiming.loadComplete}ms`);
      console.log(`  Transfer Size: ${(perfMetrics.navTiming.transferSize / 1024).toFixed(1)} KB`);
    }

    if (perfMetrics.memory) {
      console.log('\n--- JavaScript Memory ---');
      console.log(`  Used Heap: ${perfMetrics.memory.usedMB} MB`);
      console.log(`  Total Heap: ${perfMetrics.memory.totalMB} MB`);
      console.log(`  Heap Limit: ${perfMetrics.memory.limitMB} MB`);
      console.log(`  Usage: ${((perfMetrics.memory.usedMB / perfMetrics.memory.limitMB) * 100).toFixed(1)}% of limit`);
    }

    // Flag potential issues
    console.log('\n--- POTENTIAL ISSUES ---');
    if (perfMetrics.domElements > 5000) {
      console.log(`  [HIGH] DOM has ${perfMetrics.domElements} elements (>5000 is concerning for mobile)`);
    }
    if (perfMetrics.totalImages > 200) {
      console.log(`  [HIGH] ${perfMetrics.totalImages} images loaded (>200 is heavy for mobile)`);
    }
    if (perfMetrics.brokenImages > 0) {
      console.log(`  [WARN] ${perfMetrics.brokenImages} broken images`);
    }
    if (perfMetrics.iframeCount > 2) {
      console.log(`  [HIGH] ${perfMetrics.iframeCount} iframes (each YouTube iframe uses ~50-100MB)`);
    }
    if (perfMetrics.memory && perfMetrics.memory.usedMB > 100) {
      console.log(`  [HIGH] JS heap using ${perfMetrics.memory.usedMB}MB`);
    }

    await context.close();
  });
});
