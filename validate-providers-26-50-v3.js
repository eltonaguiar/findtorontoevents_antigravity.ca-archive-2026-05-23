/**
 * Provider Tag Validation Script #2 - Movies #26-50 (v3)
 * 
 * Based on screenshot analysis, the page shows a featured view with hero movie.
 * Need to navigate to grid view and scroll to find movies #26-50.
 */

const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';
const SCREENSHOTS_DIR = 'e:/findtorontoevents_antigravity.ca/screenshots';

// Ensure screenshots directory exists
if (!fs.existsSync(SCREENSHOTS_DIR)) {
  fs.mkdirSync(SCREENSHOTS_DIR, { recursive: true });
}

// Results storage
const validationResults = [];

/**
 * Extract provider information from YouTube video page
 */
async function extractYouTubeProvider(browser, youtubeUrl) {
  const context = await browser.newContext();
  const page = await context.newPage();
  
  try {
    await page.goto(youtubeUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
    await page.waitForTimeout(3000);
    
    // Extract video metadata
    const metadata = await page.evaluate(() => {
      const result = {
        title: '',
        description: '',
        channelName: '',
        extractedProviders: []
      };
      
      // Get video title
      const titleSelectors = [
        'h1.title yt-formatted-string',
        'h1.ytd-watch-metadata yt-formatted-string',
        '#title h1',
        'yt-formatted-string.ytd-watch-metadata',
        'h1 yt-formatted-string'
      ];
      
      for (const selector of titleSelectors) {
        const titleEl = document.querySelector(selector);
        if (titleEl) {
          result.title = titleEl.textContent.trim();
          break;
        }
      }
      
      // Get description
      const descSelectors = [
        '#description-inline-expander yt-formatted-string',
        '#description yt-formatted-string',
        '#description-text',
        'ytd-expandable-video-description-bodyRenderer yt-formatted-string'
      ];
      
      for (const selector of descSelectors) {
        const descEl = document.querySelector(selector);
        if (descEl) {
          result.description = descEl.textContent.trim().substring(0, 500);
          break;
        }
      }
      
      // Get channel name
      const channelSelectors = [
        '#channel-name yt-formatted-string a',
        'ytd-channel-name yt-formatted-string a',
        '#text-container yt-formatted-string a',
        '#channel-name a'
      ];
      
      for (const selector of channelSelectors) {
        const channelEl = document.querySelector(selector);
        if (channelEl) {
          result.channelName = channelEl.textContent.trim();
          break;
        }
      }
      
      // Extract providers from text
      const textToSearch = (result.title + ' ' + result.description + ' ' + result.channelName).toLowerCase();
      
      const providerPatterns = [
        { name: 'Netflix', patterns: ['netflix'] },
        { name: 'Prime Video', patterns: ['prime video', 'amazon prime', 'primevideo'] },
        { name: 'Disney+', patterns: ['disney+', 'disney plus'] },
        { name: 'HBO Max', patterns: ['hbo max', 'hbo'] },
        { name: 'Hulu', patterns: ['hulu'] },
        { name: 'Apple TV+', patterns: ['apple tv+', 'apple tv plus', 'appletv'] },
        { name: 'Paramount+', patterns: ['paramount+', 'paramount plus'] },
        { name: 'Peacock', patterns: ['peacock'] }
      ];
      
      for (const provider of providerPatterns) {
        for (const pattern of provider.patterns) {
          if (textToSearch.includes(pattern)) {
            result.extractedProviders.push(provider.name);
            break;
          }
        }
      }
      
      return result;
    });
    
    await context.close();
    return metadata;
  } catch (error) {
    await context.close();
    console.error(`Error extracting YouTube metadata: ${error.message}`);
    return { title: '', description: '', channelName: '', extractedProviders: [], error: error.message };
  }
}

async function runValidation() {
  console.log('=== Starting Provider Tag Validation #2 - Movies #26-50 ===\n');
  
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
  });
  const page = await context.newPage();
  
  try {
    // Navigate to the page
    console.log('Loading MOVIESHOWS3 page...');
    const response = await page.goto(BASE_URL, { waitUntil: 'networkidle', timeout: 60000 });
    console.log(`Page loaded with status: ${response.status()}`);
    console.log(`Final URL: ${page.url()}`);
    
    await page.waitForTimeout(5000);
    
    // Click somewhere to dismiss any modal/popup
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);
    
    // Click on "Movies" tab to see grid view
    console.log('Looking for Movies tab...');
    const moviesTab = await page.$('text=Movies');
    if (moviesTab) {
      await moviesTab.click();
      console.log('Clicked Movies tab');
      await page.waitForTimeout(3000);
    }
    
    // Take screenshot
    await page.screenshot({ 
      path: path.join(SCREENSHOTS_DIR, 'movieshows3-movies-tab.png'), 
      fullPage: true 
    });
    
    // Analyze page structure to find movie cards
    console.log('\nAnalyzing page structure...');
    const pageInfo = await page.evaluate(() => {
      const info = {
        titleElements: [],
        gridContainers: [],
        possibleCards: []
      };
      
      // Find grid containers
      const grids = document.querySelectorAll('[class*="grid"], [class*="list"], [class*="container"]');
      grids.forEach((g, i) => {
        if (g.children.length > 10) {
          info.gridContainers.push({
            index: i,
            childCount: g.children.length,
            className: g.className.substring(0, 100)
          });
        }
      });
      
      // Find title elements
      const titles = document.querySelectorAll('h1, h2, h3, h4, [class*="title"]');
      titles.forEach((t, i) => {
        if (i < 20) {
          info.titleElements.push({
            tag: t.tagName,
            text: t.textContent.trim().substring(0, 50),
            className: t.className.substring(0, 50)
          });
        }
      });
      
      return info;
    });
    
    console.log('Grid containers found:', pageInfo.gridContainers);
    console.log('Sample title elements:', pageInfo.titleElements.slice(0, 10));
    
    // Try to find movie cards with different selectors
    const movieCards = await page.evaluate(() => {
      // Try to find elements that look like movie cards
      const allElements = document.querySelectorAll('*');
      const cards = [];
      
      for (const el of allElements) {
        // Check if element has a title and image
        const img = el.querySelector('img');
        const titleEl = el.querySelector('h3, h4, .title, [class*="title"]');
        
        if (img && titleEl && el.children.length >= 2 && el.children.length <= 10) {
          const rect = el.getBoundingClientRect();
          if (rect.width > 100 && rect.height > 150 && rect.width < 400 && rect.height < 600) {
            cards.push({
              title: titleEl.textContent.trim(),
              hasImage: true,
              className: el.className.substring(0, 50)
            });
          }
        }
      }
      
      return cards.slice(0, 60); // Get first 60 potential cards
    });
    
    console.log(`\nFound ${movieCards.length} potential movie cards`);
    movieCards.slice(0, 30).forEach((c, i) => {
      console.log(`  ${i + 1}. ${c.title}`);
    });
    
    // Get movies #26-50
    const movies26to50 = movieCards.slice(25, 50);
    
    if (movies26to50.length === 0) {
      console.log('ERROR: Could not find movies #26-50');
      await browser.close();
      return;
    }
    
    console.log(`\n=== Processing Movies #26-50 (${movies26to50.length} movies) ===\n`);
    
    // For each movie in the range, we need to:
    // 1. Get the displayed provider tag from the page
    // 2. Click to open the movie details
    // 3. Extract the YouTube trailer URL
    // 4. Verify the provider on YouTube
    
    // For now, let's collect what we can see on the page
    for (let i = 0; i < movies26to50.length; i++) {
      const movieIndex = 26 + i;
      const movieTitle = movies26to50[i].title;
      
      console.log(`\n--- Movie #${movieIndex}: "${movieTitle}" ---`);
      
      // Try to find provider badges for this movie
      const providerInfo = await page.evaluate((title) => {
        // Find the card with this title
        const allElements = document.querySelectorAll('*');
        let card = null;
        
        for (const el of allElements) {
          const titleEl = el.querySelector('h3, h4, .title, [class*="title"]');
          if (titleEl && titleEl.textContent.trim() === title) {
            card = el;
            break;
          }
        }
        
        if (!card) return { displayedProviders: [], trailerUrl: '' };
        
        // Look for provider badges
        const displayedProviders = [];
        
        // Check for images with provider names
        const images = card.querySelectorAll('img');
        images.forEach(img => {
          const alt = img.getAttribute('alt') || '';
          const src = img.getAttribute('src') || '';
          
          const providers = ['Netflix', 'Prime', 'Disney', 'HBO', 'Hulu', 'Apple', 'Paramount', 'Peacock'];
          providers.forEach(p => {
            if (alt.includes(p) || src.toLowerCase().includes(p.toLowerCase())) {
              displayedProviders.push(p);
            }
          });
        });
        
        // Check text content
        const text = card.textContent;
        if (text.includes('Netflix')) displayedProviders.push('Netflix');
        if (text.includes('Prime')) displayedProviders.push('Prime Video');
        if (text.includes('Disney')) displayedProviders.push('Disney+');
        if (text.includes('HBO')) displayedProviders.push('HBO Max');
        if (text.includes('Hulu')) displayedProviders.push('Hulu');
        if (text.includes('Apple')) displayedProviders.push('Apple TV+');
        if (text.includes('Paramount')) displayedProviders.push('Paramount+');
        if (text.includes('Peacock')) displayedProviders.push('Peacock');
        
        // Look for trailer link
        let trailerUrl = '';
        const links = card.querySelectorAll('a');
        links.forEach(link => {
          if (link.href && (link.href.includes('youtube') || link.href.includes('youtu.be'))) {
            trailerUrl = link.href;
          }
        });
        
        return { 
          displayedProviders: [...new Set(displayedProviders)],
          trailerUrl 
        };
      }, movieTitle);
      
      console.log(`Displayed Provider Tag: [${providerInfo.displayedProviders.join(', ') || 'NONE'}]`);
      console.log(`YouTube Video URL: ${providerInfo.trailerUrl || 'NOT FOUND'}`);
      
      // Extract YouTube metadata if URL found
      let youtubeMetadata = null;
      if (providerInfo.trailerUrl) {
        console.log('Extracting YouTube metadata...');
        youtubeMetadata = await extractYouTubeProvider(browser, providerInfo.trailerUrl);
        console.log(`YouTube Description: ${youtubeMetadata.description.substring(0, 200)}...`);
        console.log(`YouTube Channel: ${youtubeMetadata.channelName}`);
        console.log(`Actual Provider from YouTube: [${youtubeMetadata.extractedProviders.join(', ') || 'NONE'}]`);
      } else {
        console.log('YouTube Description: N/A (no trailer URL found)');
        console.log('YouTube Channel: N/A');
        console.log('Actual Provider from YouTube: [NONE]');
      }
      
      // Compare providers
      let match = 'NO';
      let discrepancyReason = '';
      
      if (!providerInfo.trailerUrl) {
        match = 'UNKNOWN';
        discrepancyReason = 'No YouTube trailer URL found - cannot verify';
      } else if (providerInfo.displayedProviders.length === 0 && youtubeMetadata.extractedProviders.length === 0) {
        match = 'YES';
        discrepancyReason = 'No providers indicated on either side';
      } else if (providerInfo.displayedProviders.length === 0 && youtubeMetadata.extractedProviders.length > 0) {
        match = 'NO';
        discrepancyReason = `Missing provider badge: ${youtubeMetadata.extractedProviders.join(', ')}`;
      } else if (providerInfo.displayedProviders.length > 0 && youtubeMetadata.extractedProviders.length === 0) {
        match = 'NO';
        discrepancyReason = `Provider badge shown but not confirmed by YouTube: ${providerInfo.displayedProviders.join(', ')}`;
      } else {
        // Check if any match
        const hasMatch = providerInfo.displayedProviders.some(dp => 
          youtubeMetadata.extractedProviders.some(yp => 
            dp.toLowerCase().includes(yp.toLowerCase()) || 
            yp.toLowerCase().includes(dp.toLowerCase())
          )
        );
        
        if (hasMatch) {
          match = 'YES';
          discrepancyReason = 'Provider information matches';
        } else {
          match = 'NO';
          discrepancyReason = `Mismatch: Displayed [${providerInfo.displayedProviders.join(', ')}] vs YouTube [${youtubeMetadata.extractedProviders.join(', ')}]`;
        }
      }
      
      console.log(`MATCH: [${match}]`);
      if (match === 'NO') {
        console.log(`Discrepancy: ${discrepancyReason}`);
      }
      
      // Store result
      validationResults.push({
        movieNumber: movieIndex,
        title: movieTitle,
        displayedProviderTag: providerInfo.displayedProviders.join(', ') || 'NONE',
        youtubeVideoUrl: providerInfo.trailerUrl || 'NOT FOUND',
        youtubeDescription: youtubeMetadata ? youtubeMetadata.description.substring(0, 200) : 'N/A',
        youtubeChannel: youtubeMetadata ? youtubeMetadata.channelName : 'N/A',
        actualProviderFromYouTube: youtubeMetadata ? youtubeMetadata.extractedProviders.join(', ') : 'N/A',
        match: match,
        discrepancyExplanation: discrepancyReason
      });
    }
    
    // Generate report
    generateReport();
    
  } catch (error) {
    console.error(`Fatal error: ${error.message}`);
    console.error(error.stack);
  } finally {
    await browser.close();
  }
}

