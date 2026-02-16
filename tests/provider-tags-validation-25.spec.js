/**
 * QA Test: Customer Test - Provider Tags Validation #1
 * Tests first 25 movies from movieshows3 to validate streaming provider tags
 * 
 * This test acts as a customer and verifies streaming provider tags match
 * actual YouTube video metadata.
 * 
 * Run with: npx playwright test tests/provider-tags-validation-25.spec.js --headed
 */

const { test, expect } = require('@playwright/test');
const fs = require('fs');
const path = require('path');

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';
const REPORT_FILE = 'e:/findtorontoevents_antigravity.ca/provider_validation_report_25.json';
const SCREENSHOTS_DIR = 'e:/findtorontoevents_antigravity.ca/screenshots/provider-validation';

// Ensure screenshots directory exists
if (!fs.existsSync(SCREENSHOTS_DIR)) {
    fs.mkdirSync(SCREENSHOTS_DIR, { recursive: true });
}

// Known provider patterns to look for on YouTube
const PROVIDER_PATTERNS = {
    'Netflix': ['netflix', 'netflix.com', '@netflix'],
    'Prime Video': ['prime video', 'amazon prime', 'primevideo.com', '@primevideo'],
    'Amazon Prime Video': ['prime video', 'amazon prime', 'primevideo.com', '@primevideo'],
    'Disney+': ['disney+', 'disney plus', 'disneyplus.com', '@disneyplus'],
    'Disney Plus': ['disney+', 'disney plus', 'disneyplus.com', '@disneyplus'],
    'Max': ['hbo max', 'max', 'hbomax.com', '@streamonmax'],
    'HBO Max': ['hbo max', 'max', 'hbomax.com', '@streamonmax'],
    'Hulu': ['hulu', 'hulu.com', '@hulu'],
    'Apple TV+': ['apple tv+', 'apple tv plus', 'tv.apple.com', '@appletv'],
    'Paramount+': ['paramount+', 'paramount plus', 'paramountplus.com', '@paramountplus'],
    'Peacock': ['peacock', 'peacocktv.com', '@peacock'],
    'YouTube': ['youtube', 'youtube.com', '@youtube'],
    'Tubi': ['tubi', 'tubitv.com', '@tubi'],
    'Crave': ['crave', 'crave.ca', '@cravetv'],
    'Starz': ['starz', 'starz.com', '@starz']
};

/**
 * Extract provider from YouTube video page
 */
async function extractYouTubeProvider(page, youtubeUrl) {
    const result = {
        url: youtubeUrl,
        channel: null,
        description: '',
        title: '',
        detectedProviders: [],
        extractedProvider: null
    };

    try {
        // Open YouTube video in new tab
        const youtubePage = await page.context().newPage();
        await youtubePage.goto(youtubeUrl, { waitUntil: 'domcontentloaded', timeout: 30000 });
        await youtubePage.waitForTimeout(3000);

        // Extract channel name
        const channelSelectors = [
            'ytd-channel-name a',
            '#channel-name a',
            '[class*="channel"] a',
            '#owner-name a',
            'a.yt-formatted-string[href^="/@"]'
        ];

        for (const selector of channelSelectors) {
            const channelEl = await youtubePage.$(selector);
            if (channelEl) {
                result.channel = await channelEl.textContent();
                if (result.channel) break;
            }
        }

        // Extract video title
        const titleSelectors = [
            'h1.title',
            'h1.ytd-watch-metadata',
            '#title h1',
            'yt-formatted-string.ytd-watch-metadata'
        ];

        for (const selector of titleSelectors) {
            const titleEl = await youtubePage.$(selector);
            if (titleEl) {
                result.title = await titleEl.textContent();
                if (result.title) break;
            }
        }

        // Extract description
        const descSelectors = [
            '#description-inline-expander',
            '#description',
            'ytd-expander.ytd-video-secondary-info-renderer',
            '[class*="description"]'
        ];

        for (const selector of descSelectors) {
            const descEl = await youtubePage.$(selector);
            if (descEl) {
                result.description = await descEl.textContent() || '';
                if (result.description) break;
            }
        }

        // Detect providers from all collected data
        const combinedText = `${result.title} ${result.channel} ${result.description}`.toLowerCase();
        
        for (const [provider, patterns] of Object.entries(PROVIDER_PATTERNS)) {
            for (const pattern of patterns) {
                if (combinedText.includes(pattern.toLowerCase())) {
                    if (!result.detectedProviders.includes(provider)) {
                        result.detectedProviders.push(provider);
                    }
                    break;
                }
            }
        }

        // Extract the most likely provider
        if (result.detectedProviders.length > 0) {
            result.extractedProvider = result.detectedProviders[0];
        }

        await youtubePage.close();
    } catch (error) {
        console.log(`  Error extracting YouTube data: ${error.message}`);
        result.error = error.message;
    }

    return result;
}

/**
 * Normalize provider name for comparison
 */
