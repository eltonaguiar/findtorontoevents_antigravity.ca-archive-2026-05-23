/**
 * Movie/TV Show Metadata Enrichment Tool
 * Uses TMDB API, OMDB API, and Playwright for verification
 * 
 * Usage:
 *   node enrich_metadata.js --mode=verify-youtube --limit=100
 *   node enrich_metadata.js --mode=sync-tmdb --api-key=YOUR_TMDB_KEY
 *   node enrich_metadata.js --mode=fetch-ratings --omdb-key=YOUR_OMDB_KEY
 *   node enrich_metadata.js --mode=streaming-providers --api-key=YOUR_TMDB_KEY
 *   node enrich_metadata.js --mode=full-enrich --tmdb-key=XXX --omdb-key=YYY
 */

const { chromium } = require('playwright');
const mysql = require('mysql2/promise');
const https = require('https');
const http = require('http');

// Database configuration
const DB_CONFIG = {
    host: process.env.DB_HOST || 'mysql.50webs.com',
    user: process.env.DB_USER || 'ejaguiar1_tvmoviestrailers',
    password: process.env.DB_PASSWORD || 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD',
    database: process.env.DB_NAME || 'ejaguiar1_tvmoviestrailers'
};

// Rate limiting helper
class RateLimiter {
    constructor(requestsPerSecond = 4) {
        this.minInterval = 1000 / requestsPerSecond;
        this.lastRequest = 0;
    }

    async wait() {
        const now = Date.now();
        const elapsed = now - this.lastRequest;
        if (elapsed < this.minInterval) {
            await new Promise(r => setTimeout(r, this.minInterval - elapsed));
        }
        this.lastRequest = Date.now();
    }
}

const rateLimiter = new RateLimiter(3); // 3 requests per second

// ============================================================================
// API HELPERS
// ============================================================================

async function fetchJSON(url, options = {}) {
    await rateLimiter.wait();
    
    return new Promise((resolve, reject) => {
        const client = url.startsWith('https:') ? https : http;
        const req = client.get(url, { timeout: 30000, ...options }, (res) => {
            let data = '';
            res.on('data', chunk => data += chunk);
            res.on('end', () => {
                try {
                    resolve(JSON.parse(data));
                } catch (e) {
                    reject(new Error(`Invalid JSON: ${e.message}`));
                }
            });
        });
        req.on('error', reject);
        req.on('timeout', () => {
            req.destroy();
            reject(new Error('Request timeout'));
        });
    });
}

async function tmdbRequest(endpoint, apiKey, params = {}) {
    const queryParams = new URLSearchParams({ api_key: apiKey, ...params });
    const url = `https://api.themoviedb.org/3/${endpoint}?${queryParams}`;
    return fetchJSON(url);
}

async function omdbRequest(params) {
    const queryParams = new URLSearchParams(params);
    const url = `https://www.omdbapi.com/?${queryParams}`;
    return fetchJSON(url);
}

// ============================================================================
// YOUTUBE VERIFICATION WITH PLAYWRIGHT
// ============================================================================

