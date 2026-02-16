const { test, expect } = require('@playwright/test');

const BASE_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/';
const API_URL = 'https://findtorontoevents.ca/MOVIESHOWS3/api/';

test.describe('MOVIESHOWS3 Data Pipeline Verification', () => {

  test('verify API returns provider data correctly', async ({ page }) => {
    test.setTimeout(120000);

    // Intercept the get-movies.php API call
    let apiResponse = null;
    page.on('response', async (response) => {
      if (response.url().includes('get-movies.php')) {
        try {
          apiResponse = await response.json();
        } catch (e) {
          // not JSON
        }
      }
    });

    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(15000); // Wait for API to load

    if (apiResponse) {
      console.log('\n=== API RESPONSE ANALYSIS ===\n');
      console.log(`API success: ${apiResponse.success}`);
      console.log(`Total movies from API: ${apiResponse.count}`);

      if (apiResponse.movies && Array.isArray(apiResponse.movies)) {
        const movies = apiResponse.movies;

        // Count movies with vs without providers
        const withProviders = movies.filter(m => m.providers && m.providers.length > 0);
        const withoutProviders = movies.filter(m => !m.providers || m.providers.length === 0);

        console.log(`\nMovies WITH providers: ${withProviders.length} (${(withProviders.length / movies.length * 100).toFixed(1)}%)`);
        console.log(`Movies WITHOUT providers: ${withoutProviders.length} (${(withoutProviders.length / movies.length * 100).toFixed(1)}%)`);

        // Provider distribution
        const providerCounts = {};
        withProviders.forEach(m => {
          m.providers.forEach(p => {
            const name = p.name || 'unknown';
            providerCounts[name] = (providerCounts[name] || 0) + 1;
          });
        });

        console.log('\n--- Provider Distribution ---');
        Object.entries(providerCounts)
          .sort((a, b) => b[1] - a[1])
          .forEach(([name, count]) => {
            console.log(`  ${name}: ${count} titles`);
          });

        // Movies vs TV breakdown
        const movieType = movies.filter(m => m.type === 'movie');
        const tvType = movies.filter(m => m.type === 'tv');
        const movieWithProv = movieType.filter(m => m.providers && m.providers.length > 0);
        const tvWithProv = tvType.filter(m => m.providers && m.providers.length > 0);

        console.log('\n--- Coverage by Type ---');
        console.log(`  Movies: ${movieWithProv.length}/${movieType.length} have providers (${(movieWithProv.length / movieType.length * 100).toFixed(1)}%)`);
        console.log(`  TV: ${tvWithProv.length}/${tvType.length} have providers (${(tvWithProv.length / tvType.length * 100).toFixed(1)}%)`);

        // Movies with tmdb_id but no providers (TMDB could fix these)
        const hasTmdbNoProvider = withoutProviders.filter(m => m.tmdb_id);
        const noTmdbNoProvider = withoutProviders.filter(m => !m.tmdb_id);

        console.log('\n--- FIXABILITY of missing providers ---');
        console.log(`  Have tmdb_id (TMDB can fix): ${hasTmdbNoProvider.length}`);
        console.log(`  No tmdb_id (need manual): ${noTmdbNoProvider.length}`);

        // Sample: first 20 without providers that have tmdb_id
        console.log('\n--- Sample: Missing providers WITH tmdb_id (first 20) ---');
        hasTmdbNoProvider.slice(0, 20).forEach(m => {
          console.log(`  [${m.id}] "${m.title}" (${m.type}, ${m.release_year}) tmdb:${m.tmdb_id} trailer:${m.trailer_id}`);
        });

        // Sample: without providers AND no tmdb_id
        console.log('\n--- Sample: Missing providers WITHOUT tmdb_id (first 20) ---');
        noTmdbNoProvider.slice(0, 20).forEach(m => {
          console.log(`  [${m.id}] "${m.title}" (${m.type}, ${m.release_year}) imdb:${m.imdb_id} trailer:${m.trailer_id}`);
        });

        // Check specific titles
        const checkTitles = ['The Wrecking Crew', 'Reacher', 'Gladiator', 'Nosferatu', 'Anora',
          'Squid Game', 'Wednesday', 'The Boys', 'Fallout', 'Severance'];

        console.log('\n--- Specific Title Check ---');
        checkTitles.forEach(search => {
          const found = movies.filter(m => m.title.toLowerCase().includes(search.toLowerCase()));
          if (found.length > 0) {
            found.forEach(m => {
              const provs = m.providers && m.providers.length > 0
                ? m.providers.map(p => p.name).join(', ')
                : 'NONE';
              console.log(`  "${m.title}" [${m.id}]: ${provs} (tmdb:${m.tmdb_id})`);
            });
          } else {
            console.log(`  "${search}": NOT FOUND IN API RESPONSE`);
          }
        });

        // Year distribution of untagged content
        const yearDist = {};
        withoutProviders.forEach(m => {
          const year = m.release_year || 'unknown';
          yearDist[year] = (yearDist[year] || 0) + 1;
        });

        console.log('\n--- Untagged Content by Year ---');
        Object.entries(yearDist)
          .sort((a, b) => b[0].localeCompare(a[0]))
          .slice(0, 15)
          .forEach(([year, count]) => {
            console.log(`  ${year}: ${count} untagged`);
          });
      }
    } else {
      console.log('WARNING: Could not intercept get-movies.php API response');
      console.log('The API may be loaded differently. Checking alternative sources...');

      // Try fetching the API directly
      const apiData = await page.evaluate(async () => {
        try {
          const resp = await fetch('/MOVIESHOWS3/api/get-movies.php');
          return await resp.json();
        } catch (e) {
          return { error: e.message };
        }
      });

      if (apiData && apiData.movies) {
        console.log(`Direct API fetch: ${apiData.count} movies`);
        const withProv = apiData.movies.filter(m => m.providers && m.providers.length > 0);
        console.log(`With providers: ${withProv.length}`);
        console.log(`Without providers: ${apiData.movies.length - withProv.length}`);
      }
    }
  });

  test('verify DOM rendering matches API data', async ({ page }) => {
    test.setTimeout(120000);

    await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(12000);

    const domVsApi = await page.evaluate(async () => {
      // Fetch API data directly
      let apiData;
      try {
        const resp = await fetch('/MOVIESHOWS3/api/get-movies.php');
        apiData = await resp.json();
      } catch (e) {
        return { error: 'Failed to fetch API: ' + e.message };
      }

      if (!apiData || !apiData.movies) {
        return { error: 'No movies in API response' };
      }

      // Count DOM provider badges
      const domBadges = document.querySelectorAll('.provider-badge');
      const domBadgeContainers = document.querySelectorAll('.provider-badges');

      // API stats
      const apiTotal = apiData.movies.length;
      const apiWithProviders = apiData.movies.filter(m => m.providers && m.providers.length > 0).length;
      const apiWithoutProviders = apiTotal - apiWithProviders;

      // Check if all 3603 items are from trailers table (they should all have trailer_id)
      const withTrailerId = apiData.movies.filter(m => m.trailer_id).length;
      const withoutTrailerId = apiData.movies.filter(m => !m.trailer_id).length;

      return {
        api: {
          total: apiTotal,
          withProviders: apiWithProviders,
          withoutProviders: apiWithoutProviders,
          coveragePct: ((apiWithProviders / apiTotal) * 100).toFixed(1),
          withTrailerId,
          withoutTrailerId
        },
        dom: {
          badgeContainers: domBadgeContainers.length,
          badgeImages: domBadges.length
        },
        match: apiWithProviders === domBadgeContainers.length
          ? 'MATCH'
          : `MISMATCH (API: ${apiWithProviders}, DOM: ${domBadgeContainers.length})`
      };
    });

    console.log('\n=== DOM vs API COMPARISON ===\n');
    console.log(JSON.stringify(domVsApi, null, 2));

    if (domVsApi.api) {
      console.log(`\nAPI reports ${domVsApi.api.total} total items`);
      console.log(`API: ${domVsApi.api.withProviders} have providers (${domVsApi.api.coveragePct}%)`);
      console.log(`API: ${domVsApi.api.withoutProviders} missing providers`);
      console.log(`API: ${domVsApi.api.withTrailerId} have trailer_id, ${domVsApi.api.withoutTrailerId} don't`);
      console.log(`DOM: ${domVsApi.dom.badgeContainers} badge containers, ${domVsApi.dom.badgeImages} badge images`);
      console.log(`Match status: ${domVsApi.match}`);
    }
  });
});
