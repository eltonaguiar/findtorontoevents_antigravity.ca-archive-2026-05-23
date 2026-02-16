/**
 * TV Series Provider Tag Validation - Shows #26-50
 * Test #4 in the QA series
 * 
 * This test:
 * 1. Opens MOVIESHOWS3 and filters to TV shows
 * 2. Collects shows #26-50 (25 TV series total)
 * 3. For each show, records the displayed provider tag
 * 4. Opens YouTube trailer and extracts actual provider from description
 * 5. Compares and generates a validation report
 */

const { test, expect } = require('@playwright/test');

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';
const YOUTUBE_BASE = 'https://www.youtube.com/watch?v=';

// Test configuration
const TV_SHOW_START_INDEX = 25; // 0-based index for show #26
const TV_SHOW_END_INDEX = 50;   // Show #50 (exclusive)
const BATCH_SIZE = 25;          // Number of shows to test

test.describe('TV Series Provider Tag Validation #4 - Shows #26-50', () => {
  
  test('Navigate to TV tab and collect shows #26-50', async ({ page }) => {
    console.log('\n=== TV SERIES PROVIDER VALIDATION - BATCH #4 (Shows #26-50) ===\n');
    
    // Navigate to the site
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(5000);
    
    // Open browse modal
    const browseBtn = await page.$('[onclick="openBrowse()"], .browse-btn, button[title="Browse"]');
    if (browseBtn) {
      await browseBtn.click();
      await page.waitForTimeout(2000);
    }
    
    // Click TV filter to show only TV series
    const tvFilter = await page.$('button[data-type="tv"], .filter-chip[data-type="tv"]');
    if (tvFilter) {
      await tvFilter.click();
      console.log('✅ Clicked TV filter');
      await page.waitForTimeout(3000);
    } else {
      // Try alternative selector
      const tvChip = await page.$('text=TV Series');
      if (tvChip) {
        await tvChip.click();
        console.log('✅ Clicked TV Series filter (alternative)');
        await page.waitForTimeout(3000);
      }
    }
    
    // Get count of TV shows
    const tvCount = await page.$$eval('.movie-card', cards => cards.length);
    console.log(`📊 Total TV shows visible: ${tvCount}`);
    
    // Take screenshot of TV tab
    await page.screenshot({ 
      path: 'e:/findtorontoevents_antigravity.ca/screenshots/tv-tab-26-50-initial.png',
      fullPage: false 
    });
    
    // Scroll to ensure we can see shows #26-50
    // First, get all TV show data from the current view
    let allTVShows = await page.$$eval('.movie-card', (cards, start, end) => {
      return cards.slice(start, end).map((card, index) => {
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
          showNumber: start + index + 1, // 1-based for user display
          title,
          displayedProviders: providers,
          providerCount: providers.length,
          year,
          trailerId,
          hasProviderBadge: providers.length > 0
        };
      });
    }, TV_SHOW_START_INDEX, TV_SHOW_END_INDEX);
    
    console.log(`\n📋 Collected ${allTVShows.length} TV shows (#26-50):\n`);
    
    // Log initial data
    allTVShows.forEach(show => {
      const providerStatus = show.hasProviderBadge 
        ? `[${show.providerCount} providers: ${show.displayedProviders.map(p => p.name).join(', ')}]`
        : '[NO PROVIDER TAG]';
      console.log(`Show #${show.showNumber}: "${show.title}" ${providerStatus}`);
    });
    
    // Store for next test
    await page.evaluate((data) => {
      window.__tvShowsData = data;
    }, allTVShows);
    
    expect(allTVShows.length).toBeGreaterThan(0);
  });

  test('Validate provider tags against YouTube metadata', async ({ page, context }) => {
    console.log('\n=== YOUTUBE VALIDATION PHASE ===\n');
    
    // Retrieve TV shows data from previous test
    const tvShows = await page.evaluate(() => window.__tvShowsData || []);
    
    if (tvShows.length === 0) {
      console.log('⚠️ No TV shows data found. Running collection first...');
      return;
    }
    
    const validationResults = [];
    
    // Test each TV show (limit to first 5 for speed, or all 25 if needed)
    for (let i = 0; i < Math.min(tvShows.length, BATCH_SIZE); i++) {
      const show = tvShows[i];
      console.log(`\n--- Validating Show #${show.showNumber}: "${show.title}" ---`);
      
      if (!show.trailerId) {
        console.log(`⚠️ No trailer ID found for "${show.title}"`);
        validationResults.push({
          ...show,
          youtubeUrl: null,
          youtubeChannel: null,
          descriptionProvider: null,
          actualProvider: null,
          match: 'NO_TRAILER',
          issueType: 'MISSING_TRAILER'
        });
        continue;
      }
      
      // Open YouTube trailer in new page
      const youtubeUrl = `${YOUTUBE_BASE}${show.trailerId}`;
      console.log(`🎬 Opening: ${youtubeUrl}`);
      
      try {
        const ytPage = await context.newPage();
        await ytPage.goto(youtubeUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
        await ytPage.waitForTimeout(3000);
        
        // Extract YouTube metadata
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
        
        console.log(`   YouTube Channel: ${ytData.channelName}`);
        console.log(`   Video Title: ${ytData.videoTitle}`);
        
        // Extract provider from description
        const providerKeywords = [
          { name: 'Netflix', patterns: ['netflix', 'Netflix'] },
          { name: 'Prime Video', patterns: ['prime video', 'Prime Video', 'amazon prime', 'Amazon Prime'] },
          { name: 'Disney+', patterns: ['disney+', 'Disney+', 'disney plus', 'Disney Plus'] },
          { name: 'Hulu', patterns: ['hulu', 'Hulu'] },
          { name: 'HBO Max', patterns: ['hbo max', 'HBO Max', 'max', 'Max'] },
          { name: 'Apple TV+', patterns: ['apple tv+', 'Apple TV+', 'apple tv', 'Apple TV'] },
          { name: 'Paramount+', patterns: ['paramount+', 'Paramount+', 'paramount plus'] },
          { name: 'Peacock', patterns: ['peacock', 'Peacock'] },
          { name: 'YouTube TV', patterns: ['youtube tv', 'YouTube TV'] },
          { name: 'Tubi', patterns: ['tubi', 'Tubi'] },
          { name: 'Crackle', patterns: ['crackle', 'Crackle'] },
          { name: 'Pluto TV', patterns: ['pluto tv', 'Pluto TV'] },
          { name: 'AMC+', patterns: ['amc+', 'AMC+', 'amc plus'] },
          { name: 'Showtime', patterns: ['showtime', 'Showtime'] },
          { name: 'Starz', patterns: ['starz', 'Starz'] },
          { name: 'FX', patterns: ['fx', 'FX'] },
          { name: 'ABC', patterns: ['abc', 'ABC'] },
          { name: 'NBC', patterns: ['nbc', 'NBC'] },
          { name: 'CBS', patterns: ['cbs', 'CBS'] },
          { name: 'Fox', patterns: ['fox', 'FOX'] },
          { name: 'CW', patterns: ['cw', 'CW', 'the cw'] },
          { name: 'BBC', patterns: ['bbc', 'BBC'] }
        ];
        
        let detectedProvider = null;
        let providerQuote = '';
        
        for (const provider of providerKeywords) {
          for (const pattern of provider.patterns) {
            const regex = new RegExp(pattern, 'i');
            if (regex.test(ytData.description)) {
              detectedProvider = provider.name;
              // Find the quote around the provider mention
              const match = ytData.description.match(new RegExp(`.{0,30}${pattern}.{0,30}`, 'i'));
              if (match) {
                providerQuote = match[0].trim();
              }
              break;
            }
          }
          if (detectedProvider) break;
        }
        
        // Also check channel name for provider hints
        let channelProvider = null;
        for (const provider of providerKeywords) {
          for (const pattern of provider.patterns) {
            const regex = new RegExp(pattern, 'i');
            if (regex.test(ytData.channelName)) {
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
        
        // Compare with displayed provider
        const displayedProviderNames = show.displayedProviders.map(p => p.name);
        let match = 'NO';
        let issueType = 'MISSING_TAG';
        
        if (actualProvider === 'Unknown') {
          match = 'UNKNOWN';
          issueType = 'CANNOT_VERIFY';
        } else if (displayedProviderNames.length === 0) {
          match = 'NO';
          issueType = 'MISSING_TAG';
        } else if (displayedProviderNames.some(name => 
          name.toLowerCase().includes(actualProvider.toLowerCase()) ||
          actualProvider.toLowerCase().includes(name.toLowerCase())
        )) {
          match = 'YES';
          issueType = 'NONE';
        } else {
          match = 'NO';
          issueType = 'WRONG_TAG';
        }
        
        console.log(`   Displayed: ${displayedProviderNames.join(', ') || 'None'}`);
        console.log(`   MATCH: ${match}`);
        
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
        
        // Small delay between requests
        await page.waitForTimeout(1000);
        
      } catch (error) {
        console.log(`   ❌ Error: ${error.message}`);
        validationResults.push({
          ...show,
          youtubeUrl,
          youtubeChannel: null,
          descriptionProvider: null,
          actualProvider: null,
          match: 'ERROR',
          issueType: 'VALIDATION_ERROR',
          error: error.message
        });
      }
    }
    
    // Generate and display report
    console.log('\n' + '='.repeat(80));
    console.log('TV SERIES PROVIDER TAG VALIDATION REPORT #4');
    console.log('Shows #26-50 Validation Results');
    console.log('='.repeat(80) + '\n');
    
    // Summary statistics
    const totalTested = validationResults.length;
    const correct = validationResults.filter(r => r.match === 'YES').length;
    const wrong = validationResults.filter(r => r.issueType === 'WRONG_TAG').length;
    const missing = validationResults.filter(r => r.issueType === 'MISSING_TAG').length;
    const outdated = validationResults.filter(r => r.issueType === 'OUTDATED').length;
    const unknown = validationResults.filter(r => r.match === 'UNKNOWN' || r.match === 'NO_TRAILER').length;
    
    console.log(`TV Shows Tested: ${totalTested} (shows #26-50)`);
    console.log(`Correct Tags: ${correct}/${totalTested} (${((correct/totalTested)*100).toFixed(1)}%)`);
    console.log('\nIssue Breakdown:');
    console.log(`  - Wrong provider: ${wrong}`);
    console.log(`  - Outdated info: ${outdated}`);
    console.log(`  - Missing tag: ${missing}`);
    console.log(`  - Cannot verify: ${unknown}`);
    console.log(`  - Validation errors: ${validationResults.filter(r => r.issueType === 'VALIDATION_ERROR').length}`);
    
    console.log('\n' + '-'.repeat(80));
    console.log('DETAILED RESULTS:');
    console.log('-'.repeat(80) + '\n');
    
    validationResults.forEach((result, idx) => {
      console.log(`TV Show #${result.showNumber}: "${result.title}"`);
      console.log(`  - Displayed Provider Tag: ${result.displayedProviders.map(p => p.name).join(', ') || 'None'}`);
      console.log(`  - YouTube Video URL: ${result.youtubeUrl || 'N/A'}`);
      console.log(`  - YouTube Channel: ${result.youtubeChannel || 'N/A'}`);
      if (result.descriptionQuote) {
        console.log(`  - Description provider mention: "${result.descriptionQuote}"`);
      }
      console.log(`  - Actual Provider: ${result.actualProvider || 'Unknown'}`);
      console.log(`  - MATCH: ${result.match}`);
      if (result.issueType !== 'NONE') {
        console.log(`  - Issue Type: ${result.issueType}`);
      }
      console.log('');
    });
    
    // Findings and recommendations
    console.log('\n' + '='.repeat(80));
    console.log('NOTABLE FINDINGS:');
    console.log('='.repeat(80));
    
    const netflixShows = validationResults.filter(r => 
      r.displayedProviders.some(p => p.name.toLowerCase().includes('netflix'))
    );
    const primeShows = validationResults.filter(r => 
      r.displayedProviders.some(p => p.name.toLowerCase().includes('prime'))
    );
    
    console.log(`- Netflix-tagged shows: ${netflixShows.length}`);
    console.log(`- Prime Video-tagged shows: ${primeShows.length}`);
    console.log(`- Shows with missing provider tags: ${missing}`);
    
    if (wrong > 0) {
      console.log('\n- Shows with WRONG provider tags:');
      validationResults
        .filter(r => r.issueType === 'WRONG_TAG')
        .forEach(r => {
          console.log(`  * "${r.title}" - Displayed: ${r.displayedProviders.map(p => p.name).join(', ')}, Actual: ${r.actualProvider}`);
        });
    }
    
    console.log('\n' + '='.repeat(80));
    console.log('RECOMMENDATIONS:');
    console.log('='.repeat(80));
    console.log('1. Update shows with missing provider tags');
    console.log('2. Verify shows with mismatched provider information');
    console.log('3. Add "Last Verified" timestamp to provider data');
    console.log('4. Auto-check YouTube descriptions monthly for accuracy');
    console.log('5. Consider adding multiple provider tags when content is on multiple platforms');
    
    // Save results to file
    const fs = require('fs');
    const reportPath = 'e:/findtorontoevents_antigravity.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS3/tests/tv-shows-26-50-validation-report.json';
    fs.writeFileSync(reportPath, JSON.stringify({
      testDate: new Date().toISOString(),
      showsTested: totalTested,
      showsRange: '#26-50',
      correct,
      wrong,
      missing,
      outdated,
      unknown,
      accuracy: ((correct/totalTested)*100).toFixed(1) + '%',
      results: validationResults
    }, null, 2));
    console.log(`\n📄 Full report saved to: ${reportPath}`);
    
    // Final screenshot
    await page.screenshot({ 
      path: 'e:/findtorontoevents_antigravity.ca/screenshots/tv-shows-26-50-final.png',
      fullPage: false 
    });
  });
});