async function verifyYouTubeTrailer(youtubeId, movieTitle) {
    const browser = await chromium.launch({ headless: true });
    const context = await browser.newContext({
        userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    });
    
    try {
        const page = await context.newPage();
        const url = `https://www.youtube.com/watch?v=${youtubeId}`;
        
        console.log(`  Verifying: ${url}`);
        
        // Navigate to video
        await page.goto(url, { waitUntil: 'networkidle', timeout: 30000 });
        
        // Check for age restriction or unavailable
        const errorSelectors = [
            '[data-title="Age-restricted video"]',
            '.ytp-error-content-wrap-subreason',
            '#error-screen'
        ];
        
        for (const selector of errorSelectors) {
            const error = await page.locator(selector).first();
            if (await error.isVisible().catch(() => false)) {
                const errorText = await error.textContent().catch(() => 'Unknown error');
                return {
                    valid: false,
                    error: errorText,
                    reason: 'video_unavailable'
                };
            }
        }
        
        // Get video title
        const titleElement = await page.locator('h1.ytd-watch-metadata yt-formatted-string, #title h1').first();
        const videoTitle = await titleElement.textContent().catch(() => '');
        
        // Get video duration
        const durationElement = await page.locator('.ytp-time-duration').first();
        const duration = await durationElement.textContent().catch(() => '');
        
        // Convert duration to seconds
        let durationSeconds = 0;
        if (duration) {
            const parts = duration.split(':').map(Number);
            if (parts.length === 3) {
                durationSeconds = parts[0] * 3600 + parts[1] * 60 + parts[2];
            } else if (parts.length === 2) {
                durationSeconds = parts[0] * 60 + parts[1];
            }
        }
        
        // Check if title matches movie (basic fuzzy match)
        const titleLower = videoTitle.toLowerCase();
        const movieLower = movieTitle.toLowerCase();
        const titleMatch = titleLower.includes(movieLower) || 
                          movieLower.includes(titleLower.split(' ')[0]) ||
                          titleLower.includes('trailer') ||
                          titleLower.includes('official');
        
        // Get view count
        const viewElement = await page.locator('.ytd-video-view-count-renderer, [class*="view-count"]').first();
        const viewText = await viewElement.textContent().catch(() => '0 views');
        const viewCount = parseInt(viewText.replace(/[^0-9]/g, '')) || 0;
        
        await browser.close();
        
        return {
            valid: true,
            title: videoTitle.trim(),
            duration: duration,
            durationSeconds: durationSeconds,
            viewCount: viewCount,
            titleMatch: titleMatch,
            url: url
        };
        
    } catch (error) {
        await browser.close();
        return {
            valid: false,
            error: error.message,
            reason: 'navigation_error'
        };
    }
}

async function verifyYouTubeTrailers(limit = 100) {
    console.log('\n=== VERIFYING YOUTUBE TRAILERS ===\n');
    
    const connection = await mysql.createConnection(DB_CONFIG);
    
    try {
        // Get trailers that need verification
        const [trailers] = await connection.execute(`
            SELECT t.id, t.movie_id, t.youtube_id, t.title, t.view_count, t.error_count,
                   m.title as movie_title, m.type
            FROM trailers t
            JOIN movies m ON t.movie_id = m.id
            WHERE (t.last_checked IS NULL OR t.last_checked < DATE_SUB(NOW(), INTERVAL 30 DAY))
              AND t.error_count < 3
            ORDER BY t.error_count ASC, t.id ASC
            LIMIT ?
        `, [limit]);
        
        console.log(`Found ${trailers.length} trailers to verify\n`);
        
        let verified = 0;
        let failed = 0;
        let updated = 0;
        
        for (const trailer of trailers) {
            console.log(`[${verified + failed + 1}/${trailers.length}] ${trailer.movie_title}`);
            
            const result = await verifyYouTubeTrailer(trailer.youtube_id, trailer.movie_title);
            
            if (result.valid) {
                verified++;
                console.log(`  ✓ Valid - "${result.title}" (${result.duration})`);
                console.log(`    Views: ${result.viewCount.toLocaleString()} | Match: ${result.titleMatch ? 'Yes' : 'No'}`);
                
                // Update database
                await connection.execute(`
                    UPDATE trailers 
                    SET title = ?, 
                        view_count = ?, 
                        duration = ?,
                        last_checked = NOW(),
                        error_count = 0,
                        is_active = TRUE
                    WHERE id = ?
                `, [result.title, result.viewCount, result.durationSeconds, trailer.id]);
                
                // Log verification
                await connection.execute(`
                    INSERT INTO content_verification_log 
                    (movie_id, verification_type, status, new_value)
                    VALUES (?, 'youtube', 'verified', ?)
                `, [trailer.movie_id, JSON.stringify(result)]);
                
            } else {
                failed++;
                console.log(`  ✗ Failed - ${result.reason}: ${result.error}`);
                
                // Update error count
                await connection.execute(`
                    UPDATE trailers 
                    SET error_count = error_count + 1,
                        last_checked = NOW(),
                        is_active = FALSE
                    WHERE id = ?
                `, [trailer.id]);
                
                // Log failure
                await connection.execute(`
                    INSERT INTO content_verification_log 
                    (movie_id, verification_type, status, error_message)
                    VALUES (?, 'youtube', 'failed', ?)
                `, [trailer.movie_id, result.error]);
            }
            
            // Small delay between requests
            await new Promise(r => setTimeout(r, 1000));
        }
        
        console.log(`\n=== YOUTUBE VERIFICATION COMPLETE ===`);
        console.log(`Verified: ${verified}`);
        console.log(`Failed: ${failed}`);
        console.log(`Total processed: ${verified + failed}`);
        
    } finally {
        await connection.end();
    }
}

