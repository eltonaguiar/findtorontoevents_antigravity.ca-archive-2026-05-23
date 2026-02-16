/**
 * Provider Tag Validation Test #2 - Movies #26-50
 * 
 * This test validates that streaming provider tags match actual YouTube video metadata
 * for movies #26-50 in the movieshows3 grid.
 */

const { test, expect } = require('@playwright/test');

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';

// Results storage
const validationResults = [];

/**
 * Extract provider information from YouTube video page
 */
async function extractYouTubeProvider(page, youtubeUrl) {
  try {
    // Open YouTube video in new tab
    const newPage = await page.context().newPage();
    await newPage.goto(youtubeUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
    await newPage.waitForTimeout(3000);
    
    // Extract video metadata
    const metadata = await newPage.evaluate(() => {
      const result = {
        title: '',
        description: '',
        channelName: '',
        extractedProviders: []
      };
      
      // Get video title
      const titleEl = document.querySelector('h1.title yt-formatted-string, h1.ytd-watch-metadata yt-formatted-string, #title h1');
      if (titleEl) {
        result.title = titleEl.textContent.trim();
      }
      
      // Get description
      const descEl = document.querySelector('#description-inline-expander yt-formatted-string, #description yt-formatted-string, #description-text');
      if (descEl) {
        result.description = descEl.textContent.trim().substring(0, 500);
      }
      
      // Get channel name
      const channelEl = document.querySelector('#channel-name yt-formatted-string a, ytd-channel-name yt-formatted-string a, #text-container yt-formatted-string a');
      if (channelEl) {
        result.channelName = channelEl.textContent.trim();
      }
      
      // Extract providers from text
      const textToSearch = (result.title + ' ' + result.description + ' ' + result.channelName).toLowerCase();
      
      const providerPatterns = [
        { name: 'Netflix', patterns: ['netflix'] },
        { name: 'Prime Video', patterns: ['prime video', 'amazon prime', 'primevideo'] },
        { name: 'Disney+', patterns: ['disney+', 'disney plus'] },
        { name: 'HBO Max', patterns: ['hbo max', 'max'] },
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
    
    await newPage.close();
    return metadata;
  } catch (error) {
    console.error(`Error extracting YouTube metadata: ${error.message}`);
    return { title: '', description: '', channelName: '', extractedProviders: [], error: error.message };
  }
}

test.describe('Provider Tag Validation #2 - Movies #26-50', () => {
  
  test('Extract and validate movies #26-50', async ({ page, context }) => {
    // Navigate to the page
    await page.goto(BASE_URL, { waitUntil: 'networkidle', timeout: 60000 });
    await page.waitForTimeout(5000);
    
    // Wait for movie cards to load
    await page.waitForSelector('.movie-card', { timeout: 30000 });
    
    // Get all movie cards and extract info for #26-50 (index 25-49)
    const moviesData = await page.evaluate(() => {
      const cards = document.querySelectorAll('.movie-card');
      const results = [];
      
      for (let i = 25; i < Math.min(50, cards.length); i++) {
        const card = cards[i];
        if (!card) continue;
        
        const titleEl = card.querySelector('.movie-card-title, .title, h3, h4');
        const title = titleEl ? titleEl.textContent.trim() : 'Unknown';
        
        // Get displayed provider badges
        const providerBadges = card.querySelectorAll('.provider-badge, .streaming-badge, [class*="provider"] img, [class*="streaming"] img');
        const displayedProviders = [];
        providerBadges.forEach(badge => {
          const providerName = badge.getAttribute('alt') || badge.getAttribute('title') || '';
          if (providerName) {
            displayedProviders.push(providerName);
          }
        });
        
        // Get trailer link
        let trailerUrl = '';
        const trailerLink = card.querySelector('a[href*="youtube"], a[href*="youtu.be"], .trailer-link, [data-trailer]');
        if (trailerLink) {
          trailerUrl = trailerLink.href;
        }
        
        // Get any clickable element that might open trailer
        const clickableElements = card.querySelectorAll('a, button, [role="button"]');
        const clickableInfo = [];
        clickableElements.forEach((el, idx) => {
          if (el.href && (el.href.includes('youtube') || el.href.includes('youtu.be'))) {
            clickableInfo.push({ type: 'link', href: el.href, text: el.textContent.trim().substring(0, 30) });
          }
        });
        
        results.push({
          index: i + 1,
          title,
          displayedProviders,
          trailerUrl,
          clickableInfo,
          cardHTML: card.outerHTML.substring(0, 1000)
        });
      }
      
      return results;
    });
    
    console.log(`\n=== Found ${moviesData.length} movies (#26-50) ===\n`);
    
    // Take screenshot of the grid area
    await page.screenshot({ 
      path: 'e:/findtorontoevents_antigravity.ca/screenshots/movies-26-50-grid.png', 
      fullPage: false 
    });
    
    // Process each movie
    for (const movie of moviesData) {
      console.log(`\n--- Movie #${movie.index}: ${movie.title} ---`);
      console.log(`Displayed Providers: ${movie.displayedProviders.join(', ') || 'NONE'}`);
      
      // Find and click on the movie card to get trailer
      try {
        // Find the card with this title
        const cardLocator = page.locator('.movie-card').nth(movie.index - 1);
        
        // Look for trailer button/link within the card
        const trailerButton = cardLocator.locator('a[href*="youtube"], a[href*="youtu.be"], button:has-text("Trailer"), [role="button"]').first();
        
        let youtubeUrl = movie.trailerUrl;
        
        if (!youtubeUrl && await trailerButton.count() > 0) {
          // Click and see what happens
          const [newPage] = await Promise.all([
            context.waitForEvent('page', { timeout: 10000 }).catch(() => null),
            trailerButton.click()
          ]);
          
          if (newPage) {
            await newPage.waitForLoadState('domcontentloaded', { timeout: 15000 });
            youtubeUrl = newPage.url();
            await newPage.close();
          }
        }
        
        // If still no URL, try to find it from the page structure
        if (!youtubeUrl) {
          // Try clicking on the card itself
          await cardLocator.click();
          await page.waitForTimeout(2000);
          
          // Check if a modal opened with trailer
          const modalTrailer = page.locator('iframe[src*="youtube"], a[href*="youtube"]').first();
          if (await modalTrailer.count() > 0) {
            const src = await modalTrailer.getAttribute('src') || await modalTrailer.getAttribute('href');
            if (src) {
              youtubeUrl = src;
            }
          }
          
          // Close modal if exists
          const closeButton = page.locator('button:has-text("Close"), button:has-text("X"), .modal-close, [aria-label="Close"]').first();
          if (await closeButton.count() > 0) {
            await closeButton.click();
          }
        }
        
        console.log(`YouTube URL: ${youtubeUrl || 'NOT FOUND'}`);
        
        let youtubeMetadata = null;
        if (youtubeUrl) {
          // Extract provider from YouTube
          youtubeMetadata = await extractYouTubeProvider(page, youtubeUrl);
          console.log(`YouTube Title: ${youtubeMetadata.title.substring(0, 80)}`);
          console.log(`YouTube Channel: ${youtubeMetadata.channelName}`);
          console.log(`Extracted Providers from YouTube: ${youtubeMetadata.extractedProviders.join(', ') || 'NONE'}`);
        }
        
        // Compare providers
        const displayedSet = new Set(movie.displayedProviders.map(p => p.toLowerCase()));
        const actualSet = new Set(youtubeMetadata ? youtubeMetadata.extractedProviders.map(p => p.toLowerCase()) : []);
        
        // Check for match
        let match = 'NO';
        let matchReason = '';
        
        if (movie.displayedProviders.length === 0 && (!youtubeMetadata || youtubeMetadata.extractedProviders.length === 0)) {
          match = 'YES';
          matchReason = 'No providers on both sides';
        } else if (movie.displayedProviders.length > 0 && youtubeMetadata && youtubeMetadata.extractedProviders.length > 0) {
          // Check if any provider matches
          const hasMatch = movie.displayedProviders.some(dp => 
            youtubeMetadata.extractedProviders.some(yp => 
              dp.toLowerCase().includes(yp.toLowerCase()) || 
              yp.toLowerCase().includes(dp.toLowerCase())
            )
          );
          
          if (hasMatch) {
            match = 'YES';
            matchReason = 'At least one provider matches';
          } else {
            match = 'NO';
            matchReason = 'No matching providers found';
          }
        } else if (movie.displayedProviders.length > 0) {
          match = 'NO';
          matchReason = 'Has displayed provider but no YouTube metadata found';
        } else {
          match = 'NO';
          matchReason = 'YouTube has providers but none displayed';
        }
        
        console.log(`MATCH: ${match} - ${matchReason}`);
        
        // Store result
        validationResults.push({
          movieNumber: movie.index,
          title: movie.title,
          displayedProviders: movie.displayedProviders,
          youtubeUrl: youtubeUrl || 'NOT FOUND',
          youtubeTitle: youtubeMetadata ? youtubeMetadata.title.substring(0, 200) : 'N/A',
          youtubeDescription: youtubeMetadata ? youtubeMetadata.description.substring(0, 200) : 'N/A',
          youtubeChannel: youtubeMetadata ? youtubeMetadata.channelName : 'N/A',
          actualProvidersFromYouTube: youtubeMetadata ? youtubeMetadata.extractedProviders : [],
          match,
          matchReason
        });
        
      } catch (error) {
        console.error(`Error processing movie #${movie.index}: ${error.message}`);
        validationResults.push({
          movieNumber: movie.index,
          title: movie.title,
          displayedProviders: movie.displayedProviders,
          youtubeUrl: 'ERROR',
          youtubeTitle: 'N/A',
          youtubeDescription: 'N/A',
          youtubeChannel: 'N/A',
          actualProvidersFromYouTube: [],
          match: 'ERROR',
          matchReason: error.message
        });
      }
      
      // Small delay between movies
      await page.waitForTimeout(1000);
    }
    
    // Save results to file
    const fs = require('fs');
    const resultsPath = 'e:/findtorontoevents_antigravity.ca/provider-validation-results-26-50.json';
    fs.writeFileSync(resultsPath, JSON.stringify(validationResults, null, 2));
    console.log(`\n\nResults saved to: ${resultsPath}`);
    
    // Generate summary
    const totalTested = validationResults.length;
    const correctMatches = validationResults.filter(r => r.match === 'YES').length;
    const incorrectMatches = validationResults.filter(r => r.match === 'NO').length;
    const errors = validationResults.filter(r => r.match === 'ERROR').length;
    
    console.log(`\n=== VALIDATION SUMMARY ===`);
    console.log(`Movies Tested: ${totalTested}`);
    console.log(`Correct Tags: ${correctMatches}/${totalTested} (${((correctMatches/totalTested)*100).toFixed(1)}%)`);
    console.log(`Incorrect Tags: ${incorrectMatches}/${totalTested} (${((incorrectMatches/totalTested)*100).toFixed(1)}%)`);
    console.log(`Errors: ${errors}/${totalTested}`);
    
    if (incorrectMatches > 0) {
      console.log(`\n=== MISMATCHES FOUND ===`);
      validationResults.filter(r => r.match === 'NO').forEach(r => {
        console.log(`\nMovie #${r.movieNumber}: ${r.title}`);
        console.log(`  Displayed: ${r.displayedProviders.join(', ') || 'NONE'}`);
        console.log(`  YouTube: ${r.actualProvidersFromYouTube.join(', ') || 'NONE'}`);
        console.log(`  Reason: ${r.matchReason}`);
      });
    }
  });
  
  test('Quick validation - just extract visible data without YouTube verification', async ({ page }) => {
    await page.goto(BASE_URL, { waitUntil: 'networkidle', timeout: 60000 });
    await page.waitForTimeout(5000);
    
    // Scroll down to ensure movies #26-50 are loaded
    await page.evaluate(() => {
      window.scrollTo(0, 2000);
    });
    await page.waitForTimeout(2000);
    
    await page.evaluate(() => {
      window.scrollTo(0, 4000);
    });
    await page.waitForTimeout(2000);
    
    // Get all movie data
    const allMovies = await page.evaluate(() => {
      const cards = document.querySelectorAll('.movie-card');
      return Array.from(cards).map((card, index) => {
        const titleEl = card.querySelector('.movie-card-title, .title, h3, h4');
        const title = titleEl ? titleEl.textContent.trim() : 'Unknown';
        
        // Get displayed provider badges - try multiple selectors
        const providerSelectors = [
          '.provider-badge',
          '.streaming-badge', 
          '[class*="provider"]',
          '[class*="streaming"]',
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
        for (const selector of providerSelectors) {
          const elements = card.querySelectorAll(selector);
          elements.forEach(el => {
            const alt = el.getAttribute('alt');
            const title = el.getAttribute('title');
            const text = el.textContent;
            if (alt && (alt.includes('Netflix') || alt.includes('Prime') || alt.includes('Disney') || 
                       alt.includes('HBO') || alt.includes('Hulu') || alt.includes('Apple') ||
                       alt.includes('Paramount') || alt.includes('Peacock'))) {
              displayedProviders.push(alt);
            } else if (title && (title.includes('Netflix') || title.includes('Prime') || 
                                title.includes('Disney') || title.includes('HBO'))) {
              displayedProviders.push(title);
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
        
        // Get all links
        const allLinks = Array.from(card.querySelectorAll('a')).map(a => ({
          href: a.href,
          text: a.textContent.trim().substring(0, 50)
        })).filter(l => l.href);
        
        return {
          index: index + 1,
          title,
          displayedProviders: [...new Set(displayedProviders)],
          trailerUrl,
          allLinks,
          cardHTML: card.outerHTML.substring(0, 500)
        };
      });
    });
    
    // Get movies #26-50
    const movies26to50 = allMovies.slice(25, 50);
    
    console.log(`\n=== Movies #26-50 Data Extraction ===\n`);
    
    for (const movie of movies26to50) {
      console.log(`\nMovie #${movie.index}: "${movie.title}"`);
      console.log(`  Displayed Provider Tag: [${movie.displayedProviders.join(', ') || 'NONE'}]`);
      console.log(`  Trailer URL: ${movie.trailerUrl || 'NOT FOUND'}`);
      console.log(`  All Links: ${JSON.stringify(movie.allLinks)}`);
    }
    
    // Save quick results
    const fs = require('fs');
    const quickResultsPath = 'e:/findtorontoevents_antigravity.ca/provider-quick-results-26-50.json';
    fs.writeFileSync(quickResultsPath, JSON.stringify(movies26to50, null, 2));
    console.log(`\n\nQuick results saved to: ${quickResultsPath}`);
    
    // Count providers
    const withProviders = movies26to50.filter(m => m.displayedProviders.length > 0).length;
    const withoutProviders = movies26to50.filter(m => m.displayedProviders.length === 0).length;
    
    console.log(`\n=== Quick Summary ===`);
    console.log(`Movies with provider badges: ${withProviders}/25`);
    console.log(`Movies without provider badges: ${withoutProviders}/25`);
    
    // Take screenshot of the area
    await page.screenshot({ 
      path: 'e:/findtorontoevents_antigravity.ca/screenshots/movies-26-50-overview.png', 
      fullPage: true 
    });
  });
});
