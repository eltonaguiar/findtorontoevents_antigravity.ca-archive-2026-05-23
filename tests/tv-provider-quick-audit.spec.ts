/**
 * TV Series Provider Quick Audit
 * Fast validation without YouTube checks
 */

const { test, expect } = require('@playwright/test');

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';

test.describe('TV Series Quick Audit #3', () => {
  
  test('Audit all TV shows with provider data', async ({ page }) => {
    console.log('\n========================================');
    console.log('TV Series Provider Quick Audit Report #3');
    console.log('========================================\n');
    
    // Navigate to MOVIESHOWS3
    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 90000 });
    await page.waitForTimeout(8000);
    
    // Click TV tab
    const tvFilterBtn = page.locator('#filterTV, button[onclick*="tv"]').first();
    if (await tvFilterBtn.isVisible().catch(() => false)) {
      await tvFilterBtn.click();
      await page.waitForTimeout(5000);
    }
    
    // Extract TV show data from app
    const tvShows = await page.evaluate(() => {
      if (typeof allMovies !== 'undefined' && Array.isArray(allMovies)) {
        return allMovies
          .filter(m => m.type === 'tv')
          .map((m, idx) => ({
            number: idx + 1,
            title: m.title || m.name || 'Unknown',
            hasProviderBadge: m.providers && m.providers.length > 0,
            providers: m.providers ? m.providers.map(p => ({
              name: p.name,
              id: p.provider_id || p.id
            })) : [],
            youtubeId: m.trailer_id || '',
            youtubeUrl: m.trailer_id ? `https://www.youtube.com/watch?v=${m.trailer_id}` : '',
            tmdbId: m.tmdb_id || m.id,
            year: m.release_year || m.year || 'N/A',
            hasTrailer: !!m.trailer_id
          }));
      }
      return [];
    });
    
    console.log(`Total TV Shows in Database: ${tvShows.length}\n`);
    
    // Analyze provider coverage
    let withProviders = 0;
    let withoutProviders = 0;
    let withTrailers = 0;
    
    const providerCounts = {};
    const noProviderList = [];
    
    tvShows.forEach(show => {
      if (show.hasProviderBadge) {
        withProviders++;
        show.providers.forEach(p => {
          const name = p.name;
          providerCounts[name] = (providerCounts[name] || 0) + 1;
        });
      } else {
        withoutProviders++;
        noProviderList.push(show);
      }
      
      if (show.hasTrailer) {
        withTrailers++;
      }
    });
    
    // Display first 25 TV shows with details
    console.log('FIRST 25 TV SHOWS:');
    console.log('='.repeat(80));
    
    tvShows.slice(0, 25).forEach(show => {
      const status = show.hasProviderBadge ? '✅' : '❌';
      const providers = show.hasProviderBadge 
        ? show.providers.map(p => p.name).join(', ') 
        : 'NONE';
      const trailerStatus = show.hasTrailer ? '🎬' : '❌';
      
      console.log(`\n${show.number}. ${status} "${show.title}"`);
      console.log(`   Providers: ${providers}`);
      console.log(`   Trailer: ${trailerStatus} ${show.youtubeUrl}`);
      if (show.hasProviderBadge) {
        console.log(`   Provider IDs: ${show.providers.map(p => p.id).join(', ')}`);
      }
    });
    
    // Summary statistics
    console.log('\n' + '='.repeat(80));
    console.log('SUMMARY STATISTICS');
    console.log('='.repeat(80));
    
    const coverage25 = ((tvShows.slice(0, 25).filter(s => s.hasProviderBadge).length / 25) * 100).toFixed(1);
    const overallCoverage = ((withProviders / tvShows.length) * 100).toFixed(1);
    const trailerCoverage = ((withTrailers / tvShows.length) * 100).toFixed(1);
    
    console.log(`\nFirst 25 TV Shows:`);
    console.log(`  With Provider Tags: ${tvShows.slice(0, 25).filter(s => s.hasProviderBadge).length}/25 (${coverage25}%)`);
    console.log(`  Missing Provider Tags: ${tvShows.slice(0, 25).filter(s => !s.hasProviderBadge).length}/25`);
    
    console.log(`\nAll TV Shows (${tvShows.length} total):`);
    console.log(`  With Provider Tags: ${withProviders}/${tvShows.length} (${overallCoverage}%)`);
    console.log(`  Missing Provider Tags: ${withoutProviders}/${tvShows.length}`);
    console.log(`  With Trailers: ${withTrailers}/${tvShows.length} (${trailerCoverage}%)`);
    
    console.log('\nProvider Distribution:');
    Object.entries(providerCounts)
      .sort((a, b) => b[1] - a[1])
      .forEach(([name, count]) => {
        console.log(`  ${name}: ${count} shows`);
      });
    
    // Shows without providers (first 25)
    console.log('\n' + '='.repeat(80));
    console.log('TV SHOWS WITHOUT PROVIDER TAGS (First 25):');
    console.log('='.repeat(80));
    
    noProviderList.slice(0, 25).forEach(show => {
      console.log(`\n${show.number}. "${show.title}"`);
      console.log(`   Year: ${show.year}`);
      console.log(`   Trailer: ${show.youtubeUrl || 'None'}`);
      console.log(`   TMDB ID: ${show.tmdbId}`);
    });
    
    // Save detailed report
    const reportData = {
      testDate: new Date().toISOString(),
      totalTVShows: tvShows.length,
      first25: {
        withProviders: tvShows.slice(0, 25).filter(s => s.hasProviderBadge).length,
        withoutProviders: tvShows.slice(0, 25).filter(s => !s.hasProviderBadge).length,
        coverage: `${coverage25}%`,
        shows: tvShows.slice(0, 25)
      },
      overall: {
        withProviders,
        withoutProviders,
        coverage: `${overallCoverage}%`,
        trailerCoverage: `${trailerCoverage}%`
      },
      providerDistribution: providerCounts,
      showsWithoutProviders: noProviderList.slice(0, 25).map(s => ({
        number: s.number,
        title: s.title,
        year: s.year,
        tmdbId: s.tmdbId,
        youtubeUrl: s.youtubeUrl
      }))
    };
    
    const fs = require('fs');
    fs.writeFileSync(
      'e:/findtorontoevents_antigravity.ca/tv-provider-audit-report-3.json',
      JSON.stringify(reportData, null, 2)
    );
    
    console.log('\n✅ Detailed report saved to: tv-provider-audit-report-3.json');
    
    await page.screenshot({ 
      path: 'e:/findtorontoevents_antigravity.ca/screenshots/tv-audit-results.png',
      fullPage: true 
    });
    
    expect(tvShows.length).toBeGreaterThan(0);
  });
});