// ============================================================================
// TMDB METADATA SYNC
// ============================================================================

async function syncTMDBMetadata(apiKey, limit = 100) {
    console.log('\n=== SYNCING TMDB METADATA ===\n');
    
    const connection = await mysql.createConnection(DB_CONFIG);
    
    try {
        // Get movies needing sync
        const [movies] = await connection.execute(`
            SELECT id, title, type, release_year, tmdb_id, imdb_id
            FROM movies
            WHERE (metadata_sync_status = 'pending' OR last_metadata_sync IS NULL)
               OR (last_metadata_sync < DATE_SUB(NOW(), INTERVAL 7 DAY))
            ORDER BY id ASC
            LIMIT ?
        `, [limit]);
        
        console.log(`Found ${movies.length} movies to sync\n`);
        
        let synced = 0;
        let errors = 0;
        
        for (const movie of movies) {
            console.log(`[${synced + errors + 1}/${movies.length}] ${movie.title} (${movie.release_year})`);
            
            try {
                let tmdbData = null;
                
                if (movie.tmdb_id) {
                    // Fetch by TMDB ID
                    const endpoint = movie.type === 'tv_series' || movie.type === 'tv' ? 'tv' : 'movie';
                    tmdbData = await tmdbRequest(`${endpoint}/${movie.tmdb_id}`, apiKey, {
                        append_to_response: 'credits,keywords,images,release_dates,watch/providers'
                    });
                } else {
                    // Search for movie
                    const searchType = movie.type === 'tv_series' || movie.type === 'tv' ? 'tv' : 'movie';
                    const yearParam = movie.type === 'tv_series' || movie.type === 'tv' ? 'first_air_date_year' : 'year';
                    const searchResults = await tmdbRequest(`search/${searchType}`, apiKey, {
                        query: movie.title,
                        [yearParam]: movie.release_year
                    });
                    
                    if (searchResults.results && searchResults.results.length > 0) {
                        const bestMatch = searchResults.results[0];
                        const endpoint = movie.type === 'tv_series' || movie.type === 'tv' ? 'tv' : 'movie';
                        tmdbData = await tmdbRequest(`${endpoint}/${bestMatch.id}`, apiKey, {
                            append_to_response: 'credits,keywords,images,release_dates,watch/providers'
                        });
                        
                        // Update TMDB ID
                        await connection.execute(
                            'UPDATE movies SET tmdb_id = ? WHERE id = ?',
                            [bestMatch.id, movie.id]
                        );
                    }
                }
                
                if (!tmdbData || tmdbData.success === false) {
                    console.log(`  ✗ No TMDB data found`);
                    await connection.execute(
                        `UPDATE movies SET metadata_sync_status = 'error', last_metadata_sync = NOW() WHERE id = ?`,
                        [movie.id]
                    );
                    errors++;
                    continue;
                }
                
                // Extract ratings
                const tmdbRating = tmdbData.vote_average || null;
                const tmdbVotes = tmdbData.vote_count || null;
                
                // Extract additional metadata
                const runtime = tmdbData.runtime || tmdbData.episode_run_time?.[0] || null;
                const tagline = tmdbData.tagline || null;
                const status = tmdbData.status || null;
                const originalLanguage = tmdbData.original_language || null;
                const posterPath = tmdbData.poster_path ? `https://image.tmdb.org/t/p/w500${tmdbData.poster_path}` : null;
                const backdropPath = tmdbData.backdrop_path ? `https://image.tmdb.org/t/p/original${tmdbData.backdrop_path}` : null;
                const homepage = tmdbData.homepage || null;
                const budget = tmdbData.budget || null;
                const revenue = tmdbData.revenue || null;
                
                // Get MPAA rating from release dates (US)
                let mpaaRating = null;
                if (tmdbData.release_dates?.results) {
                    const usReleases = tmdbData.release_dates.results.find(r => r.iso_3166_1 === 'US');
                    if (usReleases?.release_dates?.length > 0) {
                        const certification = usReleases.release_dates.find(r => r.certification)?.certification;
                        if (certification) mpaaRating = certification;
                    }
                }
                
                // Update movie record
                await connection.execute(`
                    UPDATE movies SET
                        tmdb_rating = ?,
                        tmdb_votes = ?,
                        runtime_minutes = ?,
                        tagline = ?,
                        status = ?,
                        original_language = ?,
                        poster_url = ?,
                        backdrop_url = ?,
                        homepage_url = ?,
                        budget = ?,
                        revenue = ?,
                        mpaa_rating = ?,
                        metadata_sync_status = 'complete',
                        last_metadata_sync = NOW()
                    WHERE id = ?
                `, [
                    tmdbRating, tmdbVotes, runtime, tagline, status,
                    originalLanguage, posterPath, backdropPath, homepage,
                    budget, revenue, mpaaRating, movie.id
                ]);
                
                console.log(`  ✓ Synced - Rating: ${tmdbRating}/10 | Runtime: ${runtime}min | MPAA: ${mpaaRating || 'N/A'}`);
                
                // Process genres
                if (tmdbData.genres) {
                    for (const genre of tmdbData.genres) {
                        // Insert genre if not exists
                        await connection.execute(
                            'INSERT INTO genres (tmdb_id, name) VALUES (?, ?) ON DUPLICATE KEY UPDATE name=name',
                            [genre.id, genre.name]
                        );
                        
                        // Get genre ID
                        const [genreRows] = await connection.execute(
                            'SELECT id FROM genres WHERE tmdb_id = ?',
                            [genre.id]
                        );
                        
                        if (genreRows.length > 0) {
                            // Link to movie
                            await connection.execute(
                                'INSERT INTO movie_genres (movie_id, genre_id) VALUES (?, ?) ON DUPLICATE KEY UPDATE movie_id=movie_id',
                                [movie.id, genreRows[0].id]
                            );
                        }
                    }
                }
                
                // Process streaming providers
                if (tmdbData['watch/providers']?.results?.US) {
                    const providers = tmdbData['watch/providers'].results.US;
                    
                    // Flat rate (subscription)
                    if (providers.flatrate) {
                        for (const provider of providers.flatrate) {
                            await upsertStreamingProvider(connection, movie.id, provider, 'subscription');
                        }
                    }
                    
                    // Rent
                    if (providers.rent) {
                        for (const provider of providers.rent) {
                            await upsertStreamingProvider(connection, movie.id, provider, 'rent');
                        }
                    }
                    
                    // Buy
                    if (providers.buy) {
                        for (const provider of providers.buy) {
                            await upsertStreamingProvider(connection, movie.id, provider, 'buy');
                        }
                    }
                }
                
                // Process cast
                if (tmdbData.credits?.cast) {
                    for (let i = 0; i < Math.min(10, tmdbData.credits.cast.length); i++) {
                        const cast = tmdbData.credits.cast[i];
                        await upsertCastMember(connection, movie.id, cast, true, i);
                    }
                }
                
                // Process crew (director, writer)
                if (tmdbData.credits?.crew) {
                    const keyCrew = tmdbData.credits.crew.filter(c => 
                        c.job === 'Director' || c.job === 'Writer' || c.job === 'Screenplay'
                    );
                    
                    for (const crew of keyCrew.slice(0, 5)) {
                        await upsertCastMember(connection, movie.id, crew, false, 0, crew.job);
                    }
                }
                
                synced++;
                
            } catch (error) {
                console.log(`  ✗ Error: ${error.message}`);
                await connection.execute(
                    `UPDATE movies SET metadata_sync_status = 'error', last_metadata_sync = NOW() WHERE id = ?`,
                    [movie.id]
                );
                errors++;
            }
            
            // Delay between requests
            await new Promise(r => setTimeout(r, 250));
        }
        
        console.log(`\n=== TMDB SYNC COMPLETE ===`);
        console.log(`Synced: ${synced}`);
        console.log(`Errors: ${errors}`);
        
    } finally {
        await connection.end();
    }
}

