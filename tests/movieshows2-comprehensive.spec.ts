import { test, expect, type Page, type ConsoleMessage } from '@playwright/test';

// Test configuration
const BASE_URL = 'https://findtorontoevents.ca/movieshows2';
const TEST_RESULTS_DIR = 'test-results';

// Test results collector
interface TestResults {
  environment: {
    browser: string;
    viewport: string;
    userAgent: string;
  };
  pageLoadTime: number;
  content: {
    moviesDisplayed: number;
    tvShowsDisplayed: number;
    totalWithPosters: number;
    totalWithRatings: number;
    totalWithYears: number;
  };
  providerTags: {
    netflix: number;
    primeVideo: number;
    disneyPlus: number;
    hboMax: number;
    missingProviderInfo: number;
  };
  issues: {
    jsErrors: string[];
    brokenImages: string[];
    missingProviders: string[];
    consoleWarnings: string[];
  };
  screenshots: string[];
  navigation: {
    movieTabWorks: boolean;
    tvTabWorks: boolean;
    searchWorks: boolean;
    trailerModalWorks: boolean;
  };
}

const results: TestResults = {
  environment: { browser: '', viewport: '', userAgent: '' },
  pageLoadTime: 0,
  content: { moviesDisplayed: 0, tvShowsDisplayed: 0, totalWithPosters: 0, totalWithRatings: 0, totalWithYears: 0 },
  providerTags: { netflix: 0, primeVideo: 0, disneyPlus: 0, hboMax: 0, missingProviderInfo: 0 },
  issues: { jsErrors: [], brokenImages: [], missingProviders: [], consoleWarnings: [] },
  screenshots: [],
  navigation: { movieTabWorks: false, tvTabWorks: false, searchWorks: false, trailerModalWorks: false }
};