function generateReport() {
  console.log('\n\n' + '='.repeat(80));
  console.log('PROVIDER TAG VALIDATION REPORT #2');
  console.log('='.repeat(80));
  console.log(`\nMovies Tested: ${validationResults.length} (movies #26-50)`);
  
  const correctCount = validationResults.filter(r => r.match === 'YES').length;
  const incorrectCount = validationResults.filter(r => r.match === 'NO').length;
  const unknownCount = validationResults.filter(r => r.match === 'UNKNOWN').length;
  
  console.log(`Correct Tags: ${correctCount}/${validationResults.length} (${validationResults.length > 0 ? ((correctCount/validationResults.length)*100).toFixed(1) : 0}%)`);
  console.log(`Incorrect Tags: ${incorrectCount}/${validationResults.length} (${validationResults.length > 0 ? ((incorrectCount/validationResults.length)*100).toFixed(1) : 0}%)`);
  console.log(`Unknown/Unable to Verify: ${unknownCount}/${validationResults.length} (${validationResults.length > 0 ? ((unknownCount/validationResults.length)*100).toFixed(1) : 0}%)`);
  
  // List all movies tested
  console.log('\n' + '-'.repeat(80));
  console.log('DETAILED RESULTS:');
  console.log('-'.repeat(80));
  
  for (const result of validationResults) {
    console.log(`\nMovie #${result.movieNumber}: "${result.title}"`);
    console.log(`  Displayed Provider Tag: [${result.displayedProviderTag}]`);
    console.log(`  YouTube Video URL: ${result.youtubeVideoUrl}`);
    console.log(`  YouTube Description: ${result.youtubeDescription.substring(0, 100)}...`);
    console.log(`  YouTube Channel: ${result.youtubeChannel}`);
    console.log(`  Actual Provider from YouTube: [${result.actualProviderFromYouTube}]`);
    console.log(`  MATCH: [${result.match}]`);
    if (result.match === 'NO') {
      console.log(`  Discrepancy: ${result.discrepancyExplanation}`);
    }
  }
  
  // Mismatches section
  if (incorrectCount > 0) {
    console.log('\n' + '='.repeat(80));
    console.log('MISMATCHES FOUND:');
    console.log('='.repeat(80));
    
    validationResults.filter(r => r.match === 'NO').forEach(r => {
      console.log(`\n  Movie #${r.movieNumber}: "${r.title}"`);
      console.log(`    Displayed: [${r.displayedProviderTag}]`);
      console.log(`    YouTube:   [${r.actualProviderFromYouTube}]`);
      console.log(`    Issue:     ${r.discrepancyExplanation}`);
    });
  }
  
  // Summary section
  console.log('\n' + '='.repeat(80));
  console.log('SUMMARY:');
  console.log('='.repeat(80));
  
  // Count by provider
  const providerCounts = {};
  validationResults.forEach(r => {
    if (r.displayedProviderTag !== 'NONE') {
      const providers = r.displayedProviderTag.split(', ');
      providers.forEach(p => {
        providerCounts[p] = (providerCounts[p] || 0) + 1;
      });
    }
  });
  
  console.log('\nProvider Badge Distribution:');
  if (Object.keys(providerCounts).length === 0) {
    console.log('  No provider badges found in this range');
  } else {
    Object.entries(providerCounts)
      .sort((a, b) => b[1] - a[1])
      .forEach(([provider, count]) => {
        console.log(`  ${provider}: ${count} movies`);
      });
  }
  
  console.log('\nCommon Mismatch Patterns:');
  const mismatches = validationResults.filter(r => r.match === 'NO');
  if (mismatches.length === 0) {
    console.log('  No mismatches found!');
  } else {
    const missingBadges = mismatches.filter(r => r.displayedProviderTag === 'NONE').length;
    const wrongBadges = mismatches.filter(r => r.displayedProviderTag !== 'NONE' && r.actualProviderFromYouTube !== 'N/A').length;
    const unverifiedBadges = mismatches.filter(r => r.actualProviderFromYouTube === 'N/A').length;
    
    console.log(`  Missing provider badges: ${missingBadges}`);
    console.log(`  Incorrect provider badges: ${wrongBadges}`);
    console.log(`  Unable to verify: ${unverifiedBadges}`);
  }
  
  console.log('\nRecommended Fixes:');
  if (incorrectCount === 0) {
    console.log('  No fixes needed - all provider tags are accurate!');
  } else {
    const missingProviderMovies = validationResults
      .filter(r => r.match === 'NO' && r.displayedProviderTag === 'NONE' && r.actualProviderFromYouTube !== 'N/A')
      .map(r => `#${r.movieNumber}: ${r.title} (${r.actualProviderFromYouTube})`);
    
    const wrongProviderMovies = validationResults
      .filter(r => r.match === 'NO' && r.displayedProviderTag !== 'NONE' && r.actualProviderFromYouTube !== 'N/A')
      .map(r => `#${r.movieNumber}: ${r.title} (displayed: ${r.displayedProviderTag}, actual: ${r.actualProviderFromYouTube})`);
    
    if (missingProviderMovies.length > 0) {
      console.log('\n  Add missing provider badges:');
      missingProviderMovies.forEach(m => console.log(`    - ${m}`));
    }
    
    if (wrongProviderMovies.length > 0) {
      console.log('\n  Correct incorrect provider badges:');
      wrongProviderMovies.forEach(m => console.log(`    - ${m}`));
    }
  }
  
  // Save results to JSON
  const resultsPath = 'e:/findtorontoevents_antigravity.ca/provider-validation-report-26-50.json';
  fs.writeFileSync(resultsPath, JSON.stringify({
    reportDate: new Date().toISOString(),
    summary: {
      totalTested: validationResults.length,
      correct: correctCount,
      incorrect: incorrectCount,
      unknown: unknownCount,
      accuracy: validationResults.length > 0 ? `${((correctCount/validationResults.length)*100).toFixed(1)}%` : 'N/A'
    },
    results: validationResults
  }, null, 2));
  
  console.log(`\n\nFull report saved to: ${resultsPath}`);
  console.log('='.repeat(80));
}

// Run the validation
runValidation().catch(console.error);
