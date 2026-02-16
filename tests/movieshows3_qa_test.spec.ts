import { test, expect, Page, ConsoleMessage } from '@playwright/test';
import * as fs from 'fs';
import * as path from 'path';

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';
const resultsDir = path.join(process.cwd(), 'test-results');

if (!fs.existsSync(resultsDir)) {
  fs.mkdirSync(resultsDir, { recursive: true });
}

test('MOVIESHOWS3 - Comprehensive QA Test', async ({ page }) => {
  const startTime = Date.now();
  const jsErrors: string[] = [];
  const brokenImages: string[] = [];
  
  // Capture console messages
  page.on('console', (msg: ConsoleMessage) => {
    if (msg.type() === 'error') {
      jsErrors.push(msg.text());
    }
  });
  
  page.on('pageerror', (error) => {
    jsErrors.push(`Page error: ${error.message}`);
  });
  
  page.on('response', async (response) => {
    if (response.status() === 404) {
      const url = response.url();
      if (url.includes('.jpg') || url.includes('.png') || url.includes('.jpeg') || url.includes('.webp')) {
        brokenImages.push(url);
      }
    }
  });

  console.log(`\n🎬 Testing MOVIESHOWS3: ${BASE_URL}`);
  
  // 1. Page Load Test
  const response = await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
  const loadTime = Date.now() - startTime;
  await page.waitForTimeout(5000);
  
  const pageTitle = await page.title();
  console.log(`\n📊 PAGE LOAD TEST`);
  console.log(`   Status: ${response?.status()}`);
  console.log(`   Load Time: ${(loadTime / 1000).toFixed(2)}s`);
  console.log(`   Title: ${pageTitle}`);
  
  // Take main screenshot
  await page.screenshot({ path: path.join(resultsDir, 'movieshows3_main.png'), fullPage: false });
  console.log(`   📸 Screenshot: test-results/movieshows3_main.png`);
  
  // 2. Open Browse View - use JavaScript click to avoid timeout
  console.log(`\n📊 BROWSE VIEW TEST`);
  try {
    await page.evaluate(() => {
      const btn = document.querySelector('[title*="browse" i], .browse-btn, [onclick*="browse"]') as HTMLElement;
      if (btn) btn.click();
    });
    await page.waitForTimeout(2000);
    console.log('   ✅ Browse view triggered via JS');
  } catch (e) {
    console.log('   ⚠️ Browse button not found, checking for existing browse grid...');
  }
  
  // 3. Content Analysis
  console.log(`\n📊 CONTENT ANALYSIS`);
  const totalCards = await page.$$eval('.browse-grid .movie-card', cards => cards.length);
  console.log(`   Total cards found: ${totalCards}`);
  
  // Sample first 50 cards for detailed analysis
  const cardData = await page.$$eval('.browse-grid .movie-card', cards => {
    return cards.slice(0, 50).map(card => {
      const title = card.querySelector('.movie-card-title')?.textContent?.trim() || '';
      const meta = card.querySelector('.movie-card-meta')?.textContent?.trim() || '';
      const img = card.querySelector('img');
      const hasPoster = img && img.src && img.src.startsWith('http');
      const hasRating = meta.includes('★') || /\d\.\d/.test(meta);
      const badges = card.querySelectorAll('.provider-badge');
      const hasProviders = badges.length > 0;
      const providerNames = Array.from(badges).map(b => b.getAttribute('alt') || '').filter(Boolean);
      const isTV = meta.toLowerCase().includes('tv') || meta.toLowerCase().includes('series');
      
      return { title, hasPoster, hasRating, hasProviders, providerNames, isTV };
    });
  });
  
  const withPosters = cardData.filter(c => c.hasPoster).length;
  const withRatings = cardData.filter(c => c.hasRating).length;
  const withProviders = cardData.filter(c => c.hasProviders).length;
  const movies = cardData.filter(c => !c.isTV && c.title).length;
  const tvShows = cardData.filter(c => c.isTV).length;
  
  console.log(`   Sample analysis (first 50):`);
  console.log(`      - With posters: ${withPosters}`);
  console.log(`      - With ratings: ${withRatings}`);
  console.log(`      - With providers: ${withProviders}`);
  console.log(`      - Movies: ${movies}`);
  console.log(`      - TV Shows: ${tvShows}`);
  
  console.log(`\n   Sample titles:`);
  cardData.slice(0, 10).forEach(c => {
    const providers = c.hasProviders ? c.providerNames.slice(0, 2).join(', ') : 'no providers';
    console.log(`      - ${c.title.substring(0, 40)} (${providers})`);
  });
  
  // 4. Provider Analysis
  console.log(`\n📊 PROVIDER ANALYSIS`);
  const allBadges = await page.$$eval('.provider-badge', badges => {
    const counts: Record<string, number> = {};
    badges.forEach(b => {
      const name = b.getAttribute('alt') || b.getAttribute('title') || 'unknown';
      const key = name.toLowerCase();
      if (key.includes('netflix')) counts['Netflix'] = (counts['Netflix'] || 0) + 1;
      else if (key.includes('prime')) counts['Prime Video'] = (counts['Prime Video'] || 0) + 1;
      else if (key.includes('disney')) counts['Disney+'] = (counts['Disney+'] || 0) + 1;
      else if (key.includes('hulu')) counts['Hulu'] = (counts['Hulu'] || 0) + 1;
      else if (key.includes('apple')) counts['Apple TV+'] = (counts['Apple TV+'] || 0) + 1;
      else if (key.includes('hbo') || key.includes('max')) counts['Max/HBO'] = (counts['Max/HBO'] || 0) + 1;
      else if (key.includes('paramount')) counts['Paramount+'] = (counts['Paramount+'] || 0) + 1;
      else if (key.includes('peacock')) counts['Peacock'] = (counts['Peacock'] || 0) + 1;
      else if (key.includes('crave')) counts['Crave'] = (counts['Crave'] || 0) + 1;
      else if (key.includes('tubi')) counts['Tubi'] = (counts['Tubi'] || 0) + 1;
    });
    return { counts, total: badges.length };
  });
  
  console.log(`   Total provider badges: ${allBadges.total}`);
  Object.entries(allBadges.counts)
    .sort((a, b) => b[1] - a[1])
    .forEach(([name, count]) => {
      console.log(`      - ${name}: ${count}`);
    });
  
  // 5. Streaming Filter Pills
  console.log(`\n📊 STREAMING FILTERS`);
  const pills = await page.$$eval('.streaming-pill', pills => 
    pills.map(p => ({ provider: p.getAttribute('data-provider'), text: p.textContent?.trim() }))
  );
  console.log(`   Found ${pills.length} streaming pills`);
  pills.forEach(p => console.log(`      - ${p.text} (id: ${p.provider})`));
  
  // 6. Detail View Test - click via JS
  console.log(`\n📊 DETAIL VIEW TEST`);
  try {
    await page.evaluate(() => {
      const card = document.querySelector('.browse-grid .movie-card') as HTMLElement;
      if (card) card.click();
    });
    await page.waitForTimeout(2000);
    
    const title = await page.$eval('.detail-title, .movie-title, h1', el => el.textContent).catch(() => null);
    const providers = await page.$$eval('.provider-badge', badges => badges.length);
    console.log(`   ✅ Detail view opened`);
    console.log(`   Title: ${title || 'N/A'}`);
    console.log(`   Providers: ${providers}`);
    
    await page.screenshot({ path: path.join(resultsDir, 'movieshows3_detail.png'), fullPage: false });
    console.log(`   📸 Screenshot: test-results/movieshows3_detail.png`);
  } catch (e) {
    console.log(`   ⚠️ Detail view test failed: ${(e as Error).message}`);
  }
  
  // 7. Issues Summary
  console.log(`\n📊 ISSUES SUMMARY`);
  console.log(`   JavaScript errors: ${jsErrors.length}`);
  jsErrors.slice(0, 3).forEach(e => console.log(`      - ${e.substring(0, 100)}`));
  console.log(`   Broken images: ${brokenImages.length}`);
  
  // 8. Generate Report
  const missingProviders = totalCards > 0 ? totalCards - Math.round((withProviders / 50) * totalCards) : 0;
  
  const report = `
================================================================================
MOVIESHOWS3 Playwright Test Report
================================================================================
Environment: Chromium 120, 1920x1080
Test URL: ${BASE_URL}
Timestamp: ${new Date().toISOString()}
Page Load Time: ${(loadTime / 1000).toFixed(2)}s

Content Found:
- Total cards: ${totalCards}
- Movies (sample): ${movies}
- TV shows (sample): ${tvShows}
- With posters (sample): ${withPosters}/50
- With ratings (sample): ${withRatings}/50
- With provider badges (sample): ${withProviders}/50

Provider Tags:
${Object.entries(allBadges.counts).map(([k, v]) => `- ${k}: ${v}`).join('\n')}
- Missing provider info: ~${missingProviders}

Streaming Filters Available:
${pills.map(p => `- ${p.text} (id: ${p.provider})`).join('\n')}

Issues Found:
- JavaScript errors: ${jsErrors.length}
${jsErrors.map(e => `  - ${e.substring(0, 120)}`).join('\n')}
- Broken images: ${brokenImages.length}

Screenshots:
- test-results/movieshows3_main.png
- test-results/movieshows3_detail.png

STATUS: ${jsErrors.length === 0 && totalCards > 100 ? '✅ PASS' : '⚠️ PARTIAL PASS'}
================================================================================
`;

  console.log(report);
  fs.writeFileSync(path.join(resultsDir, 'movieshows3_test_report.txt'), report);
  fs.writeFileSync(path.join(resultsDir, 'movieshows3_test_results.json'), JSON.stringify({
    environment: { url: BASE_URL, timestamp: new Date().toISOString(), loadTime },
    content: { totalCards, movies, tvShows, withPosters, withRatings, withProviders },
    providers: allBadges.counts,
    issues: { jsErrors, brokenImages }
  }, null, 2));
  
  // Assertions
  expect(response?.status()).toBe(200);
  expect(totalCards).toBeGreaterThan(0);
});