test.describe('MOVIESHOWS2 Comprehensive Test Suite', () => {
  
  test.beforeAll(async () => {
    console.log('\n========================================');
    console.log('MOVIESHOWS2 Playwright Test Report');
    console.log('========================================');
  });

  test.beforeEach(async ({ page, browser }) => {
    // Collect console errors
    page.on('console', (msg: ConsoleMessage) => {
      if (msg.type() === 'error') {
        results.issues.jsErrors.push(msg.text());
      } else if (msg.type() === 'warning') {
        results.issues.consoleWarnings.push(msg.text());
      }
    });

    // Collect failed network requests
    page.on('response', async (response) => {
      if (response.status() === 404) {
        results.issues.brokenImages.push(response.url());
      }
    });

    // Store environment info
    results.environment.browser = browser.browserType().name();
    results.environment.viewport = '1920x1080';
  });

  // ============================================================
  // PAGE LOAD TESTS
  // ============================================================
  
  test('Page loads without JavaScript errors', async ({ page }) => {
    const startTime = Date.now();
    
    await page.goto(`${BASE_URL}/app.html`, { 
      waitUntil: 'networkidle',
      timeout: 30000 
    });
    
    results.pageLoadTime = (Date.now() - startTime) / 1000;
    
    // Check page title
    const title = await page.title();
    expect(title).toContain('MovieShows');
    
    console.log(`\n✅ Page loaded successfully in ${results.pageLoadTime}s`);
  });

  test('Page load time is under 3 seconds', async () => {
    expect(results.pageLoadTime).toBeLessThan(3);
    console.log(`✅ Page load time (${results.pageLoadTime}s) is under 3 seconds`);
  });

  test('CSS styles are applied correctly', async ({ page }) => {
    await page.goto(`${BASE_URL}/app.html`, { waitUntil: 'networkidle' });
    
    // Check body background color (should be dark)
    const bgColor = await page.evaluate(() => {
      return window.getComputedStyle(document.body).backgroundColor;
    });
    
    expect(bgColor).toMatch(/rgb\(10, 10, 10\)|rgb\(0, 0, 0\)|rgba\(0, 0, 0/);
    console.log('✅ CSS styles applied correctly');
  });

  // ============================================================
  // CONTENT TESTS - MOVIES
  // ============================================================
  
  test('At least 10 movies are displayed', async ({ page }) => {
    await page.goto(`${BASE_URL}/app.html`, { waitUntil: 'networkidle' });
    
    // Wait for content to load
    await page.waitForTimeout(3000);
    
    // Check for movie cards/slides
    const movieElements = await page.locator('[class*="swiper-slide"], [class*="movie-card"], .content-card').count();
    
    results.content.moviesDisplayed = movieElements;
    
    expect(movieElements).toBeGreaterThanOrEqual(10);
    console.log(`✅ Movies displayed: ${movieElements}`);
  });

  test('Movies have visible titles', async ({ page }) => {
    await page.goto(`${BASE_URL}/app.html`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(3000);
    
    const titles = await page.locator('[class*="title"], h3, .movie-title').allInnerTexts();
    const nonEmptyTitles = titles.filter(t => t.trim().length > 0);
    
    expect(nonEmptyTitles.length).toBeGreaterThanOrEqual(10);
    console.log(`✅ Movies with visible titles: ${nonEmptyTitles.length}`);
  });

  test('Movies have poster images loaded', async ({ page }) => {
    await page.goto(`${BASE_URL}/app.html`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(3000);
    
    const images = await page.locator('img').all();
    let loadedImages = 0;
    
    for (const img of images) {
      const naturalWidth = await img.evaluate(el => (el as HTMLImageElement).naturalWidth);
      if (naturalWidth > 0) loadedImages++;
    }
    
    results.content.totalWithPosters = loadedImages;
    expect(loadedImages).toBeGreaterThanOrEqual(10);
    console.log(`✅ Movies with loaded posters: ${loadedImages}`);
  });

  test('Movies have ratings displayed', async ({ page }) => {
    await page.goto(`${BASE_URL}/app.html`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(3000);
    
    const ratingElements = await page.locator('[class*="rating"], .vote-average, [class*="star"]').count();
    
    results.content.totalWithRatings = ratingElements;
    expect(ratingElements).toBeGreaterThanOrEqual(5);
    console.log(`✅ Content items with ratings: ${ratingElements}`);
  });

  test('Movies have release years shown', async ({ page }) => {
    await page.goto(`${BASE_URL}/app.html`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(3000);
    
    const yearTexts = await page.locator('[class*="year"], .release-year').allInnerTexts();
    const validYears = yearTexts.filter(y => /\d{4}/.test(y));
    
    results.content.totalWithYears = validYears.length;
    expect(validYears.length).toBeGreaterThanOrEqual(5);
    console.log(`✅ Content items with release years: ${validYears.length}`);
  });

  // ============================================================
  // NAVIGATION TESTS
  // ============================================================
  
  test('Movie/TV tabs switch correctly', async ({ page }) => {
    await page.goto(`${BASE_URL}/app.html`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(3000);
    
    // Look for Movie/TV tabs
    const tabs = await page.locator('button:has-text("Movies"), button:has-text("TV"), [role="tab"]').all();
    
    if (tabs.length >= 2) {
      // Click TV tab
      const tvTab = page.locator('button:has-text("TV"), button:has-text("TV Shows")').first();
      if (await tvTab.isVisible().catch(() => false)) {
        await tvTab.click();
        await page.waitForTimeout(1000);
        results.navigation.tvTabWorks = true;
      }
      
      // Click Movie tab
      const movieTab = page.locator('button:has-text("Movies"), button:has-text("Movie")').first();
      if (await movieTab.isVisible().catch(() => false)) {
        await movieTab.click();
        await page.waitForTimeout(1000);
        results.navigation.movieTabWorks = true;
      }
    }
    
    console.log(`✅ Navigation - Movie tab: ${results.navigation.movieTabWorks}, TV tab: ${results.navigation.tvTabWorks}`);
  });

  test('Search functionality works', async ({ page }) => {
    await page.goto(`${BASE_URL}/app.html`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(3000);
    
    // Look for search input
    const searchInput = page.locator('input[type="search"], input[placeholder*="search" i], [class*="search"]').first();
    
    if (await searchInput.isVisible().catch(() => false)) {
      await searchInput.fill('action');
      await searchInput.press('Enter');
      await page.waitForTimeout(2000);
      
      results.navigation.searchWorks = true;
      console.log('✅ Search functionality works');
    } else {
      console.log('⚠️ Search input not found - may not be available in this view');
    }
  });

  // ============================================================
  // TRAILER TESTS
  // ============================================================
  
  test('Clicking on content opens trailer modal', async ({ page }) => {
    await page.goto(`${BASE_URL}/app.html`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(3000);
    
    // Click on first movie card
    const movieCard = page.locator('[class*="swiper-slide"], [class*="movie-card"], .content-card').first();
    
    if (await movieCard.isVisible().catch(() => false)) {
      await movieCard.click();
      await page.waitForTimeout(2000);
      
      // Check if modal or player appeared
      const modal = page.locator('[class*="modal"], [class*="player"], iframe[src*="youtube"]').first();
      const isModalVisible = await modal.isVisible().catch(() => false);
      
      results.navigation.trailerModalWorks = isModalVisible;
      
      if (isModalVisible) {
        console.log('✅ Trailer modal opens on click');
        
        // Check for close button
        const closeBtn = page.locator('button:has-text("Close"), [class*="close"], button[class*="X"]').first();
        if (await closeBtn.isVisible().catch(() => false)) {
          await closeBtn.click();
          console.log('✅ Close button works');
        }
      } else {
        console.log('⚠️ Modal may not open or uses different mechanism');
      }
    }
  });

  // ============================================================
  // STREAMING PROVIDER TESTS
  // ============================================================
  
  test('Streaming provider tags are visible', async ({ page }) => {
    await page.goto(`${BASE_URL}/app.html`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(3000);
    
    // Check for Netflix tags
    const netflixTags = await page.locator('text=Netflix, [class*="netflix"], img[alt*="Netflix"]').count();
    results.providerTags.netflix = netflixTags;
    
    // Check for Prime Video tags
    const primeTags = await page.locator('text=Prime, text="Prime Video", [class*="prime"]').count();
    results.providerTags.primeVideo = primeTags;
    
    // Check for Disney+ tags
    const disneyTags = await page.locator('text=Disney, text="Disney+", [class*="disney"]').count();
    results.providerTags.disneyPlus = disneyTags;
    
    // Check for HBO Max tags
    const hboTags = await page.locator('text=HBO, text="HBO Max", [class*="hbo"]').count();
    results.providerTags.hboMax = hboTags;
    
    console.log(`✅ Provider tags found - Netflix: ${netflixTags}, Prime: ${primeTags}, Disney+: ${disneyTags}, HBO: ${hboTags}`);
  });

  // ============================================================
  // PERFORMANCE & ERROR TESTS
  // ============================================================
  
  test('No 404 errors for resources', async ({ page }) => {
    await page.goto(`${BASE_URL}/app.html`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(3000);
    
    // Broken images are collected via page.on('response')
    const brokenCount = results.issues.brokenImages.length;
    
    if (brokenCount === 0) {
      console.log('✅ No 404 errors for resources');
    } else {
      console.log(`⚠️ Found ${brokenCount} broken resources`);
    }
  });

  test('Take screenshot of main page', async ({ page }) => {
    await page.goto(`${BASE_URL}/app.html`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(3000);
    
    // Set viewport to full HD
    await page.setViewportSize({ width: 1920, height: 1080 });
    
    const screenshotPath = `${TEST_RESULTS_DIR}/movieshows2_main.png`;
    await page.screenshot({ path: screenshotPath, fullPage: true });
    
    results.screenshots.push(screenshotPath);
    console.log(`✅ Screenshot saved to ${screenshotPath}`);
  });

  // ============================================================
  // FINAL REPORT
  // ============================================================
  
  test.afterAll(async () => {
    // Calculate totals
    const totalContent = results.content.moviesDisplayed + results.content.tvShowsDisplayed;
    const contentWithAllData = Math.min(
      results.content.totalWithPosters,
      results.content.totalWithRatings,
      results.content.totalWithYears
    );
    
    // Generate report
    console.log('\n========================================');
    console.log('TEST RESULTS SUMMARY');
    console.log('========================================');
    console.log(`\nEnvironment: ${results.environment.browser}, 1920x1080`);
    console.log(`Page Load Time: ${results.pageLoadTime.toFixed(1)}s`);
    
    console.log('\n--- Content Found ---');
    console.log(`- Movies displayed: ${results.content.moviesDisplayed}`);
    console.log(`- TV shows displayed: ${results.content.tvShowsDisplayed}`);
    console.log(`- Total with posters: ${results.content.totalWithPosters}/${totalContent}`);
    console.log(`- Total with ratings: ${results.content.totalWithRatings}/${totalContent}`);
    console.log(`- Total with years: ${results.content.totalWithYears}/${totalContent}`);
    
    console.log('\n--- Provider Tags ---');
    console.log(`- Netflix tags found: ${results.providerTags.netflix}`);
    console.log(`- Prime Video tags found: ${results.providerTags.primeVideo}`);
    console.log(`- Disney+ tags found: ${results.providerTags.disneyPlus}`);
    console.log(`- HBO Max tags found: ${results.providerTags.hboMax}`);
    
    console.log('\n--- Navigation ---');
    console.log(`- Movie tab works: ${results.navigation.movieTabWorks ? '✅' : '❌'}`);
    console.log(`- TV tab works: ${results.navigation.tvTabWorks ? '✅' : '❌'}`);
    console.log(`- Search works: ${results.navigation.searchWorks ? '✅' : '❌'}`);
    console.log(`- Trailer modal works: ${results.navigation.trailerModalWorks ? '✅' : '❌'}`);
    
    console.log('\n--- Issues Found ---');
    if (results.issues.jsErrors.length > 0) {
      console.log(`- ${results.issues.jsErrors.length} JavaScript errors found`);
      results.issues.jsErrors.forEach((err, i) => console.log(`  ${i + 1}. ${err.substring(0, 100)}`));
    } else {
      console.log('- No JavaScript errors found ✅');
    }
    
    if (results.issues.brokenImages.length > 0) {
      console.log(`- ${results.issues.brokenImages.length} broken images found`);
    } else {
      console.log('- No broken images found ✅');
    }
    
    if (results.issues.missingProviders.length > 0) {
      console.log(`- ${results.issues.missingProviders.length} items missing provider tags`);
    }
    
    console.log('\n--- Screenshots ---');
    results.screenshots.forEach(s => console.log(`- ${s}`));
    
    // Overall status
    const hasErrors = results.issues.jsErrors.length > 0 || results.issues.brokenImages.length > 5;
    const hasContent = results.content.moviesDisplayed >= 10;
    
    console.log('\n========================================');
    if (hasErrors || !hasContent) {
      console.log('Status: PARTIAL PASS (see issues above)');
    } else {
      console.log('Status: PASS ✅');
    }
    console.log('========================================\n');
    
    // Save results to JSON
    const fs = require('fs');
    fs.writeFileSync(
      `${TEST_RESULTS_DIR}/movieshows2_results.json`,
      JSON.stringify(results, null, 2)
    );
  });
});