function normalizeProvider(provider) {
    if (!provider) return null;
    const normalized = provider.toLowerCase().trim();
    
    // Map variations to standard names
    const mappings = {
        'netflix': 'Netflix',
        'prime video': 'Prime Video',
        'amazon prime video': 'Prime Video',
        'amazon prime': 'Prime Video',
        'disney+': 'Disney+',
        'disney plus': 'Disney+',
        'max': 'Max',
        'hbo max': 'Max',
        'hulu': 'Hulu',
        'apple tv+': 'Apple TV+',
        'apple tv plus': 'Apple TV+',
        'paramount+': 'Paramount+',
        'paramount plus': 'Paramount+',
        'peacock': 'Peacock',
        'tubi': 'Tubi',
        'crave': 'Crave',
        'starz': 'Starz'
    };
    
    return mappings[normalized] || provider;
}

/**
 * Check if providers match (handles variations)
 */
function providersMatch(displayed, extracted) {
    if (!displayed || !extracted) return false;
    
    const normDisplayed = normalizeProvider(displayed);
    const normExtracted = normalizeProvider(extracted);
    
    return normDisplayed === normExtracted;
}

test.describe('QA: Provider Tags Validation - First 25 Movies', () => {
    
    test('validate first 25 movies provider tags', async ({ page, context }) => {
        const results = {
            testDate: new Date().toISOString(),
            moviesTested: 0,
            correct: 0,
            mismatches: 0,
            errors: 0,
            movies: [],
            summary: {
                byProvider: {},
                accuracyRate: 0
            }
        };

        console.log('\n' + '='.repeat(80));
        console.log('PROVIDER TAG VALIDATION REPORT #1');
        console.log('Testing first 25 movies from movieshows3');
        console.log('='.repeat(80) + '\n');

        // Navigate to movieshows3
        await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(8000);

        // Click "Browse" to open the grid view
        const browseBtn = await page.$('text=Browse');
        if (browseBtn) {
            await browseBtn.click();
            await page.waitForTimeout(3000);
        }

        // Get first 25 movie cards
        const movieCards = await page.$$eval('.movie-card', cards => {
            return cards.slice(0, 25).map((card, index) => {
                const titleEl = card.querySelector('.movie-card-title');
                const title = titleEl ? titleEl.textContent.trim() : 'Unknown';
                
                // Get provider badges
                const badges = card.querySelectorAll('.provider-badge');
                const providers = Array.from(badges).map(b => ({
                    name: b.getAttribute('alt') || b.getAttribute('title') || '',
                    src: b.getAttribute('src') || ''
                }));
                
                // Try to find trailer link
                let trailerUrl = null;
                const clickHandler = card.getAttribute('onclick') || '';
                const youtubeMatch = clickHandler.match(/youtube\.com\/embed\/([a-zA-Z0-9_-]+)/);
                if (youtubeMatch) {
                    trailerUrl = `https://www.youtube.com/watch?v=${youtubeMatch[1]}`;
                }
                
                return {
                    index: index + 1,
                    title,
                    displayedProviders: providers,
                    trailerUrl
                };
            });
        });

        console.log(`Found ${movieCards.length} movie cards to test\n`);

        // Test each movie
        for (const movie of movieCards) {
            console.log(`Movie #${movie.index}: "${movie.title}"`);
            
            const movieResult = {
                index: movie.index,
                title: movie.title,
                displayedProviderTag: movie.displayedProviders.length > 0 ? movie.displayedProviders[0].name : 'NONE',
                youtubeUrl: movie.trailerUrl,
                youtubeData: null,
                actualProvider: null,
                match: false,
                discrepancy: null
            };

            // Take screenshot of the card
            try {
                const cardLocator = page.locator('.movie-card').nth(movie.index - 1);
                await cardLocator.screenshot({ 
                    path: path.join(SCREENSHOTS_DIR, `movie-${movie.index}-${movie.title.replace(/[^a-z0-9]/gi, '_')}.png`)
                });
            } catch (e) {
                // Screenshot optional
            }

            // If we have a trailer URL, extract YouTube data
            if (movie.trailerUrl) {
                movieResult.youtubeData = await extractYouTubeProvider(page, movie.trailerUrl);
                movieResult.actualProvider = movieResult.youtubeData.extractedProvider;
                
                console.log(`  Displayed Tag: ${movieResult.displayedProviderTag}`);
                console.log(`  YouTube Channel: ${movieResult.youtubeData.channel || 'N/A'}`);
                console.log(`  Detected Providers: ${movieResult.youtubeData.detectedProviders.join(', ') || 'None'}`);
                console.log(`  Extracted Provider: ${movieResult.actualProvider || 'Unknown'}`);
            } else {
                console.log(`  No trailer URL found`);
                movieResult.discrepancy = 'No trailer URL available';
            }

            // Check for match
            if (movie.displayedProviders.length === 0 && !movieResult.actualProvider) {
                movieResult.match = true; // Both have no provider info
                movieResult.status = 'NO_DATA';
                console.log(`  Status: NO PROVIDER DATA`);
            } else if (movie.displayedProviders.length === 0 && movieResult.actualProvider) {
                movieResult.match = false;
                movieResult.status = 'MISMATCH';
                movieResult.discrepancy = `Missing provider tag - YouTube shows ${movieResult.actualProvider}`;
                console.log(`  Status: MISMATCH - Missing tag`);
                results.mismatches++;
            } else if (movie.displayedProviders.length > 0 && !movieResult.actualProvider) {
                movieResult.match = false;
                movieResult.status = 'UNCERTAIN';
                movieResult.discrepancy = 'Could not extract provider from YouTube';
                console.log(`  Status: UNCERTAIN - Cannot verify`);
                results.errors++;
            } else {
                // Both have data - compare
                const displayedProvider = movie.displayedProviders[0].name;
                if (providersMatch(displayedProvider, movieResult.actualProvider)) {
                    movieResult.match = true;
                    movieResult.status = 'CORRECT';
                    console.log(`  Status: ✓ CORRECT`);
                    results.correct++;
                } else {
                    movieResult.match = false;
                    movieResult.status = 'MISMATCH';
                    movieResult.discrepancy = `Tag shows "${displayedProvider}" but YouTube indicates "${movieResult.actualProvider}"`;
                    console.log(`  Status: ✗ MISMATCH`);
                    results.mismatches++;
                }
            }

            results.movies.push(movieResult);
            results.moviesTested++;
            console.log('');
        }

        // Calculate statistics
        const validComparisons = results.movies.filter(m => m.status === 'CORRECT' || m.status === 'MISMATCH').length;
        results.summary.accuracyRate = validComparisons > 0 
            ? Math.round((results.correct / validComparisons) * 100) 
            : 0;

        // Group by provider
        for (const movie of results.movies) {
            const provider = movie.displayedProviderTag || 'NONE';
            if (!results.summary.byProvider[provider]) {
                results.summary.byProvider[provider] = { count: 0, correct: 0, mismatches: 0 };
            }
            results.summary.byProvider[provider].count++;
            if (movie.status === 'CORRECT') {
                results.summary.byProvider[provider].correct++;
            } else if (movie.status === 'MISMATCH') {
                results.summary.byProvider[provider].mismatches++;
            }
        }

        // Save report
        fs.writeFileSync(REPORT_FILE, JSON.stringify(results, null, 2));

        // Print summary
        console.log('\n' + '='.repeat(80));
        console.log('VALIDATION SUMMARY');
        console.log('='.repeat(80));
        console.log(`Movies Tested: ${results.moviesTested}`);
        console.log(`Correct Tags: ${results.correct}/${validComparisons} (${results.summary.accuracyRate}%)`);
        console.log(`Mismatches: ${results.mismatches}`);
        console.log(`Errors/Uncertain: ${results.errors}`);
        console.log('\nBy Provider:');
        for (const [provider, stats] of Object.entries(results.summary.byProvider)) {
            const accuracy = stats.count > 0 ? Math.round((stats.correct / stats.count) * 100) : 0;
            console.log(`  ${provider}: ${stats.correct}/${stats.count} (${accuracy}%)`);
        }
        console.log('\n' + '='.repeat(80));

        // List all mismatches
        if (results.mismatches > 0) {
            console.log('\nMISMATCHES FOUND:');
            console.log('-'.repeat(80));
            for (const movie of results.movies.filter(m => m.status === 'MISMATCH')) {
                console.log(`\n#${movie.index}: "${movie.title}"`);
                console.log(`  Tag: ${movie.displayedProviderTag}`);
                console.log(`  YouTube: ${movie.actualProvider}`);
                console.log(`  Issue: ${movie.discrepancy}`);
            }
        }

        console.log(`\nFull report saved to: ${REPORT_FILE}`);
        console.log('='.repeat(80) + '\n');

        // Assertions for test framework
        expect(results.moviesTested).toBeGreaterThan(0);
        
        // Log results but don't fail the test - this is a data validation test
        console.log(`\nTest complete. Review ${REPORT_FILE} for detailed results.`);
    });

    test('quick validation - check provider badge structure', async ({ page }) => {
        await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
        await page.waitForTimeout(5000);

        // Open browse view
        const browseBtn = await page.$('text=Browse');
        if (browseBtn) {
            await browseBtn.click();
            await page.waitForTimeout(3000);
        }

        // Check for provider badges on first page
        const badgeInfo = await page.$$eval('.provider-badge', badges => {
            return badges.slice(0, 25).map((badge, index) => ({
                index,
                alt: badge.getAttribute('alt'),
                title: badge.getAttribute('title'),
                src: badge.getAttribute('src'),
                width: badge.offsetWidth,
                height: badge.offsetHeight,
                visible: badge.offsetParent !== null
            }));
        });

        console.log(`\nFound ${badgeInfo.length} provider badges`);
        console.log('\nFirst 10 badges:');
        badgeInfo.slice(0, 10).forEach(b => {
            console.log(`  ${b.index + 1}. ${b.alt || b.title || 'unnamed'} (${b.width}x${b.height}) ${b.visible ? 'visible' : 'hidden'}`);
        });

        expect(badgeInfo.length).toBeGreaterThan(0);
    });
});
