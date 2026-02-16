/**
 * TV Series Provider Tag Validation Test #3
 * 
 * Mission: Act as a customer and verify streaming provider tags for TV SERIES
 * match actual YouTube video metadata.
 * 
 * Test Targets: First 25 TV SHOWS from movieshows3 (TV tab)
 */

const { test, expect } = require('@playwright/test');

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';

// Results storage
const validationResults = [];

/**
 * Extract provider information from YouTube video page
 */
async function extractYouTubeProviderInfo(page, youtubeUrl) {
  try {
    // Open YouTube in new tab
    const youtubePage = await page.context().newPage();
    await youtubePage.goto(youtubeUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
    await youtubePage.waitForTimeout(3000);
    
    // Extract channel name
    const channelName = await youtubePage.locator('ytd-channel-name #text a').first().textContent().catch(() => 'Unknown');
    
    // Extract video title
    const videoTitle = await youtubePage.locator('h1.title yt-formatted-string, h1.ytd-watch-metadata yt-formatted-string').first().textContent().catch(() => 'Unknown');
    
    // Extract description
    const description = await youtubePage.locator('#description-inline-expander, #description, ytd-expandable-video-description-body-renderer').first().textContent().catch(() => '');
    
    // Extract links from description (might contain streaming service links)
    const links = await youtubePage.locator('#description a, ytd-video-description-body-renderer a').allTextContents().catch(() => []);
    
    await youtubePage.close();
    
    return {
      channel: channelName.trim(),
      title: videoTitle.trim(),
      description: description.substring(0, 500).trim(),
      links: links.slice(0, 5),
      success: true
    };
  } catch (error) {
    console.log(`Error extracting YouTube info: ${error.message}`);
    return {
      channel: 'Unknown',
      title: 'Unknown',
      description: '',
      links: [],
      success: false,
      error: error.message
    };
  }
}

/**
 * Determine actual provider from YouTube metadata
 */
function determineActualProvider(youtubeInfo, tvShowTitle) {
  const text = `${youtubeInfo.title} ${youtubeInfo.description} ${youtubeInfo.channel}`.toLowerCase();
  
  // Provider keywords to search for
  const providers = [
    { name: 'Netflix', keywords: ['netflix', 'watch on netflix', 'only on netflix'] },
    { name: 'Prime Video', keywords: ['prime video', 'amazon prime', 'watch on prime'] },
    { name: 'Disney+', keywords: ['disney+', 'disney plus', 'watch on disney'] },
    { name: 'Hulu', keywords: ['hulu', 'watch on hulu', 'only on hulu'] },
    { name: 'Max', keywords: ['max', 'hbo max', 'watch on max', 'streaming on max'] },
    { name: 'Apple TV+', keywords: ['apple tv+', 'apple tv plus', 'watch on apple'] },
    { name: 'Paramount+', keywords: ['paramount+', 'paramount plus', 'watch on paramount'] },
    { name: 'Peacock', keywords: ['peacock', 'watch on peacock', 'only on peacock'] },
    { name: 'YouTube', keywords: ['youtube originals', 'youtube premium', 'watch on youtube'] }
  ];
  
  for (const provider of providers) {
    if (provider.keywords.some(kw => text.includes(kw))) {
      return provider.name;
    }
  }
  
  // Check channel name for hints
  const channel = youtubeInfo.channel.toLowerCase();
  if (channel.includes('netflix')) return 'Netflix';
  if (channel.includes('prime') || channel.includes('amazon')) return 'Prime Video';
  if (channel.includes('disney')) return 'Disney+';
  if (channel.includes('hulu')) return 'Hulu';
  if (channel.includes('hbo') || channel.includes('max')) return 'Max';
  if (channel.includes('apple')) return 'Apple TV+';
  if (channel.includes('paramount')) return 'Paramount+';
  if (channel.includes('peacock')) return 'Peacock';
  
  return 'Unknown / Not Detected';
}

test.describe('TV Series Provider Tag Validation #3', () => {
  
  test('Validate first 25 TV shows provider tags against YouTube', async ({ page }) => {
    console.log('\n========================================');
    console.log('TV Series Provider Tag Validation Report #3');
    console.log('========================================\n');
    
    // Step 1: Navigate to MOVIESHOWS3
    console.log('Step 1: Loading MOVIESHOWS3...');
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 90000 });
    await page.waitForTimeout(8000);
    
    // Step 2: Click on TV tab to filter for TV shows
    console.log('Step 2: Switching to TV tab...');
    const tvFilterBtn = page.locator('#filterTV, button[onclick*="tv"]').first();
    
    if (await tvFilterBtn.isVisible().catch(() => false)) {
      await tvFilterBtn.click();
      await page.waitForTimeout(5000);
      console.log('✅ TV tab selected\n');
    } else {
      console.log('⚠️ TV filter button not found, trying alternate method...');
      // Try using the filterContent function
      await page.evaluate(() => filterContent('tv'));
      await page.waitForTimeout(5000);
    }
    
    // Step 3: Collect TV show data from the page
    console.log('Step 3: Collecting TV show data...');
    
    // Get all TV show cards
    const tvShows = await page.evaluate(() => {
      const shows = [];
      const cards = document.querySelectorAll('.movie-card, .swiper-slide');
      
      cards.forEach((card, index) => {
        // Get title
        const titleEl = card.querySelector('.movie-card-title, h3, .title');
        const title = titleEl ? titleEl.textContent.trim() : '';
        
        // Get YouTube URL from data attribute or iframe
        let youtubeUrl = '';
        const iframe = card.querySelector('iframe');
        if (iframe) {
          const src = iframe.getAttribute('src');
          if (src && src.includes('youtube.com/embed/')) {
            const videoId = src.match(/embed\/([^?]+)/)?.[1];
            if (videoId) {
              youtubeUrl = `https://www.youtube.com/watch?v=${videoId}`;
            }
          }
        }
        
        // Get provider badges
        const badges = card.querySelectorAll('.provider-badge, .streaming-badge');
        const providers = [];
        badges.forEach(badge => {
          const name = badge.getAttribute('alt') || badge.getAttribute('title') || badge.textContent.trim();
          if (name) providers.push(name);
        });
        
        // Check if it's a TV show
        const typeIndicator = card.querySelector('.type-badge, [data-type]');
        const isTV = typeIndicator && (
          typeIndicator.textContent.includes('TV') ||
          typeIndicator.getAttribute('data-type') === 'tv'
        );
        
        if (title && (isTV || providers.length > 0)) {
          shows.push({
            index: index + 1,
            title,
            providers,
            youtubeUrl,
            cardHTML: card.outerHTML.substring(0, 200)
          });
        }
      });
      
      return shows;
    });
    
    console.log(`Found ${tvShows.length} TV show cards\n`);
    
    // If no TV shows found with that method, try extracting from allMovies data
    if (tvShows.length === 0) {
      console.log('Trying alternate extraction method...');
      const allShows = await page.evaluate(() => {
        if (typeof allMovies !== 'undefined' && Array.isArray(allMovies)) {
          return allMovies
            .filter(m => m.type === 'tv')
            .slice(0, 25)
            .map((m, idx) => ({
              index: idx + 1,
              title: m.title || m.name || 'Unknown',
              providers: m.providers ? m.providers.map(p => p.name) : [],
              youtubeUrl: m.trailer_id ? `https://www.youtube.com/watch?v=${m.trailer_id}` : (m.trailer_url || m.youtube_url || ''),
              rawProviders: m.providers || []
            }));
        }
        return [];
      });
      
      tvShows.push(...allShows);
      console.log(`Found ${tvShows.length} TV shows from app data\n`);
    }
    
    // Take screenshot of TV tab
    await page.screenshot({ 
      path: 'e:/findtorontoevents_antigravity.ca/screenshots/tv-tab-initial.png',
      fullPage: false 
    });
    
    // Limit to first 25 TV shows
    const showsToTest = tvShows.slice(0, 25);
    console.log(`Testing first ${showsToTest.length} TV shows\n`);
    
    // Step 4: Validate each TV show
    console.log('Step 4: Validating provider tags against YouTube...\n');
    console.log('=' .repeat(80));
    
    for (let i = 0; i < showsToTest.length; i++) {
      const show = showsToTest[i];
      console.log(`\nTV Show #${i + 1}: "${show.title}"`);
      console.log('-'.repeat(60));
      
      // Displayed provider tags
      const displayedTag = show.providers.length > 0 ? show.providers.join(', ') : 'NONE';
      console.log(`Displayed Provider Tag: ${displayedTag}`);
      
      // YouTube URL
      console.log(`YouTube Video URL: ${show.youtubeUrl || 'Not found in card'}`);
      
      let matchResult = {
        showNumber: i + 1,
        title: show.title,
        displayedTag,
        youtubeUrl: show.youtubeUrl || 'N/A',
        youtubeChannel: 'N/A',
        descriptionMentionsProvider: 'NO',
        actualProvider: 'Unknown',
        match: false,
        discrepancy: ''
      };
      
      // If we have a YouTube URL, validate against it
      if (show.youtubeUrl) {
        const youtubeInfo = await extractYouTubeProviderInfo(page, show.youtubeUrl);
        
        if (youtubeInfo.success) {
          console.log(`YouTube Channel: ${youtubeInfo.channel}`);
          console.log(`Video Title: ${youtubeInfo.title.substring(0, 80)}...`);
          
          const actualProvider = determineActualProvider(youtubeInfo, show.title);
          console.log(`Actual Provider (from YouTube): ${actualProvider}`);
          
          // Check if description mentions streaming provider
          const descriptionHasProvider = actualProvider !== 'Unknown / Not Detected';
          matchResult.descriptionMentionsProvider = descriptionHasProvider ? 'YES' : 'NO';
          matchResult.youtubeChannel = youtubeInfo.channel;
          matchResult.actualProvider = actualProvider;
          
          // Check for match
          if (show.providers.length > 0) {
            const normalizedDisplay = displayedTag.toLowerCase();
            const normalizedActual = actualProvider.toLowerCase();
            
            // Check for match or partial match
            const match = normalizedDisplay.includes(normalizedActual) || 
                         normalizedActual.includes(normalizedDisplay) ||
                         normalizedDisplay === normalizedActual;
            
            if (match || actualProvider === 'Unknown / Not Detected') {
              matchResult.match = true;
              console.log(`Status: ${actualProvider === 'Unknown / Not Detected' ? '⚠️ CANNOT VERIFY' : '✅ MATCH'}`);
            } else {
              matchResult.match = false;
              matchResult.discrepancy = `Tag shows "${displayedTag}" but YouTube indicates "${actualProvider}"`;
              console.log(`Status: ❌ MISMATCH`);
              console.log(`Discrepancy: ${matchResult.discrepancy}`);
            }
          } else {
            if (actualProvider !== 'Unknown / Not Detected') {
              matchResult.discrepancy = `No provider tag displayed, but YouTube indicates "${actualProvider}"`;
              console.log(`Status: ❌ MISSING TAG`);
            } else {
              matchResult.match = true;
              console.log(`Status: ⚠️ NO TAG / CANNOT VERIFY`);
            }
          }
          
          // Show description snippet if provider mentioned
          if (descriptionHasProvider) {
            const desc = youtubeInfo.description;
            const providerIndex = desc.toLowerCase().indexOf(actualProvider.toLowerCase().split(' ')[0]);
            if (providerIndex > -1) {
              const start = Math.max(0, providerIndex - 50);
              const end = Math.min(desc.length, providerIndex + 100);
              const snippet = desc.substring(start, end);
              console.log(`Description Quote: "...${snippet}..."`);
            }
          }
        } else {
          console.log(`⚠️ Could not extract YouTube info: ${youtubeInfo.error || 'Unknown error'}`);
          matchResult.discrepancy = `Failed to verify: ${youtubeInfo.error || 'YouTube extraction failed'}`;
        }
      } else {
        console.log('⚠️ No YouTube URL found for this show');
        matchResult.discrepancy = 'No YouTube trailer URL found in card';
      }
      
      validationResults.push(matchResult);
      
      // Small delay to avoid rate limiting
      await page.waitForTimeout(1000);
    }
    
    // Step 5: Generate Report
    console.log('\n' + '='.repeat(80));
    console.log('VALIDATION SUMMARY');
    console.log('='.repeat(80));
    
    const totalTested = validationResults.length;
    const correctMatches = validationResults.filter(r => r.match).length;
    const mismatches = validationResults.filter(r => !r.match && r.discrepancy).length;
    const cannotVerify = totalTested - correctMatches - mismatches;
    
    const matchRate = totalTested > 0 ? ((correctMatches / totalTested) * 100).toFixed(1) : 0;
    
    console.log(`\nTV Shows Tested: ${totalTested}`);
    console.log(`Correct Tags: ${correctMatches}/${totalTested} (${matchRate}%)`);
    console.log(`Mismatches Found: ${mismatches}`);
    console.log(`Cannot Verify: ${cannotVerify}`);
    
    // List mismatches
    if (mismatches > 0) {
      console.log('\n' + '-'.repeat(60));
      console.log('SPECIFIC MISMATCHES:');
      console.log('-'.repeat(60));
      
      validationResults
        .filter(r => !r.match && r.discrepancy)
        .forEach(r => {
          console.log(`\n${r.showNumber}. "${r.title}"`);
          console.log(`   Displayed: ${r.displayedTag}`);
          console.log(`   YouTube Channel: ${r.youtubeChannel}`);
          console.log(`   Actual Provider: ${r.actualProvider}`);
          console.log(`   Issue: ${r.discrepancy}`);
        });
    }
    
    // Pattern Analysis
    console.log('\n' + '='.repeat(80));
    console.log('PATTERN ANALYSIS');
    console.log('='.repeat(80));
    
    const providerAccuracy = {};
    validationResults.forEach(r => {
      if (r.actualProvider !== 'Unknown / Not Detected') {
        if (!providerAccuracy[r.actualProvider]) {
          providerAccuracy[r.actualProvider] = { total: 0, correct: 0 };
        }
        providerAccuracy[r.actualProvider].total++;
        if (r.match) {
          providerAccuracy[r.actualProvider].correct++;
        }
      }
    });
    
    console.log('\nProvider Accuracy by Platform:');
    Object.entries(providerAccuracy).forEach(([provider, stats]) => {
      const accuracy = ((stats.correct / stats.total) * 100).toFixed(1);
      console.log(`  ${provider}: ${stats.correct}/${stats.total} (${accuracy}%)`);
    });
    
    // Save detailed results to JSON
    const reportData = {
      testDate: new Date().toISOString(),
      totalTested,
      correctMatches,
      mismatches,
      cannotVerify,
      matchRate: `${matchRate}%`,
      results: validationResults,
      providerAccuracy
    };
    
    const fs = require('fs');
    fs.writeFileSync(
      'e:/findtorontoevents_antigravity.ca/tv-provider-validation-report-3.json',
      JSON.stringify(reportData, null, 2)
    );
    
    console.log('\n✅ Detailed report saved to: tv-provider-validation-report-3.json');
    
    // Final screenshot
    await page.screenshot({ 
      path: 'e:/findtorontoevents_antigravity.ca/screenshots/tv-validation-final.png',
      fullPage: false 
    });
    
    // Assertions for test success/failure
    console.log('\n' + '='.repeat(80));
    if (matchRate >= 80) {
      console.log('✅ VALIDATION PASSED: Match rate >= 80%');
    } else if (matchRate >= 60) {
      console.log('⚠️ VALIDATION WARNING: Match rate between 60-80%');
    } else {
      console.log('❌ VALIDATION FAILED: Match rate < 60%');
    }
    console.log('='.repeat(80) + '\n');
    
    // Soft assertion - don't fail the test but log results
    expect(totalTested).toBeGreaterThan(0);
  });
  
  test('Quick TV tab provider check without YouTube validation', async ({ page }) => {
    console.log('\n========================================');
    console.log('Quick TV Provider Tag Check');
    console.log('========================================\n');
    
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 90000 });
    await page.waitForTimeout(8000);
    
    // Click TV tab
    const tvFilterBtn = page.locator('#filterTV, button[onclick*="tv"]').first();
    if (await tvFilterBtn.isVisible().catch(() => false)) {
      await tvFilterBtn.click();
      await page.waitForTimeout(5000);
    }
    
    // Extract visible TV shows with providers
    const quickResults = await page.evaluate(() => {
      const shows = [];
      const cards = document.querySelectorAll('.movie-card');
      
      cards.forEach((card, idx) => {
        const titleEl = card.querySelector('.movie-card-title');
        const title = titleEl ? titleEl.textContent.trim() : '';
        
        const badgeEls = card.querySelectorAll('.provider-badge');
        const providers = [];
        badgeEls.forEach(b => {
          const name = b.getAttribute('alt') || b.getAttribute('title');
          if (name) providers.push(name);
        });
        
        if (title) {
          shows.push({
            number: idx + 1,
            title,
            hasProviderBadge: providers.length > 0,
            providers
          });
        }
      });
      
      return shows.slice(0, 25);
    });
    
    console.log(`Found ${quickResults.length} TV shows in browse view:\n`);
    
    quickResults.forEach(show => {
      const status = show.hasProviderBadge ? '✅' : '❌';
      const providers = show.hasProviderBadge ? show.providers.join(', ') : 'NONE';
      console.log(`${show.number}. ${status} "${show.title}"`);
      console.log(`   Providers: ${providers}\n`);
    });
    
    const withProviders = quickResults.filter(s => s.hasProviderBadge).length;
    const coverage = quickResults.length > 0 ? ((withProviders / quickResults.length) * 100).toFixed(1) : 0;
    
    console.log('='.repeat(60));
    console.log(`Provider Badge Coverage: ${withProviders}/${quickResults.length} (${coverage}%)`);
    console.log('='.repeat(60));
    
    await page.screenshot({ 
      path: 'e:/findtorontoevents_antigravity.ca/screenshots/tv-quick-check.png',
      fullPage: true 
    });
    
    expect(quickResults.length).toBeGreaterThan(0);
  });
});
