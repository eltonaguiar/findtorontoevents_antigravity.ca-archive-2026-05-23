/**
 * TV Series Provider Tag Validation - Shows #26-50
 * QA Test #4 - Jest/Puppeteer Version
 * 
 * This test validates streaming provider tags for TV shows #26-50
 * by comparing displayed badges against YouTube trailer metadata.
 */

import puppeteer from 'puppeteer';
import fs from 'fs';
import path from 'path';

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';
const YOUTUBE_BASE = 'https://www.youtube.com/watch?v=';

// Screenshots directory
const SCREENSHOTS_DIR = 'e:/findtorontoevents_antigravity.ca/screenshots';
const REPORTS_DIR = 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS3/tests';

describe('TV Series Provider Tag Validation #4 - Shows #26-50', () => {
  let browser;
  let page;
  
  beforeAll(async () => {
    browser = await puppeteer.launch({
      headless: 'new',
      args: ['--no-sandbox', '--disable-setuid-sandbox']
    });
    page = await browser.newPage();
    await page.setViewport({ width: 1366, height: 768 });
  });

  afterAll(async () => {
    if (browser) await browser.close();
  });

  test('Navigate to TV tab and collect shows #26-50', async () => {
    console.log('\n=== TV SERIES PROVIDER VALIDATION - BATCH #4 (Shows #26-50) ===\n');
    
    // Navigate to the site
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await new Promise(r => setTimeout(r, 5000));
    
    // Open browse modal
    const browseBtn = await page.$('[onclick="openBrowse()"], .browse-btn, button[title="Browse"]');
    if (browseBtn) {
      await browseBtn.click();
      await new Promise(r => setTimeout(r, 2000));
    }
    
    // Click TV filter
    const tvFilter = await page.$('button[data-type="tv"], .filter-chip[data-type="tv"]');
    if (tvFilter) {
      await tvFilter.click();
      console.log('✅ Clicked TV filter');
      await new Promise(r => setTimeout(r, 3000));
    }
    
    // Get count and scroll to ensure shows #26-50 are loaded
    let allTVShows = [];
    let attempts = 0;
    
    while (allTVShows.length < 50 && attempts < 10) {
      const shows = await page.$$eval('.movie-card', cards => {
        return cards.map((card, index) => {
          const title = card.querySelector('.movie-card-title')?.textContent?.trim() || 'Unknown';
          const badges = card.querySelectorAll('.provider-badge');
          const providers = Array.from(badges).map(b => ({
            name: b.getAttribute('alt') || b.getAttribute('title') || 'Unknown',
            src: b.getAttribute('src') || ''
          }));
          const year = card.querySelector('.movie-card-meta')?.textContent?.match(/\d{4}/)?.[0] || '';
          const onclick = card.getAttribute('onclick') || '';
          const trailerMatch = onclick.match(/trailer_id=([a-zA-Z0-9_-]+)/);
          const trailerId = trailerMatch ? trailerMatch[1] : '';
          
          return {
            showNumber: index + 1,
            title,
            displayedProviders: providers,
            providerCount: providers.length,
            year,
            trailerId,
            hasProviderBadge: providers.length > 0
          };
        });
      });
      
      allTVShows = shows;
      
      // Scroll to load more
      await page.evaluate(() => window.scrollBy(0, 800));
      await new Promise(r => setTimeout(r, 1000));
      attempts++;
    }
    
    // Get shows #26-50 (indices 25-49)
    const targetShows = allTVShows.slice(25, 50);
    
    console.log(`📊 Total TV shows found: ${allTVShows.length}`);
    console.log(`📋 Target shows (#26-50): ${targetShows.length}\n`);
    
    // Log initial data
    targetShows.forEach(show => {
      const providerStatus = show.hasProviderBadge 
        ? `[${show.providerCount} providers: ${show.displayedProviders.map(p => p.name).join(', ')}]`
        : '[NO PROVIDER TAG]';
      console.log(`Show #${show.showNumber}: "${show.title}" ${providerStatus}`);
    });
    
    // Store for next test
    global.tvShowsData = targetShows;
    
    // Screenshot
    await page.screenshot({ 
      path: path.join(SCREENSHOTS_DIR, 'tv-shows-26-50-initial.png'),
      fullPage: false 
    });
    
    expect(targetShows.length).toBeGreaterThan(0);
  }, 120000);

  test('Validate provider tags against YouTube metadata', async () => {
    const tvShows = global.tvShowsData || [];
    
    if (tvShows.length === 0) {
      console.log('⚠️ No TV shows data found. Skipping validation.');
      return;
    }
    
    console.log('\n=== YOUTUBE VALIDATION PHASE ===\n');
    
    const validationResults = [];
    
    // Limit to first 5 shows for quick testing (or all 25 for full test)
    const testLimit = tvShows.length; // Set to 5 for quick test, tvShows.length for full
    
    for (let i = 0; i < Math.min(tvShows.length, testLimit); i++) {
      const show = tvShows[i];
      console.log(`\n--- Validating Show #${show.showNumber}: "${show.title}" ---`);
      
      if (!show.trailerId) {
        console.log(`⚠️ No trailer ID found`);
        validationResults.push({
          ...show,
          youtubeUrl: null,
          match: 'NO_TRAILER',
          issueType: 'MISSING_TRAILER'
        });
        continue;
      }
      
      const youtubeUrl = `${YOUTUBE_BASE}${show.trailerId}`;
      console.log(`🎬 Opening: ${youtubeUrl}`);
      
      try {
        // Open new page for YouTube
        const ytPage = await browser.newPage();
        await ytPage.goto(youtubeUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
        await new Promise(r => setTimeout(r, 3000));
        
        // Extract metadata
        const ytData = await ytPage.evaluate(() => {
          const channelElement = document.querySelector('ytd-channel-name a, #channel-name a, [class*="channel"] a');
          const channelName = channelElement?.textContent?.trim() || 
                             document.querySelector('#text-container.ytd-channel-name')?.textContent?.trim() ||
                             'Unknown Channel';
          
          const descriptionElement = document.querySelector('#description-inline-expander, #description, [class*="description"]');
          const description = descriptionElement?.textContent?.trim() || '';
          
          const titleElement = document.querySelector('h1.ytd-watch-metadata, h1.title, [class*="title"]');
          const videoTitle = titleElement?.textContent?.trim() || 'Unknown Title';
          
          return { channelName, description, videoTitle };
        });
        
        console.log(`   Channel: ${ytData.channelName}`);
        console.log(`   Video: ${ytData.videoTitle.substring(0, 60)}...`);
        
        // Provider detection patterns
        const providerPatterns = [
          { name: 'Netflix', patterns: [/netflix/i] },
          { name: 'Prime Video', patterns: [/prime video/i, /amazon prime/i] },
          { name: 'Disney+', patterns: [/disney\+/i, /disney plus/i] },
          { name: 'Hulu', patterns: [/hulu/i] },
          { name: 'HBO Max', patterns: [/hbo max/i, /\bmax\b/i] },
          { name: 'Apple TV+', patterns: [/apple tv\+/i, /apple tv/i] },
          { name: 'Paramount+', patterns: [/paramount\+/i] },
          { name: 'Peacock', patterns: [/peacock/i] },
          { name: 'Tubi', patterns: [/tubi/i] },
          { name: 'ABC', patterns: [/\babc\b/i] },
          { name: 'NBC', patterns: [/\bnbc\b/i] },
          { name: 'CBS', patterns: [/\bcbs\b/i] },
          { name: 'Fox', patterns: [/\bfox\b/i] },
          { name: 'CW', patterns: [/\bcw\b/i, /the cw/i] },
          { name: 'AMC', patterns: [/\bamc\b/i] },
          { name: 'FX', patterns: [/\bfx\b/i] },
          { name: 'Showtime', patterns: [/showtime/i] },
          { name: 'Starz', patterns: [/starz/i] },
          { name: 'BBC', patterns: [/\bbbc\b/i] }
        ];
        
        // Detect provider from description
        let detectedProvider = null;
        let providerQuote = '';
        
        for (const provider of providerPatterns) {
          for (const pattern of provider.patterns) {
            if (pattern.test(ytData.description)) {
              detectedProvider = provider.name;
              const match = ytData.description.match(new RegExp(`.{0,25}${pattern.source}.{0,25}`, 'i'));
              if (match) providerQuote = match[0].trim();
              break;
            }
          }
          if (detectedProvider) break;
        }
        
        // Check channel name
        let channelProvider = null;
        for (const provider of providerPatterns) {
          for (const pattern of provider.patterns) {
            if (pattern.test(ytData.channelName)) {
              channelProvider = provider.name;
              break;
            }
          }
          if (channelProvider) break;
        }
        
        const actualProvider = detectedProvider || channelProvider || 'Unknown';
        
        console.log(`   Description Provider: ${detectedProvider || 'Not found'}`);
        console.log(`   Channel Provider: ${channelProvider || 'Not found'}`);
        console.log(`   Actual Provider: ${actualProvider}`);
        
        // Compare with displayed
        const displayedNames = show.displayedProviders.map(p => p.name);
        let match = 'NO';
        let issueType = 'MISSING_TAG';
        
        if (actualProvider === 'Unknown') {
          match = 'UNKNOWN';
          issueType = 'CANNOT_VERIFY';
        } else if (displayedNames.length === 0) {
          match = 'NO';
          issueType = 'MISSING_TAG';
        } else if (displayedNames.some(name => 
          name.toLowerCase().includes(actualProvider.toLowerCase()) ||
          actualProvider.toLowerCase().includes(name.toLowerCase())
        )) {
          match = 'YES';
          issueType = 'NONE';
        } else {
          match = 'NO';
          issueType = 'WRONG_TAG';
        }
        
        console.log(`   Displayed: ${displayedNames.join(', ') || 'None'}`);
        console.log(`   ✅ MATCH: ${match}`);
        
        validationResults.push({
          ...show,
          youtubeUrl,
          youtubeChannel: ytData.channelName,
          descriptionProvider: detectedProvider,
          channelProvider,
          actualProvider,
          descriptionQuote: providerQuote,
          match,
          issueType
        });
        
        await ytPage.close();
        
        // Rate limiting delay
        await new Promise(r => setTimeout(r, 1500));
        
      } catch (error) {
        console.log(`   ❌ Error: ${error.message}`);
        validationResults.push({
          ...show,
          youtubeUrl,
          match: 'ERROR',
          issueType: 'VALIDATION_ERROR',
          error: error.message
        });
      }
    }
    
    // Generate Report
    console.log('\n' + '='.repeat(80));
    console.log('TV SERIES PROVIDER TAG VALIDATION REPORT #4');
    console.log('Shows #26-50 Validation Results');
    console.log('='.repeat(80));
    
    const total = validationResults.length;
    const correct = validationResults.filter(r => r.match === 'YES').length;
    const wrong = validationResults.filter(r => r.issueType === 'WRONG_TAG').length;
    const missing = validationResults.filter(r => r.issueType === 'MISSING_TAG').length;
    const outdated = validationResults.filter(r => r.issueType === 'OUTDATED').length;
    const unknown = validationResults.filter(r => r.match === 'UNKNOWN' || r.match === 'NO_TRAILER').length;
    
    console.log(`\nTV Shows Tested: ${total} (shows #26-50)`);
    console.log(`Correct Tags: ${correct}/${total} (${((correct/total)*100).toFixed(1)}%)`);
    console.log(`\nIssue Breakdown:`);
    console.log(`  - Wrong provider: ${wrong}`);
    console.log(`  - Outdated info: ${outdated}`);
    console.log(`  - Missing tag: ${missing}`);
    console.log(`  - Cannot verify: ${unknown}`);
    
    console.log(`\n${'-'.repeat(80)}`);
    console.log('DETAILED RESULTS:');
    console.log('-'.repeat(80));
    
    validationResults.forEach(r => {
      console.log(`\nTV Show #${r.showNumber}: "${r.title}"`);
      console.log(`  - Displayed: ${r.displayedProviders.map(p => p.name).join(', ') || 'None'}`);
      console.log(`  - YouTube: ${r.youtubeChannel || 'N/A'}`);
      console.log(`  - Actual Provider: ${r.actualProvider || 'Unknown'}`);
      console.log(`  - MATCH: ${r.match}`);
      if (r.issueType !== 'NONE') console.log(`  - Issue: ${r.issueType}`);
    });
    
    // Save JSON report
    const reportData = {
      testDate: new Date().toISOString(),
      showsTested: total,
      showsRange: '#26-50',
      correct,
      wrong,
      missing,
      outdated,
      unknown,
      accuracy: ((correct/total)*100).toFixed(1) + '%',
      results: validationResults
    };
    
    fs.writeFileSync(
      path.join(REPORTS_DIR, 'tv-shows-26-50-validation-results.json'),
      JSON.stringify(reportData, null, 2)
    );
    
    console.log(`\n📄 Report saved to: ${path.join(REPORTS_DIR, 'tv-shows-26-50-validation-results.json')}`);
    
    // Final screenshot
    await page.screenshot({ 
      path: path.join(SCREENSHOTS_DIR, 'tv-shows-26-50-final.png'),
      fullPage: false 
    });
    
    // Assertions
    expect(total).toBeGreaterThan(0);
    
  }, 300000); // 5 minute timeout for 25 YouTube page loads
});