async function upsertStreamingProvider(connection, movieId, providerData, availabilityType) {
    // Get or create platform
    const providerName = providerData.provider_name.toLowerCase().replace(/[^a-z0-9]/g, '_');
    
    const [platformRows] = await connection.execute(
        'SELECT id FROM streaming_platforms WHERE name = ? OR display_name = ?',
        [providerName, providerData.provider_name]
    );
    
    let platformId;
    if (platformRows.length === 0) {
        // Create new platform
        const [result] = await connection.execute(
            'INSERT INTO streaming_platforms (name, display_name, logo_url) VALUES (?, ?, ?)',
            [providerName, providerData.provider_name, 
             providerData.logo_path ? `https://image.tmdb.org/t/p/original${providerData.logo_path}` : null]
        );
        platformId = result.insertId;
    } else {
        platformId = platformRows[0].id;
    }
    
    // Link to movie
    await connection.execute(`
        INSERT INTO movie_streaming_platforms 
        (movie_id, platform_id, availability_type, link_url, last_checked, is_available)
        VALUES (?, ?, ?, ?, NOW(), TRUE)
        ON DUPLICATE KEY UPDATE 
        link_url = VALUES(link_url),
        last_checked = NOW(),
        is_available = TRUE
    `, [movieId, platformId, availabilityType, 
        providerData.link || `https://www.themoviedb.org/movie/${movieId}/watch`]);
}

