/**
 * Provider Tag Validation Script #2 - Movies #26-50 (Simple Version)
 * 
 * This script scrolls down the page and extracts movie data without clicking.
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
    
    // Press Escape to close any modals
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);
    
    // Scroll down multiple times to load more content
    console.log('\nScrolling to load more movies...');
    for (let i = 0; i < 10; i++) {
      await page.evaluate(() => window.scrollBy(0, 800));
      await page.waitForTimeout(1000);
    }
    
    // Take screenshot
    await page.screenshot({ 
      path: path.join(SCREENSHOTS_DIR, 'movieshows3-scrolled.png'), 
      fullPage: true 
    });
    console.log('Screenshot saved');
    
    // Extract all visible movie data
    console.log('\nExtracting movie data...');
    const movieData = await page.evaluate(() => {
      const results = [];
      
      // Look for all elements that might contain movie information
      const allElements = document.body.querySelectorAll('*');
      
      for (const el of allElements) {
        // Skip if too small or too large
        const rect = el.getBoundingClientRect();
        if (rect.width < 100 || rect.height < 150 || rect.width > 500 || rect.height > 700) continue;
        
        // Look for title
        const titleSelectors = ['h3', 'h4', '.title', '[class*="title"]', '.movie-title'];
        let title = '';
        for (const sel of titleSelectors) {
          const titleEl = el.querySelector(sel);
          if (titleEl) {
            title = titleEl.textContent.trim();
            if (title && title.length > 1 && title.length < 100) break;
          }
        }
        
        // Also check direct text content if no title element found
        if (!title) {
          const directText = Array.from(el.childNodes)
            .filter(n => n.nodeType === 3)
            .map(n => n.textContent.trim())
            .join(' ');
          if (directText && directText.length > 1 && directText.length < 100) {
            title = directText;
          }
        }
        
        if (!title || title.length < 2) continue;
        
        // Look for provider badges
        const providers = [];
        const images = el.querySelectorAll('img');
        images.forEach(img => {
          const alt = img.getAttribute('alt') || '';
          const src = (img.getAttribute('src') || '').toLowerCase();
          const titleAttr = img.getAttribute('title') || '';
          
          if (alt.includes('Netflix') || src.includes('netflix') || titleAttr.includes('Netflix')) providers.push('Netflix');
          if (alt.includes('Prime') || src.includes('prime') || titleAttr.includes('Prime')) providers.push('Prime Video');
          if (alt.includes('Disney') || src.includes('disney') || titleAttr.includes('Disney')) providers.push('Disney+');
          if (alt.includes('HBO') || src.includes('hbo') || titleAttr.includes('HBO')) providers.push('HBO Max');
          if (alt.includes('Hulu') || src.includes('hulu') || titleAttr.includes('Hulu')) providers.push('Hulu');
          if (alt.includes('Apple') || src.includes('apple') || titleAttr.includes('Apple')) providers.push('Apple TV+');
          if (alt.includes('Paramount') || src.includes('paramount') || titleAttr.includes('Paramount')) providers.push('Paramount+');
          if (alt.includes('Peacock') || src.includes('peacock') || titleAttr.includes('Peacock')) providers.push('Peacock');
        });
        
        // Check text content for providers
        const text = el.textContent.toLowerCase();
        if (text.includes('netflix')) providers.push('Netflix');
        if (text.includes('prime video') || text.includes('amazon prime')) providers.push('Prime Video');
        if (text.includes('disney+') || text.includes('disney plus')) providers.push('Disney+');
        if (text.includes('hbo max') || (text.includes('hbo') && !text.includes('show'))) providers.push('HBO Max');
        if (text.includes('hulu')) providers.push('Hulu');
        if (text.includes('apple tv+') || text.includes('apple tv plus')) providers.push('Apple TV+');
        if (text.includes('paramount+') || text.includes('paramount plus')) providers.push('Paramount+');
        if (text.includes('peacock')) providers.push('Peacock');
        
        // Look for trailer/youtube links
        let trailerUrl = '';
        const links = el.querySelectorAll('a');
        for (const link of links) {
          const href = link.getAttribute('href') || '';
          if (href.includes('youtube') || href.includes('youtu.be')) {
            trailerUrl = href;
            break;
          }
        }
        
        // Get image src if available
        const img = el.querySelector('img');
        const imageSrc = img ? img.getAttribute('src') : '';
        
        results.push({
          title,
          providers: [...new Set(providers)],
          trailerUrl,
          hasImage: !!img,
          imageSrc: imageSrc ? imageSrc.substring(0, 100) : ''
        });
      }
      
      // Remove duplicates by title
      const seen = new Set();
      return results.filter(r => {
        if (seen.has(r.title)) return false;
        seen.add(r.title);
        return true;
      });
    });
    
    console.log(`\nFound ${movieData.length} unique movies`);
    
    // Show first 60 movies found
    console.log('\n=== Movies Found ===');
    movieData.slice(0, 60).forEach((m, i) => {
      console.log(`${i + 1}. "${m.title}" - Providers: [${m.providers.join(', ') || 'NONE'}]${m.trailerUrl ? ' - Has Trailer' : ''}`);
    });
    
    // Get movies #26-50
    const movies26to50 = movieData.slice(25, 50);
    
    if (movies26to50.length === 0) {
      console.log('\nERROR: Could not find enough movies for range #26-50');
      await browser.close();
      return;
    }
    
    console.log(`\n=== Movies #26-50 (${movies26to50.length} movies) ===`);
    movies26to50.forEach((m, i) => {
      console.log(`#${26 + i}: "${m.title}" - Providers: [${m.providers.join(', ') || 'NONE'}]`);
    });
    
    // Now validate each movie's YouTube trailer
    console.log('\n=== Validating YouTube Trailers ===\n');
    const validationResults = [];
    
    for (let i = 0; i < movies26to50.length; i++) {
      const movie = movies26to50[i];
      const movieNum = 26 + i;
      
      console.log(`\n--- Movie #${movieNum}: "${movie.title}" ---`);
      console.log(`Displayed Provider Tag: [${movie.providers.join(', ') || 'NONE'}]`);
      
      let youtubeUrl = movie.trailerUrl;
      let youtubeMetadata = null;
      
      // If no trailer URL found, try to construct from title
      if (!youtubeUrl) {
        console.log('YouTube Video URL: NOT FOUND (no direct link on card)');
        console.log('YouTube Description: N/A');
        console.log('YouTube Channel: N/A');
        console.log('Actual Provider from YouTube: [N/A - Cannot verify without trailer URL]');
        
        validationResults.push({
          movieNumber: movieNum,
          title: movie.title,
          displayedProviderTag: movie.providers.join(', ') || 'NONE',
          youtubeVideoUrl: 'NOT FOUND',
          youtubeDescription: 'N/A',
          youtubeChannel: 'N/A',
          actualProviderFromYouTube: 'N/A',
          match: 'UNKNOWN',
          discrepancyExplanation: 'No YouTube trailer URL found on the movie card - cannot verify provider'
        });
        continue;
      }
      
      console.log(`YouTube Video URL: ${youtubeUrl}`);
      
      // Open YouTube in new tab and extract metadata
      try {
        const ytPage = await context.newPage();
        await ytPage.goto(youtubeUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
        await ytPage.waitForTimeout(3000);
        
        youtubeMetadata = await ytPage.evaluate(() => {
          const result = {
            title: '',
            description: '',
            channelName: '',
            extractedProviders: []
          };
          
          // Get title
          const titleEl = document.querySelector('h1 yt-formatted-string, h1.title yt-formatted-string, yt-formatted-string.ytd-watch-metadata');
          if (titleEl) result.title = titleEl.textContent.trim();
          
          // Get description
          const descEl = document.querySelector('#description-inline-expander yt-formatted-string, #description yt-formatted-string');
          if (descEl) result.description = descEl.textContent.trim().substring(0, 500);
          
          // Get channel
          const channelEl = document.querySelector('#channel-name yt-formatted-string a, ytd-channel-name yt-formatted-string a');
          if (channelEl) result.channelName = channelEl.textContent.trim();
          
          // Extract providers
          const text = (result.title + ' ' + result.description + ' ' + result.channelName).toLowerCase();
          
          if (text.includes('netflix')) result.extractedProviders.push('Netflix');
          if (text.includes('prime video') || text.includes('amazon prime')) result.extractedProviders.push('Prime Video');
          if (text.includes('disney+') || text.includes('disney plus')) result.extractedProviders.push('Disney+');
          if (text.includes('hbo max') || (text.includes('hbo') && !text.includes('show'))) result.extractedProviders.push('HBO Max');
          if (text.includes('hulu')) result.extractedProviders.push('Hulu');
          if (text.includes('apple tv+') || text.includes('apple tv plus')) result.extractedProviders.push('Apple TV+');
          if (text.includes('paramount+') || text.includes('paramount plus')) result.extractedProviders.push('Paramount+');
          if (text.includes('peacock')) result.extractedProviders.push('Peacock');
          
          return result;
        });
        
        await ytPage.close();
        
        console.log(`YouTube Description: ${youtubeMetadata.description.substring(0, 200)}...`);
        console.log(`YouTube Channel: ${youtubeMetadata.channelName}`);
        console.log(`Actual Provider from YouTube: [${youtubeMetadata.extractedProviders.join(', ') || 'NONE'}]`);
        
        // Compare providers
        let match = 'NO';
        let discrepancyReason = '';
        
        if (movie.providers.length === 0 && youtubeMetadata.extractedProviders.length === 0) {
          match = 'YES';
          discrepancyReason = 'No providers on either side';
        } else if (movie.providers.length === 0 && youtubeMetadata.extractedProviders.length > 0) {
          match = 'NO';
          discrepancyReason = `Missing provider badge: ${youtubeMetadata.extractedProviders.join(', ')}`;
        } else if (movie.providers.length > 0 && youtubeMetadata.extractedProviders.length === 0) {
          match = 'NO';
          discrepancyReason = `Provider badge shown but not confirmed: ${movie.providers.join(', ')}`;
        } else {
          // Check for any match
          const hasMatch = movie.providers.some(dp => 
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
            discrepancyReason = `Mismatch: Displayed [${movie.providers.join(', ')}] vs YouTube [${youtubeMetadata.extractedProviders.join(', ')}]`;
          }
        }
        
        console.log(`MATCH: [${match}]`);
        if (match === 'NO') console.log(`Discrepancy: ${discrepancyReason}`);
        
        validationResults.push({
          movieNumber: movieNum,
          title: movie.title,
          displayedProviderTag: movie.providers.join(', ') || 'NONE',
          youtubeVideoUrl: youtubeUrl,
          youtubeDescription: youtubeMetadata.description.substring(0, 200),
          youtubeChannel: youtubeMetadata.channelName,
          actualProviderFromYouTube: youtubeMetadata.extractedProviders.join(', ') || 'NONE',
          match,
          discrepancyExplanation: discrepancyReason
        });
        
      } catch (error) {
        console.log(`Error accessing YouTube: ${error.message}`);
        validationResults.push({
          movieNumber: movieNum,
          title: movie.title,
          displayedProviderTag: movie.providers.join(', ') || 'NONE',
          youtubeVideoUrl: youtubeUrl,
          youtubeDescription: 'ERROR',
          youtubeChannel: 'ERROR',
          actualProviderFromYouTube: 'ERROR',
          match: 'ERROR',
          discrepancyExplanation: `Error: ${error.message}`
        });
      }
      
      // Small delay between movies
      await page.waitForTimeout(500);
    }
    
    // Generate final report
    generateReport(validationResults);
    
  } catch (error) {
    console.error(`Fatal error: ${error.message}`);
    console.error(error.stack);
  } finally {
    await browser.close();
  }
}

function generateReport(results) {
  console.log('\n\n' + '='.repeat(80));
  console.log('PROVIDER TAG VALIDATION REPORT #2');
  console.log('='.repeat(80));
  console.log(`\nMovies Tested: ${results.length} (movies #26-50)`);
  
  const correctCount = results.filter(r => r.match === 'YES').length;
  const incorrectCount = results.filter(r => r.match === 'NO').length;
  const unknownCount = results.filter(r => r.match === 'UNKNOWN').length;
  const errorCount = results.filter(r => r.match === 'ERROR').length;
  
  const totalChecked = results.length;
  console.log(`Correct Tags: ${correctCount}/${totalChecked} (${((correctCount/totalChecked)*100).toFixed(1)}%)`);
  console.log(`Incorrect Tags: ${incorrectCount}/${totalChecked} (${((incorrectCount/totalChecked)*100).toFixed(1)}%)`);
  console.log(`Unknown/Unable to Verify: ${unknownCount}/${totalChecked} (${((unknownCount/totalChecked)*100).toFixed(1)}%)`);
  console.log(`Errors: ${errorCount}/${totalChecked} (${((errorCount/totalChecked)*100).toFixed(1)}%)`);
  
  // Detailed results
  console.log('\n' + '-'.repeat(80));
  console.log('DETAILED RESULTS:');
  console.log('-'.repeat(80));
  
  results.forEach(r => {
    console.log(`\nMovie #${r.movieNumber}: "${r.title}"`);
    console.log(`  Displayed Provider Tag: [${r.displayedProviderTag}]`);
    console.log(`  YouTube Video URL: ${r.youtubeVideoUrl}`);
    console.log(`  YouTube Description: ${r.youtubeDescription.substring(0, 100)}${r.youtubeDescription.length > 100 ? '...' : ''}`);
    console.log(`  YouTube Channel: ${r.youtubeChannel}`);
    console.log(`  Actual Provider from YouTube: [${r.actualProviderFromYouTube}]`);
    console.log(`  MATCH: [${r.match}]`);
    if (r.match === 'NO' || r.match === 'ERROR' || r.match === 'UNKNOWN') {
      console.log(`  Note: ${r.discrepancyExplanation}`);
    }
  });
  
  // Mismatches
  const mismatches = results.filter(r => r.match === 'NO');
  if (mismatches.length > 0) {
    console.log('\n' + '='.repeat(80));
    console.log('MISMATCHES FOUND:');
    console.log('='.repeat(80));
    mismatches.forEach(r => {
      console.log(`\n  Movie #${r.movieNumber}: "${r.title}"`);
      console.log(`    Displayed: [${r.displayedProviderTag}]`);
      console.log(`    YouTube:   [${r.actualProviderFromYouTube}]`);
      console.log(`    Issue:     ${r.discrepancyExplanation}`);
    });
  }
  
  // Summary
  console.log('\n' + '='.repeat(80));
  console.log('SUMMARY:');
  console.log('='.repeat(80));
  
  // Provider distribution
  const providerCounts = {};
  results.forEach(r => {
    if (r.displayedProviderTag !== 'NONE') {
      r.displayedProviderTag.split(', ').forEach(p => {
        providerCounts[p] = (providerCounts[p] || 0) + 1;
      });
    }
  });
  
  console.log('\nProvider Badge Distribution in Movies #26-50:');
  if (Object.keys(providerCounts).length === 0) {
    console.log('  No provider badges found');
  } else {
    Object.entries(providerCounts)
      .sort((a, b) => b[1] - a[1])
      .forEach(([provider, count]) => {
        console.log(`  ${provider}: ${count} movies`);
      });
  }
  
  console.log('\nAnalysis:');
  if (incorrectCount === 0 && unknownCount === 0 && errorCount === 0) {
    console.log('  All provider tags validated successfully!');
  } else {
    console.log(`  ${incorrectCount} movies have incorrect provider tags`);
    console.log(`  ${unknownCount} movies could not be verified (no trailer URL)`);
    console.log(`  ${errorCount} movies had errors during validation`);
  }
  
  console.log('\nRecommended Actions:');
  if (incorrectCount > 0) {
    const toFix = results.filter(r => r.match === 'NO');
    console.log(`  - Review and correct ${incorrectCount} mismatched provider tags`);
    toFix.forEach(r => {
      console.log(`    * Movie #${r.movieNumber}: ${r.title} - ${r.discrepancyExplanation}`);
    });
  }
  if (unknownCount > 0) {
    console.log(`  - Add trailer URLs for ${unknownCount} movies to enable provider verification`);
  }
  
  // Save to JSON
  const reportPath = 'e:/findtorontoevents_antigravity.ca/provider-validation-report-26-50.json';
  fs.writeFileSync(reportPath, JSON.stringify({
    reportDate: new Date().toISOString(),
    summary: {
      totalTested: results.length,
      correct: correctCount,
      incorrect: incorrectCount,
      unknown: unknownCount,
      errors: errorCount,
      accuracy: `${((correctCount/results.length)*100).toFixed(1)}%`
    },
    providerDistribution: providerCounts,
    results: results
  }, null, 2));
  
  console.log(`\n\nFull report saved to: ${reportPath}`);
  console.log('='.repeat(80));
}

runValidation().catch(console.error);
