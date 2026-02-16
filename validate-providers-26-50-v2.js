/**
 * Provider Tag Validation Script #2 - Movies #26-50 (v2)
 * 
 * This script validates that streaming provider tags match actual YouTube video metadata
 * for movies #26-50 in the movieshows3 grid.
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
      
      // Get video title - try multiple selectors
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
      
      // Get description - try multiple selectors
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
      
      // Get channel name - try multiple selectors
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
        { name: 'Peacock', patterns: ['peacock'] },
        { name: 'YouTube', patterns: ['youtube movies', 'youtube premium'] }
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
    
    await page.waitForTimeout(8000);
    
    // Take initial screenshot
    await page.screenshot({ 
      path: path.join(SCREENSHOTS_DIR, 'movieshows3-initial.png'), 
      fullPage: true 
    });
    console.log('Initial screenshot saved');
    
    // Debug: Check what elements exist
    console.log('\nAnalyzing page structure...');
    const pageInfo = await page.evaluate(() => {
      const info = {
        bodyHTML: document.body.innerHTML.substring(0, 2000),
        possibleCards: []
      };
      
      // Try various selectors
      const selectors = [
        '.movie-card',
        '[class*="movie"]',
        '[class*="card"]',
        '.grid > div',
        '.content > div',
        'article',
        '.item'
      ];
      
      for (const selector of selectors) {
        const elements = document.querySelectorAll(selector);
        if (elements.length > 0) {
          info.possibleCards.push({
            selector,
            count: elements.length,
            sampleHTML: elements[0].outerHTML.substring(0, 300)
          });
        }
      }
      
      return info;
    });
    
    console.log(`\nFound possible card selectors:`);
    pageInfo.possibleCards.forEach(c => {
      console.log(`  ${c.selector}: ${c.count} elements`);
    });
    
    // Try to find the actual movie cards
    let movieCardsSelector = '.movie-card';
    let movieCardsFound = false;
    
    for (const card of pageInfo.possibleCards) {
      if (card.count >= 25) {
        movieCardsSelector = card.selector;
        movieCardsFound = true;
        console.log(`\nUsing selector: ${movieCardsSelector}`);
        break;
      }
    }
    
    if (!movieCardsFound) {
      console.log('\nCould not find movie cards. Analyzing page HTML...');
      console.log(pageInfo.bodyHTML);
      await browser.close();
      return;
    }
    
    // Scroll down to ensure movies #26-50 are loaded
    console.log('\nScrolling to load more movies...');
    for (let scrollY = 0; scrollY <= 5000; scrollY += 1000) {
      await page.evaluate((y) => window.scrollTo(0, y), scrollY);
      await page.waitForTimeout(1500);
    }
    
    // Get all movie cards and extract info
    console.log('\nExtracting movie data...');
    const allMovies = await page.evaluate((selector) => {
      const cards = document.querySelectorAll(selector);
      return Array.from(cards).map((card, index) => {
        // Try multiple title selectors
        const titleSelectors = [
          '.movie-card-title',
          '.title',
          'h3',
          'h4',
          '.movie-title',
          '[class*="title"]',
          'img[alt]'
        ];
        
        let title = 'Unknown';
        for (const ts of titleSelectors) {
          const el = card.querySelector(ts);
          if (el) {
            title = el.textContent.trim() || el.getAttribute('alt') || 'Unknown';
            if (title !== 'Unknown') break;
          }
        }
        
        // Get displayed provider badges - try multiple selectors
        const providerSelectors = [
          '.provider-badge',
          '.streaming-badge',
          '[class*="provider"] img',
          '[class*="streaming"] img',
          'img[alt*="Netflix"]',
          'img[alt*="Prime"]',
          'img[alt*="Disney"]',
          'img[alt*="HBO"]',
          'img[alt*="Hulu"]',
          'img[alt*="Apple"]',
          'img[alt*="Paramount"]',
          'img[alt*="Peacock"]'
        ];
        
        const displayedProviders = [];
        for (const ps of providerSelectors) {
          const elements = card.querySelectorAll(ps);
          elements.forEach(el => {
            const alt = el.getAttribute('alt');
            const titleAttr = el.getAttribute('title');
            const src = el.getAttribute('src') || '';
            
            // Check for provider logos by alt/title or src
            const providerNames = ['Netflix', 'Prime', 'Disney', 'HBO', 'Hulu', 'Apple', 'Paramount', 'Peacock'];
            for (const name of providerNames) {
              if ((alt && alt.includes(name)) || 
                  (titleAttr && titleAttr.includes(name)) ||
                  (src.toLowerCase().includes(name.toLowerCase()))) {
                displayedProviders.push(name);
              }
            }
          });
        }
        
        // Get trailer link
        let trailerUrl = '';
        const links = card.querySelectorAll('a');
        for (const link of links) {
          if (link.href && (link.href.includes('youtube') || link.href.includes('youtu.be'))) {
            trailerUrl = link.href;
            break;
          }
        }
        
        // Get all text content for provider mentions
        const allText = card.textContent.toLowerCase();
        const textProviders = [];
        if (allText.includes('netflix')) textProviders.push('Netflix');
        if (allText.includes('prime')) textProviders.push('Prime Video');
        if (allText.includes('disney')) textProviders.push('Disney+');
        if (allText.includes('hbo')) textProviders.push('HBO Max');
        if (allText.includes('hulu')) textProviders.push('Hulu');
        if (allText.includes('apple')) textProviders.push('Apple TV+');
        if (allText.includes('paramount')) textProviders.push('Paramount+');
        if (allText.includes('peacock')) textProviders.push('Peacock');
        
        return {
          index: index + 1,
          title,
          displayedProviders: [...new Set([...displayedProviders, ...textProviders])],
          trailerUrl,
          allText: allText.substring(0, 200)
        };
      });
    }, movieCardsSelector);
    
    console.log(`\nTotal movies found: ${allMovies.length}`);
    
    if (allMovies.length < 50) {
      console.log(`WARNING: Only ${allMovies.length} movies found, expected at least 50`);
    }
    
    // Get movies #26-50 (or whatever we have)
    const movies26to50 = allMovies.slice(25, 50);
    
    if (movies26to50.length === 0) {
      console.log('ERROR: No movies found in range #26-50');
      console.log('\nAll movies found:');
      allMovies.forEach(m => console.log(`  #${m.index}: ${m.title}`));
      await browser.close();
      return;
    }
    
    console.log(`\n=== Processing Movies #26-50 (${movies26to50.length} movies) ===\n`);
    
    // Take screenshot of the grid area
    await page.screenshot({ 
      path: path.join(SCREENSHOTS_DIR, 'movies-26-50-grid.png'), 
      fullPage: false 
    });
    
    // Process each movie
    for (let i = 0; i < movies26to50.length; i++) {
      const movie = movies26to50[i];
      console.log(`\n--- Movie #${movie.index}: "${movie.title}" ---`);
      console.log(`Displayed Provider Tag: [${movie.displayedProviders.join(', ') || 'NONE'}]`);
      
      let youtubeUrl = movie.trailerUrl;
      let youtubeMetadata = null;
      
      // If no direct trailer URL, try to find it
      if (!youtubeUrl) {
        try {
          const cards = await page.$$(movieCardsSelector);
          if (cards[movie.index - 1]) {
            const card = cards[movie.index - 1];
            
            // Look for any link
            const links = await card.$$('a');
            for (const link of links) {
              const href = await link.getAttribute('href');
              if (href) {
                if (href.includes('youtube') || href.includes('youtu.be')) {
                  youtubeUrl = href;
                  break;
                }
                // Sometimes the trailer URL is in a data attribute
                const dataTrailer = await link.getAttribute('data-trailer');
                if (dataTrailer) {
                  youtubeUrl = dataTrailer;
                  break;
                }
              }
            }
            
            // Check for buttons with onclick handlers
            if (!youtubeUrl) {
              const buttons = await card.$$('button, [role="button"]');
              for (const btn of buttons) {
                const onclick = await btn.getAttribute('onclick');
                if (onclick && (onclick.includes('youtube') || onclick.includes('youtu.be'))) {
                  const match = onclick.match(/(https?:\/\/(www\.)?(youtube|youtu\.be)[^\s'"]+)/);
                  if (match) {
                    youtubeUrl = match[0];
                    break;
                  }
                }
              }
            }
          }
        } catch (error) {
          console.log(`Could not extract trailer URL: ${error.message}`);
        }
      }
      
      console.log(`YouTube Video URL: ${youtubeUrl || 'NOT FOUND'}`);
      
      // Extract YouTube metadata if URL found
      if (youtubeUrl) {
        console.log('Extracting YouTube metadata...');
        youtubeMetadata = await extractYouTubeProvider(browser, youtubeUrl);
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
      
      if (!youtubeUrl) {
        match = 'UNKNOWN';
        discrepancyReason = 'No YouTube trailer URL found - cannot verify';
      } else if (movie.displayedProviders.length === 0 && youtubeMetadata.extractedProviders.length === 0) {
        match = 'YES';
        discrepancyReason = 'No providers indicated on either side';
      } else if (movie.displayedProviders.length === 0 && youtubeMetadata.extractedProviders.length > 0) {
        match = 'NO';
        discrepancyReason = `Missing provider badge: ${youtubeMetadata.extractedProviders.join(', ')}`;
      } else if (movie.displayedProviders.length > 0 && youtubeMetadata.extractedProviders.length === 0) {
        match = 'NO';
        discrepancyReason = `Provider badge shown but not confirmed by YouTube: ${movie.displayedProviders.join(', ')}`;
      } else {
        // Check if any match
        const hasMatch = movie.displayedProviders.some(dp => 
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
          discrepancyReason = `Mismatch: Displayed [${movie.displayedProviders.join(', ')}] vs YouTube [${youtubeMetadata.extractedProviders.join(', ')}]`;
        }
      }
      
      console.log(`MATCH: [${match}]`);
      if (match === 'NO') {
        console.log(`Discrepancy: ${discrepancyReason}`);
      }
      
      // Store result
      validationResults.push({
        movieNumber: movie.index,
        title: movie.title,
        displayedProviderTag: movie.displayedProviders.join(', ') || 'NONE',
        youtubeVideoUrl: youtubeUrl || 'NOT FOUND',
        youtubeDescription: youtubeMetadata ? youtubeMetadata.description.substring(0, 200) : 'N/A',
        youtubeChannel: youtubeMetadata ? youtubeMetadata.channelName : 'N/A',
        actualProviderFromYouTube: youtubeMetadata ? youtubeMetadata.extractedProviders.join(', ') : 'N/A',
        match: match,
        discrepancyExplanation: discrepancyReason
      });
      
      // Small delay between movies
      await page.waitForTimeout(1000);
    }
    
    // Generate report
    generateReport();
    
  } catch (error) {
    console.error(`Fatal error: ${error.message}`);
    console.error(error.stack);
    
    // Try to take error screenshot
    try {
      await page.screenshot({ 
        path: path.join(SCREENSHOTS_DIR, 'error-screenshot.png'), 
        fullPage: true 
      });
      console.log('Error screenshot saved');
    } catch {}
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
  
  console.log(`Correct Tags: ${correctCount}/${validationResults.length} (${((correctCount/validationResults.length)*100).toFixed(1)}%)`);
  console.log(`Incorrect Tags: ${incorrectCount}/${validationResults.length} (${((incorrectCount/validationResults.length)*100).toFixed(1)}%)`);
  console.log(`Unknown/Unable to Verify: ${unknownCount}/${validationResults.length} (${((unknownCount/validationResults.length)*100).toFixed(1)}%)`);
  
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
      accuracy: `${((correctCount/validationResults.length)*100).toFixed(1)}%`
    },
    results: validationResults
  }, null, 2));
  
  console.log(`\n\nFull report saved to: ${resultsPath}`);
  console.log('='.repeat(80));
}

// Run the validation
runValidation().catch(console.error);