async function upsertCastMember(connection, movieId, personData, isCast, orderIndex, job = null) {
    // Get or create person
    const [personRows] = await connection.execute(
        'SELECT id FROM persons WHERE tmdb_id = ?',
        [personData.id]
    );
    
    let personId;
    if (personRows.length === 0) {
        const profileUrl = personData.profile_path 
            ? `https://image.tmdb.org/t/p/w500${personData.profile_path}` 
            : null;
        
        const [result] = await connection.execute(
            'INSERT INTO persons (tmdb_id, name, profile_url) VALUES (?, ?, ?)',
            [personData.id, personData.name, profileUrl]
        );
        personId = result.insertId;
    } else {
        personId = personRows[0].id;
    }
    
    // Link to movie
    const department = job === 'Director' ? 'Directing' : 
                      job === 'Writer' || job === 'Screenplay' ? 'Writing' : 'Acting';
    
    await connection.execute(`
        INSERT INTO movie_cast 
        (movie_id, person_id, character_name, order_index, is_cast, job, department)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
        character_name = VALUES(character_name),
        order_index = VALUES(order_index)
    `, [movieId, personId, personData.character || null, orderIndex, isCast, job, department]);
}

// ============================================================================
// OMDB RATINGS FETCH
// ============================================================================

async function fetchOMDBRatings(apiKey, limit = 100) {
    console.log('\n=== FETCHING OMDB RATINGS ===\n');
    
    const connection = await mysql.createConnection(DB_CONFIG);
    
    try {
        // Get movies with IMDB IDs needing ratings
        const [movies] = await connection.execute(`
            SELECT id, title, imdb_id, type
            FROM movies
            WHERE (imdb_rating IS NULL OR metacritic_rating IS NULL OR rotten_tomatoes_rating IS NULL)
              AND (imdb_id IS NOT NULL OR tmdb_id IS NOT NULL)
            ORDER BY id ASC
            LIMIT ?
        `, [limit]);
        
        console.log(`Found ${movies.length} movies to fetch ratings for\n`);
        
        let fetched = 0;
        let errors = 0;
        
        for (const movie of movies) {
            console.log(`[${fetched + errors + 1}/${movies.length}] ${movie.title}`);
            
            try {
                let imdbId = movie.imdb_id;
                
                // If no IMDB ID, try to get it from TMDB
                if (!imdbId && movie.tmdb_id) {
                    // This would need TMDB API to fetch external IDs
                    console.log(`  Skipping - no IMDB ID available`);
                    errors++;
                    continue;
                }
                
                if (!imdbId) {
                    console.log(`  Skipping - no IMDB ID`);
                    errors++;
                    continue;
                }
                
                // Fetch from OMDB
                const omdbData = await omdbRequest({
                    i: imdbId,
                    apikey: apiKey
                });
                
                if (omdbData.Response === 'False') {
                    console.log(`  ✗ OMDB Error: ${omdbData.Error}`);
                    errors++;
                    continue;
                }
                
                // Parse ratings
                let imdbRating = null;
                let imdbVotes = null;
                let metacritic = null;
                let rottenTomatoes = null;
                
                if (omdbData.imdbRating && omdbData.imdbRating !== 'N/A') {
                    imdbRating = parseFloat(omdbData.imdbRating);
                }
                if (omdbData.imdbVotes && omdbData.imdbVotes !== 'N/A') {
                    imdbVotes = parseInt(omdbData.imdbVotes.replace(/,/g, ''));
                }
                
                // Parse other ratings
                if (omdbData.Ratings) {
                    for (const rating of omdbData.Ratings) {
                        if (rating.Source === 'Metacritic') {
                            metacritic = parseInt(rating.Value.split('/')[0]);
                        } else if (rating.Source === 'Rotten Tomatoes') {
                            rottenTomatoes = parseInt(rating.Value.replace('%', ''));
                        }
                    }
                }
                
                // Update movie
                await connection.execute(`
                    UPDATE movies SET
                        imdb_rating = ?,
                        imdb_votes = ?,
                        metacritic_rating = ?,
                        rotten_tomatoes_rating = ?
                    WHERE id = ?
                `, [imdbRating, imdbVotes, metacritic, rottenTomatoes, movie.id]);
                
                console.log(`  ✓ IMDB: ${imdbRating}/10 (${(imdbVotes || 0).toLocaleString()} votes) | MC: ${metacritic || 'N/A'} | RT: ${rottenTomatoes || 'N/A'}%`);
                fetched++;
                
            } catch (error) {
                console.log(`  ✗ Error: ${error.message}`);
                errors++;
            }
            
            // Rate limit OMDB (1000 requests per day for free tier)
            await new Promise(r => setTimeout(r, 100));
        }
        
        console.log(`\n=== OMDB FETCH COMPLETE ===`);
        console.log(`Fetched: ${fetched}`);
        console.log(`Errors: ${errors}`);
        
    } finally {
        await connection.end();
    }
}

