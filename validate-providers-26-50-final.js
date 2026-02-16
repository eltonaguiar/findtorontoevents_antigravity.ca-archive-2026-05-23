/**
 * Provider Tag Validation Script #2 - Movies #26-50 (Final)
 * 
 * This script extracts movies #26-50 with their provider badges and validates against YouTube.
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

async function extractYouTubeProvider(context, youtubeUrl) {
  const ytPage = await context.newPage();
  try {
    await ytPage.goto(youtubeUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
    await ytPage.waitForTimeout(3000);
    
    const metadata = await ytPage.evaluate(() => {
      const result = {
        title: '',
        description: '',
        channelName: '',
        extractedProviders: []
      };
      
      // Get title
      const titleSelectors = [
        'h1 yt-formatted-string',
        'h1.title yt-formatted-string',
        'yt-formatted-string.ytd-watch-metadata'
      ];
      for (const sel of titleSelectors) {
        const el = document.querySelector(sel);
        if (el) { result.title = el.textContent.trim(); break; }
      }
      
      // Get description
      const descSelectors = [
        '#description-inline-expander yt-formatted-string',
        '#description yt-formatted-string'
      ];
      for (const sel of descSelectors) {
        const el = document.querySelector(sel);
        if (el) { result.description = el.textContent.trim().substring(0, 500); break; }
      }
      
      // Get channel
      const channelSelectors = [
        '#channel-name yt-formatted-string a',
        'ytd-channel-name yt-formatted-string a'
      ];
      for (const sel of channelSelectors) {
        const el = document.querySelector(sel);
        if (el) { result.channelName = el.textContent.trim(); break; }
      }
      
      // Extract providers from text
      const text = (result.title + ' ' + result.description + ' ' + result.channelName).toLowerCase();
      
      if (text.includes('netflix')) result.extractedProviders.push('Netflix');
      if (text.includes('prime video') || text.includes('amazon prime')) result.extractedProviders.push('Prime Video');
      if (text.includes('disney+') || text.includes('disney plus')) result.extractedProviders.push('Disney+');
      if (text.includes('hbo max')) result.extractedProviders.push('HBO Max');
      if (text.includes('hulu')) result.extractedProviders.push('Hulu');
      if (text.includes('apple tv+') || text.includes('apple tv plus')) result.extractedProviders.push('Apple TV+');
      if (text.includes('paramount+') || text.includes('paramount plus')) result.extractedProviders.push('Paramount+');
      if (text.includes('peacock')) result.extractedProviders.push('Peacock');
      
      return result;
    });
    
    await ytPage.close();
    return metadata;
  } catch (error) {
    await ytPage.close();
    return { title: '', description: '', channelName: '', extractedProviders: [], error: error.message };
  }
}

async function runValidation() {
  console.log('=== Provider Tag Validation #2 - Movies #26-50 ===\n');
  
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
  });
  const page = await context.newPage();
  
  try {
    // Load page
    console.log('Loading page...');
    await page.goto(BASE_URL, { waitUntil: 'networkidle', timeout: 60000 });
    await page.waitForTimeout(3000);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);
    
    // Extract all movie data with provider badges
    console.log('Extracting movie cards...\n');
    const allMovies = await page.evaluate(() => {
      const cards = document.querySelectorAll('[class*="card"]');
      const results = [];
      
      for (const card of cards) {
        const rect = card.getBoundingClientRect();
        if (rect.width < 80 || rect.height < 100) continue;
        
        // Get title
        let title = '';
        const titleSelectors = ['h3', 'h4', '.title', '[class*="title"]', 'img[alt]'];
        for (const sel of titleSelectors) {
          const el = card.querySelector(sel);
          if (el) {
            title = el.textContent.trim() || el.getAttribute('alt') || '';
            if (title) break;
          }
        }
        
        if (!title || title.length < 2) continue;
        
        // Get provider badges from images
        const providers = [];
        const images = card.querySelectorAll('img');
        for (const img of images) {
          const alt = img.getAttribute('alt') || '';
          const src = (img.getAttribute('src') || '').toLowerCase();
          const titleAttr = img.getAttribute('title') || '';
          
          const providerList = [
            { name: 'Netflix', keywords: ['netflix'] },
            { name: 'Prime Video', keywords: ['prime', 'amazon'] },
            { name: 'Disney+', keywords: ['disney'] },
            { name: 'HBO Max', keywords: ['hbo', 'max'] },
            { name: 'Hulu', keywords: ['hulu'] },
            { name: 'Apple TV+', keywords: ['apple'] },
            { name: 'Paramount+', keywords: ['paramount'] },
            { name: 'Peacock', keywords: ['peacock'] }
          ];
          
          for (const p of providerList) {
            for (const kw of p.keywords) {
              if (alt.toLowerCase().includes(kw) || src.includes(kw) || titleAttr.toLowerCase().includes(kw)) {
                if (!providers.includes(p.name)) providers.push(p.name);
                break;
              }
            }
          }
        }
        
        // Check text content for providers
        const text = card.textContent.toLowerCase();
        if (text.includes('netflix') && !providers.includes('Netflix')) providers.push('Netflix');
        if ((text.includes('prime video') || text.includes('amazon prime')) && !providers.includes('Prime Video')) providers.push('Prime Video');
        if ((text.includes('disney+') || text.includes('disney plus')) && !providers.includes('Disney+')) providers.push('Disney+');
        if (text.includes('hbo max') && !providers.includes('HBO Max')) providers.push('HBO Max');
        if (text.includes('hulu') && !providers.includes('Hulu')) providers.push('Hulu');
        if ((text.includes('apple tv+') || text.includes('apple tv plus')) && !providers.includes('Apple TV+')) providers.push('Apple TV+');
        if ((text.includes('paramount+') || text.includes('paramount plus')) && !providers.includes('Paramount+')) providers.push('Paramount+');
        if (text.includes('peacock') && !providers.includes('Peacock')) providers.push('Peacock');
        
        // Get trailer URL
        let trailerUrl = '';
        const links = card.querySelectorAll('a');
        for (const link of links) {
          const href = link.getAttribute('href') || '';
          if (href.includes('youtube') || href.includes('youtu.be')) {
            trailerUrl = href;
            break;
          }
        }
        
        // Get movie ID from data attributes if available
        const movieId = card.getAttribute('data-movie-id') || card.getAttribute('data-id') || '';
        
        results.push({
          title,
          providers,
          trailerUrl,
          movieId,
          className: card.className
        });
      }
      
      // Remove duplicates
      const seen = new Set();
      return results.filter(r => {
        if (seen.has(r.title)) return false;
        seen.add(r.title);
        return true;
      });
    });
    
    console.log(`Found ${allMovies.length} unique movies`);
    
    // Get movies #26-50
    const movies26to50 = allMovies.slice(25, 50);
    
    console.log(`\n=== Movies #26-50 (${movies26to50.length} movies) ===\n`);
    movies26to50.forEach((m, i) => {
      console.log(`#${26 + i}: "${m.title}" - Providers: [${m.providers.join(', ') || 'NONE'}]${m.trailerUrl ? ' - Has Trailer' : ''}`);
    });
    
    // Validate each movie
    console.log('\n=== Validating Provider Tags ===\n');
    const validationResults = [];
    
    for (let i = 0; i < movies26to50.length; i++) {
      const movie = movies26to50[i];
      const movieNum = 26 + i;
      
      console.log(`\n--- Movie #${movieNum}: "${movie.title}" ---`);
      console.log(`Displayed Provider Tag: [${movie.providers.join(', ') || 'NONE'}]`);
      
      // For movies without direct trailer URL, we need to construct search URL
      let youtubeUrl = movie.trailerUrl;
      
      if (!youtubeUrl) {
        // Try to construct a YouTube search URL for the trailer
        const searchQuery = encodeURIComponent(`${movie.title} trailer`);
        youtubeUrl = `https://www.youtube.com/results?search_query=${searchQuery}`;
        console.log(`YouTube Video URL: ${youtubeUrl} (search results - no direct link)`);
        console.log('Note: No direct trailer link found on card. Using search results.');
      } else {
        console.log(`YouTube Video URL: ${youtubeUrl}`);
      }
      
      // Extract YouTube metadata
      console.log('Extracting YouTube metadata...');
      const ytMetadata = await extractYouTubeProvider(context, youtubeUrl);
      
      console.log(`YouTube Description: ${ytMetadata.description.substring(0, 150)}...`);
      console.log(`YouTube Channel: ${ytMetadata.channelName}`);
      console.log(`Actual Provider from YouTube: [${ytMetadata.extractedProviders.join(', ') || 'NONE'}]`);
      
      // Compare
      let match = 'NO';
      let discrepancy = '';
      
      if (!movie.trailerUrl && ytMetadata.extractedProviders.length === 0) {
        match = 'UNKNOWN';
        discrepancy = 'No direct trailer URL on card; YouTube search did not confirm provider';
      } else if (movie.providers.length === 0 && ytMetadata.extractedProviders.length === 0) {
        match = 'YES';
        discrepancy = 'No providers indicated on either side';
      } else if (movie.providers.length === 0 && ytMetadata.extractedProviders.length > 0) {
        match = 'NO';
        discrepancy = `Missing provider badge: ${ytMetadata.extractedProviders.join(', ')}`;
      } else if (movie.providers.length > 0 && ytMetadata.extractedProviders.length === 0) {
        match = 'NO';
        discrepancy = `Provider badge shown but not confirmed by YouTube: ${movie.providers.join(', ')}`;
      } else {
        // Check for match
        const hasMatch = movie.providers.some(dp => 
          ytMetadata.extractedProviders.some(yp => 
            dp.toLowerCase().includes(yp.toLowerCase()) || 
            yp.toLowerCase().includes(dp.toLowerCase())
          )
        );
        
        if (hasMatch) {
          match = 'YES';
          discrepancy = 'Provider information matches';
        } else {
          match = 'NO';
          discrepancy = `Mismatch: Displayed [${movie.providers.join(', ')}] vs YouTube [${ytMetadata.extractedProviders.join(', ')}]`;
        }
      }
      
      console.log(`MATCH: [${match}]`);
      if (match === 'NO') console.log(`Discrepancy: ${discrepancy}`);
      
      validationResults.push({
        movieNumber: movieNum,
        title: movie.title,
        displayedProviderTag: movie.providers.join(', ') || 'NONE',
        youtubeVideoUrl: movie.trailerUrl || youtubeUrl,
        youtubeDescription: ytMetadata.description.substring(0, 200),
        youtubeChannel: ytMetadata.channelName,
        actualProviderFromYouTube: ytMetadata.extractedProviders.join(', ') || 'NONE',
        match,
        discrepancyExplanation: discrepancy
      });
      
      await page.waitForTimeout(500);
    }
    
    // Generate final report
    generateReport(validationResults);
    
  } catch (error) {
    console.error(`Error: ${error.message}`);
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
  
  const correct = results.filter(r => r.match === 'YES').length;
  const incorrect = results.filter(r => r.match === 'NO').length;
  const unknown = results.filter(r => r.match === 'UNKNOWN').length;
  
  console.log(`Correct Tags: ${correct}/${results.length} (${((correct/results.length)*100).toFixed(1)}%)`);
  console.log(`Incorrect Tags: ${incorrect}/${results.length} (${((incorrect/results.length)*100).toFixed(1)}%)`);
  console.log(`Unknown/Unable to Verify: ${unknown}/${results.length} (${((unknown/results.length)*100).toFixed(1)}%)`);
  
  // Detailed results
  console.log('\n' + '-'.repeat(80));
  console.log('DETAILED RESULTS:');
  console.log('-'.repeat(80));
  
  results.forEach(r => {
    console.log(`\nMovie #${r.movieNumber}: "${r.title}"`);
    console.log(`  Displayed Provider Tag: [${r.displayedProviderTag}]`);
    console.log(`  YouTube Video URL: ${r.youtubeVideoUrl}`);
    console.log(`  YouTube Description: ${r.youtubeDescription.substring(0, 100)}...`);
    console.log(`  YouTube Channel: ${r.youtubeChannel}`);
    console.log(`  Actual Provider from YouTube: [${r.actualProviderFromYouTube}]`);
    console.log(`  MATCH: [${r.match}]`);
    if (r.match !== 'YES') {
      console.log(`  Note: ${r.discrepancyExplanation}`);
    }
  });
  
  // Mismatches
  if (incorrect > 0) {
    console.log('\n' + '='.repeat(80));
    console.log('MISMATCHES FOUND:');
    console.log('='.repeat(80));
    results.filter(r => r.match === 'NO').forEach(r => {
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
  if (incorrect === 0 && unknown === 0) {
    console.log('  All provider tags validated successfully!');
  } else {
    if (incorrect > 0) console.log(`  ${incorrect} movies have incorrect provider tags`);
    if (unknown > 0) console.log(`  ${unknown} movies could not be fully verified`);
  }
  
  console.log('\nRecommendations:');
  if (incorrect > 0) {
    const toFix = results.filter(r => r.match === 'NO');
    console.log(`  - Review and correct ${incorrect} mismatched provider tags`);
    toFix.forEach(r => {
      console.log(`    * #${r.movieNumber}: ${r.title} - ${r.discrepancyExplanation}`);
    });
  }
  if (unknown > 0) {
    console.log(`  - Consider adding direct trailer links to ${unknown} movies for better verification`);
  }
  
  // Save JSON report
  const reportPath = 'e:/findtorontoevents_antigravity.ca/provider-validation-report-26-50.json';
  fs.writeFileSync(reportPath, JSON.stringify({
    reportDate: new Date().toISOString(),
    summary: {
      totalTested: results.length,
      correct,
      incorrect,
      unknown,
      accuracy: `${((correct/results.length)*100).toFixed(1)}%`
    },
    providerDistribution: providerCounts,
    results
  }, null, 2));
  
  console.log(`\n\nFull report saved to: ${reportPath}`);
  console.log('='.repeat(80));
}

runValidation().catch(console.error);