// ============================================================================
// MAIN
// ============================================================================

async function main() {
    const args = process.argv.slice(2);
    const params = {};
    
    args.forEach(arg => {
        if (arg.startsWith('--')) {
            const [key, value] = arg.slice(2).split('=');
            params[key] = value || true;
        }
    });
    
    const mode = params.mode || 'help';
    const limit = parseInt(params.limit) || 100;
    
    switch (mode) {
        case 'verify-youtube':
            await verifyYouTubeTrailers(limit);
            break;
            
        case 'sync-tmdb':
            if (!params['api-key'] && !params['tmdb-key']) {
                console.error('Error: TMDB API key required. Use --api-key=YOUR_KEY');
                process.exit(1);
            }
            await syncTMDBMetadata(params['api-key'] || params['tmdb-key'], limit);
            break;
            
        case 'fetch-ratings':
            if (!params['omdb-key']) {
                console.error('Error: OMDB API key required. Use --omdb-key=YOUR_KEY');
                process.exit(1);
            }
            await fetchOMDBRatings(params['omdb-key'], limit);
            break;
            
        case 'streaming-providers':
            if (!params['api-key'] && !params['tmdb-key']) {
                console.error('Error: TMDB API key required');
                process.exit(1);
            }
            await syncTMDBMetadata(params['api-key'] || params['tmdb-key'], limit);
            break;
            
        case 'full-enrich':
            if (!params['tmdb-key']) {
                console.error('Error: TMDB API key required. Use --tmdb-key=YOUR_KEY');
                process.exit(1);
            }
            console.log('Starting full enrichment process...\n');
            await syncTMDBMetadata(params['tmdb-key'], limit);
            if (params['omdb-key']) {
                await fetchOMDBRatings(params['omdb-key'], limit);
            }
            await verifyYouTubeTrailers(Math.min(limit, 50)); // Limit YouTube checks
            break;
            
        case 'help':
        default:
            console.log(`
Movie/TV Show Metadata Enrichment Tool

Usage:
  node enrich_metadata.js --mode=<MODE> [options]

Modes:
  verify-youtube       Verify YouTube trailers are valid and active
  sync-tmdb           Sync metadata from TMDB (ratings, runtime, genres, etc)
  fetch-ratings       Fetch IMDB/Metacritic/RT ratings from OMDB
  streaming-providers Fetch streaming platform availability
  full-enrich         Run all enrichment steps

Options:
  --limit=N           Process N items (default: 100)
  --tmdb-key=KEY      TMDB API key
  --omdb-key=KEY      OMDB API key
  --api-key=KEY       Alias for TMDB key

Examples:
  node enrich_metadata.js --mode=verify-youtube --limit=50
  node enrich_metadata.js --mode=sync-tmdb --tmdb-key=abc123 --limit=200
  node enrich_metadata.js --mode=full-enrich --tmdb-key=XXX --omdb-key=YYY --limit=100
            `);
    }
    
    process.exit(0);
}

main().catch(err => {
    console.error('Fatal error:', err);
    process.exit(1);
});
