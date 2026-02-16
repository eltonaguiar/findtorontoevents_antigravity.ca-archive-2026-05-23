/**
 * Database Gap Fixer - Comprehensive repair tool
 * Uses Playwright for browser-based verification
 * 
 * Usage:
 *   node fix_database_gaps.js --mode=analyze
 *   node fix_database_gaps.js --mode=fix-ids --tmdb-key=XXX
 *   node fix_database_gaps.js --mode=fix-ratings --omdb-key=XXX
 *   node fix_database_gaps.js --mode=verify-all --tmdb-key=XXX
 */

const { chromium } = require('playwright');
const mysql = require('mysql2/promise');

const DB_CONFIG = {
    host: process.env.DB_HOST || 'mysql.50webs.com',
    user: process.env.DB_USER || 'ejaguiar1_tvmoviestrailers',
    password: process.env.DB_PASSWORD || 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD',
    database: process.env.DB_NAME || 'ejaguiar1_tvmoviestrailers'
};

// Rate limiter
class RateLimiter {
    constructor(requestsPerSecond = 3) {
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

const rateLimiter = new RateLimiter(3);

async function fetchJSON(url) {
    await rateLimiter.wait();
    return new Promise((resolve, reject) => {
        const https = require('https');
        https.get(url, { timeout: 30000 }, (res) => {
            let data = '';
            res.on('data', chunk => data += chunk);
            res.on('end', () => {
                try {
                    resolve(JSON.parse(data));
                } catch (e) {
                    reject(e);
                }
            });
        }).on('error', reject);
    });
}

// ============================================================================
// ANALYZE GAPS
// ============================================================================

async function analyzeGaps() {
    console.log('\n🔍 ANALYZING DATABASE GAPS\n');
    
    const connection = await mysql.createConnection(DB_CONFIG);
    
    try {
        // Comprehensive gap analysis
        const queries = {
            missing_tmdb: `SELECT COUNT(*) as count FROM movies WHERE tmdb_id IS NULL`,
            missing_imdb: `SELECT COUNT(*) as count FROM movies WHERE imdb_id IS NULL OR imdb_id = ''`,
            missing_both: `SELECT COUNT(*) as count FROM movies WHERE tmdb_id IS NULL AND (imdb_id IS NULL OR imdb_id = '')`,
            missing_rating: `SELECT COUNT(*) as count FROM movies WHERE imdb_rating IS NULL`,
            missing_description: `SELECT COUNT(*) as count FROM movies WHERE description IS NULL OR description = ''`,
            missing_poster: `SELECT COUNT(*) as count FROM movies WHERE poster_url IS NULL OR poster_url = ''`,
            missing_runtime: `SELECT COUNT(*) as count FROM movies WHERE runtime_minutes IS NULL`,
            missing_genre: `SELECT COUNT(*) as count FROM movies WHERE genre IS NULL OR genre = ''`,
            missing_trailers: `SELECT COUNT(*) as count FROM movies m LEFT JOIN trailers t ON m.id = t.movie_id WHERE t.id IS NULL`,
            missing_platforms: `SELECT COUNT(*) as count FROM movies m LEFT JOIN movie_streaming_platforms msp ON m.id = msp.movie_id WHERE msp.id IS NULL`
        };
        
        const results = {};
        for (const [key, sql] of Object.entries(queries)) {
            const [rows] = await connection.execute(sql);
            results[key] = rows[0].count;
        }
        
        const [totalRows] = await connection.execute('SELECT COUNT(*) as total FROM movies');
        const total = totalRows[0].total;
        
        console.log('GAP ANALYSIS RESULTS');
        console.log('='.repeat(60));
        console.log(`Total Movies: ${total}`);
        console.log();
        console.log('CRITICAL GAPS:');
        console.log(`  Missing TMDB ID:      ${results.missing_tmdb} (${((results.missing_tmdb/total)*100).toFixed(1)}%)`);
        console.log(`  Missing IMDB ID:      ${results.missing_imdb} (${((results.missing_imdb/total)*100).toFixed(1)}%)`);
        console.log(`  Missing Both IDs:     ${results.missing_both} (${((results.missing_both/total)*100).toFixed(1)}%)`);
        console.log(`  Missing Rating:       ${results.missing_rating} (${((results.missing_rating/total)*100).toFixed(1)}%)`);
        console.log();
        console.log('METADATA GAPS:');
        console.log(`  Missing Description:  ${results.missing_description} (${((results.missing_description/total)*100).toFixed(1)}%)`);
        console.log(`  Missing Poster:       ${results.missing_poster} (${((results.missing_poster/total)*100).toFixed(1)}%)`);
        console.log(`  Missing Runtime:      ${results.missing_runtime} (${((results.missing_runtime/total)*100).toFixed(1)}%)`);
        console.log(`  Missing Genre:        ${results.missing_genre} (${((results.missing_genre/total)*100).toFixed(1)}%)`);
        console.log();
        console.log('CONTENT GAPS:');
        console.log(`  Missing Trailers:     ${results.missing_trailers}`);
        console.log(`  Missing Platforms:    ${results.missing_platforms}`);
        
        // Get sample movies that need fixing
        console.log('\n\nSAMPLE MOVIES NEEDING ATTENTION (Top 10):');
        console.log('='.repeat(60));
        
        const [samples] = await connection.execute(`
            SELECT 
                id, title, release_year, 
                tmdb_id, imdb_id, imdb_rating,
                CASE WHEN description IS NULL THEN 0 ELSE 1 END as has_desc,
                CASE WHEN poster_url IS NULL THEN 0 ELSE 1 END as has_poster
            FROM movies
            WHERE (
                (tmdb_id IS NULL ? 1 : 0) +
                (imdb_id IS NULL OR imdb_id = '' ? 1 : 0) +
                (imdb_rating IS NULL ? 1 : 0) +
                (description IS NULL ? 1 : 0) +
                (poster_url IS NULL ? 1 : 0)
            ) >= 3
            ORDER BY release_year DESC
            LIMIT 10
        `);
        
        for (const movie of samples) {
            const missing = [];
            if (!movie.tmdb_id) missing.push('TMDB');
            if (!movie.imdb_id) missing.push('IMDB');
            if (!movie.imdb_rating) missing.push('Rating');
            if (!movie.has_desc) missing.push('Desc');
            if (!movie.has_poster) missing.push('Poster');
            console.log(`  - ${movie.title} (${movie.release_year}) - Missing: ${missing.join(', ')}`);
        }
        
        return results;
        
    } finally {
        await connection.end();
    }
}

// ============================================================================
// FIX MISSING TMDB/IMDB IDs
// ============================================================================

async function fixMissingIds(tmdbApiKey, limit = 50) {
    console.log('\n🔧 FIXING MISSING TMDB/IMDB IDs\n');
    
    const connection = await mysql.createConnection(DB_CONFIG);
    
    try {
        // Get movies missing TMDB IDs
        const [movies] = await connection.execute(`
            SELECT id, title, type, release_year
            FROM movies
            WHERE tmdb_id IS NULL
            ORDER BY release_year DESC
            LIMIT ?
        `, [limit]);
        
        console.log(`Found ${movies.length} movies missing TMDB IDs\n`);
        
        let fixed = 0;
        let errors = 0;
        
        for (const movie of movies) {
            console.log(`[${fixed + errors + 1}/${movies.length}] ${movie.title} (${movie.release_year})`);
            
            try {
                // Search TMDB
                const searchType = movie.type === 'tv' || movie.type === 'tv_series' ? 'tv' : 'movie';
                const yearParam = searchType === 'tv' ? 'first_air_date_year' : 'year';
                const url = `https://api.themoviedb.org/3/search/${searchType}?api_key=${tmdbApiKey}&query=${encodeURIComponent(movie.title)}&${yearParam}=${movie.release_year}`;
                
                const data = await fetchJSON(url);
                
                if (data.results && data.results.length > 0) {
                    const match = data.results[0];
                    const tmdbId = match.id;
                    
                    // Get external IDs (IMDB)
                    const externalUrl = `https://api.themoviedb.org/3/${searchType}/${tmdbId}/external_ids?api_key=${tmdbApiKey}`;
                    const externalData = await fetchJSON(externalUrl);
                    const imdbId = externalData.imdb_id || null;
                    
                    // Update database
                    await connection.execute(
                        'UPDATE movies SET tmdb_id = ?, imdb_id = ?, metadata_sync_status = ? WHERE id = ?',
                        [tmdbId, imdbId, imdbId ? 'pending' : 'pending', movie.id]
                    );
                    
                    console.log(`  ✓ TMDB: ${tmdbId}${imdbId ? ` | IMDB: ${imdbId}` : ''}`);
                    fixed++;
                } else {
                    console.log(`  ✗ No TMDB match found`);
                    errors++;
                }
                
            } catch (err) {
                console.log(`  ✗ Error: ${err.message}`);
                errors++;
            }
            
            await new Promise(r => setTimeout(r, 250));
        }
        
        console.log(`\n✅ Fixed ${fixed} movies, ${errors} errors`);
        
    } finally {
        await connection.end();
    }
}

// ============================================================================
// FIX RATINGS
// ============================================================================

async function fixRatings(omdbApiKey, limit = 50) {
    console.log('\n⭐ FIXING MISSING RATINGS\n');
    
    const connection = await mysql.createConnection(DB_CONFIG);
    
    try {
        // Get movies with IMDB IDs but no ratings
        const [movies] = await connection.execute(`
            SELECT id, title, imdb_id
            FROM movies
            WHERE imdb_id IS NOT NULL 
              AND imdb_id != ''
              AND imdb_rating IS NULL
            ORDER BY id
            LIMIT ?
        `, [limit]);
        
        console.log(`Found ${movies.length} movies needing ratings\n`);
        
        let fixed = 0;
        let errors = 0;
        
        for (const movie of movies) {
            console.log(`[${fixed + errors + 1}/${movies.length}] ${movie.title}`);
            
            try {
                const url = `https://www.omdbapi.com/?i=${movie.imdb_id}&apikey=${omdbApiKey}`;
                const data = await fetchJSON(url);
                
                if (data.Response === 'True') {
                    const imdbRating = data.imdbRating && data.imdbRating !== 'N/A' ? parseFloat(data.imdbRating) : null;
                    const imdbVotes = data.imdbVotes ? parseInt(data.imdbVotes.replace(/,/g, '')) : null;
                    
                    // Parse other ratings
                    let metacritic = null;
                    let rottenTomatoes = null;
                    
                    if (data.Ratings) {
                        for (const rating of data.Ratings) {
                            if (rating.Source === 'Metacritic') {
                                metacritic = parseInt(rating.Value.split('/')[0]);
                            } else if (rating.Source === 'Rotten Tomatoes') {
                                rottenTomatoes = parseInt(rating.Value.replace('%', ''));
                            }
                        }
                    }
                    
                    await connection.execute(
                        `UPDATE movies SET 
                            imdb_rating = ?, 
                            imdb_votes = ?,
                            metacritic_rating = ?,
                            rotten_tomatoes_rating = ?
                         WHERE id = ?`,
                        [imdbRating, imdbVotes, metacritic, rottenTomatoes, movie.id]
                    );
                    
                    console.log(`  ✓ IMDB: ${imdbRating}/10`);
                    fixed++;
                } else {
                    console.log(`  ✗ OMDB: ${data.Error}`);
                    errors++;
                }
                
            } catch (err) {
                console.log(`  ✗ Error: ${err.message}`);
                errors++;
            }
            
            await new Promise(r => setTimeout(r, 100));
        }
        
        console.log(`\n✅ Fixed ${fixed} movies, ${errors} errors`);
        
    } finally {
        await connection.end();
    }
}

// ============================================================================
// BROWSER-BASED YOUTUBE VERIFICATION
// ============================================================================

async function verifyYouTubeWithBrowser(limit = 30) {
    console.log('\n🌐 BROWSER-BASED YOUTUBE VERIFICATION\n');
    
    const connection = await mysql.createConnection(DB_CONFIG);
    const browser = await chromium.launch({ headless: true });
    
    try {
        const [trailers] = await connection.execute(`
            SELECT t.id, t.movie_id, t.youtube_id, m.title as movie_title
            FROM trailers t
            JOIN movies m ON t.movie_id = m.id
            WHERE (t.last_checked IS NULL OR t.last_checked < DATE_SUB(NOW(), INTERVAL 14 DAY))
              AND t.error_count < 3
            ORDER BY t.error_count ASC, t.id ASC
            LIMIT ?
        `, [limit]);
        
        console.log(`Found ${trailers.length} trailers to verify\n`);
        
        let verified = 0;
        let failed = 0;
        
        for (const trailer of trailers) {
            console.log(`[${verified + failed + 1}/${trailers.length}] ${trailer.movie_title}`);
            
            const context = await browser.newContext();
            const page = await context.newPage();
            
            try {
                const url = `https://www.youtube.com/watch?v=${trailer.youtube_id}`;
                await page.goto(url, { waitUntil: 'networkidle', timeout: 30000 });
                
                // Check for error states
                const errorSelectors = [
                    '[data-title="Age-restricted video"]',
                    '.ytp-error-content-wrap-subreason',
                    '#error-screen',
                    'yt-formatted-string:has-text("Video unavailable")'
                ];
                
                let hasError = false;
                let errorText = '';
                
                for (const selector of errorSelectors) {
                    const error = await page.locator(selector).first();
                    if (await error.isVisible().catch(() => false)) {
                        hasError = true;
                        errorText = await error.textContent().catch(() => 'Unknown error');
                        break;
                    }
                }
                
                if (hasError) {
                    console.log(`  ✗ Failed: ${errorText.substring(0, 50)}`);
                    await connection.execute(
                        'UPDATE trailers SET error_count = error_count + 1, is_active = FALSE, last_checked = NOW() WHERE id = ?',
                        [trailer.id]
                    );
                    failed++;
                } else {
                    // Get video info
                    const title = await page.locator('h1.ytd-watch-metadata yt-formatted-string').textContent().catch(() => '');
                    const duration = await page.locator('.ytp-time-duration').textContent().catch(() => '');
                    const views = await page.locator('.ytd-video-view-count-renderer').textContent().catch(() => '0 views');
                    
                    const viewCount = parseInt(views.replace(/[^0-9]/g, '')) || 0;
                    
                    // Parse duration to seconds
                    let durationSeconds = 0;
                    if (duration) {
                        const parts = duration.split(':').map(Number);
                        if (parts.length === 3) {
                            durationSeconds = parts[0] * 3600 + parts[1] * 60 + parts[2];
                        } else if (parts.length === 2) {
                            durationSeconds = parts[0] * 60 + parts[1];
                        }
                    }
                    
                    await connection.execute(
                        'UPDATE trailers SET title = ?, duration = ?, view_count = ?, is_active = TRUE, error_count = 0, last_checked = NOW() WHERE id = ?',
                        [title.trim(), durationSeconds, viewCount, trailer.id]
                    );
                    
                    console.log(`  ✓ Verified: ${duration} | ${viewCount.toLocaleString()} views`);
                    verified++;
                }
                
            } catch (err) {
                console.log(`  ✗ Navigation error: ${err.message}`);
                await connection.execute(
                    'UPDATE trailers SET error_count = error_count + 1, last_checked = NOW() WHERE id = ?',
                    [trailer.id]
                );
                failed++;
            }
            
            await context.close();
            await new Promise(r => setTimeout(r, 1000));
        }
        
        console.log(`\n✅ Verified ${verified} trailers, ${failed} failed`);
        
    } finally {
        await browser.close();
        await connection.end();
    }
}

// ============================================================================
// SYNC TMDB METADATA
// ============================================================================

async function syncTMDBMetadata(tmdbApiKey, limit = 50) {
    console.log('\n🎬 SYNCING TMDB METADATA\n');
    
    const connection = await mysql.createConnection(DB_CONFIG);
    
    try {
        const [movies] = await connection.execute(`
            SELECT id, title, type, tmdb_id
            FROM movies
            WHERE tmdb_id IS NOT NULL
              AND (metadata_sync_status = 'pending' OR metadata_sync_status IS NULL OR last_metadata_sync < DATE_SUB(NOW(), INTERVAL 7 DAY))
            ORDER BY id
            LIMIT ?
        `, [limit]);
        
        console.log(`Found ${movies.length} movies to sync\n`);
        
        let synced = 0;
        let errors = 0;
        
        for (const movie of movies) {
            console.log(`[${synced + errors + 1}/${movies.length}] ${movie.title}`);
            
            try {
                const endpoint = movie.type === 'tv' || movie.type === 'tv_series' ? 'tv' : 'movie';
                const url = `https://api.themoviedb.org/3/${endpoint}/${movie.tmdb_id}?api_key=${tmdbApiKey}&append_to_response=credits,keywords,images`;
                
                const data = await fetchJSON(url);
                
                if (data.id) {
                    const updates = {
                        description: data.overview || null,
                        tmdb_rating: data.vote_average || null,
                        tmdb_votes: data.vote_count || null,
                        runtime_minutes: data.runtime || data.episode_run_time?.[0] || null,
                        tagline: data.tagline || null,
                        poster_url: data.poster_path ? `https://image.tmdb.org/t/p/w500${data.poster_path}` : null,
                        backdrop_url: data.backdrop_path ? `https://image.tmdb.org/t/p/original${data.backdrop_path}` : null,
                        homepage_url: data.homepage || null,
                        status: data.status || null,
                        original_language: data.original_language || null,
                        metadata_sync_status: 'complete',
                        last_metadata_sync: new Date()
                    };
                    
                    // Handle genre mapping
                    if (data.genres && data.genres.length > 0) {
                        const genreNames = data.genres.map(g => g.name).join(', ');
                        const genreIds = data.genres.map(g => g.id).join(',');
                        
                        await connection.execute(
                            'UPDATE movies SET genre = ? WHERE id = ?',
                            [genreNames, movie.id]
                        );
                        
                        // Insert normalized genres
                        for (const genre of data.genres) {
                            await connection.execute(
                                'INSERT IGNORE INTO genres (tmdb_id, name) VALUES (?, ?)',
                                [genre.id, genre.name]
                            );
                            
                            const [genreRows] = await connection.execute(
                                'SELECT id FROM genres WHERE tmdb_id = ?',
                                [genre.id]
                            );
                            
                            if (genreRows.length > 0) {
                                await connection.execute(
                                    'INSERT IGNORE INTO movie_genres (movie_id, genre_id) VALUES (?, ?)',
                                    [movie.id, genreRows[0].id]
                                );
                            }
                        }
                    }
                    
                    // Update movie
                    await connection.execute(
                        `UPDATE movies SET 
                            description = ?, tmdb_rating = ?, tmdb_votes = ?,
                            runtime_minutes = ?, tagline = ?, poster_url = ?,
                            backdrop_url = ?, homepage_url = ?, status = ?,
                            original_language = ?, metadata_sync_status = ?,
                            last_metadata_sync = NOW()
                         WHERE id = ?`,
                        [
                            updates.description, updates.tmdb_rating, updates.tmdb_votes,
                            updates.runtime_minutes, updates.tagline, updates.poster_url,
                            updates.backdrop_url, updates.homepage_url, updates.status,
                            updates.original_language, updates.metadata_sync_status, movie.id
                        ]
                    );
                    
                    console.log(`  ✓ Rating: ${updates.tmdb_rating}/10 | Runtime: ${updates.runtime_minutes}min`);
                    synced++;
                } else {
                    console.log(`  ✗ Invalid TMDB response`);
                    errors++;
                }
                
            } catch (err) {
                console.log(`  ✗ Error: ${err.message}`);
                await connection.execute(
                    "UPDATE movies SET metadata_sync_status = 'error' WHERE id = ?",
                    [movie.id]
                );
                errors++;
            }
            
            await new Promise(r => setTimeout(r, 250));
        }
        
        console.log(`\n✅ Synced ${synced} movies, ${errors} errors`);
        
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
    const limit = parseInt(params.limit) || 50;
    
    switch (mode) {
        case 'analyze':
            await analyzeGaps();
            break;
            
        case 'fix-ids':
            if (!params['tmdb-key']) {
                console.error('Error: TMDB API key required (--tmdb-key=XXX)');
                process.exit(1);
            }
            await fixMissingIds(params['tmdb-key'], limit);
            break;
            
        case 'fix-ratings':
            if (!params['omdb-key']) {
                console.error('Error: OMDB API key required (--omdb-key=XXX)');
                process.exit(1);
            }
            await fixRatings(params['omdb-key'], limit);
            break;
            
        case 'verify-youtube':
            await verifyYouTubeWithBrowser(limit);
            break;
            
        case 'sync-tmdb':
            if (!params['tmdb-key']) {
                console.error('Error: TMDB API key required (--tmdb-key=XXX)');
                process.exit(1);
            }
            await syncTMDBMetadata(params['tmdb-key'], limit);
            break;
            
        case 'verify-all':
            if (!params['tmdb-key']) {
                console.error('Error: TMDB API key required (--tmdb-key=XXX)');
                process.exit(1);
            }
            console.log('Running comprehensive verification...\n');
            await analyzeGaps();
            await fixMissingIds(params['tmdb-key'], limit);
            await syncTMDBMetadata(params['tmdb-key'], limit);
            if (params['omdb-key']) {
                await fixRatings(params['omdb-key'], limit);
            }
            await verifyYouTubeWithBrowser(Math.min(limit, 20));
            break;
            
        case 'help':
        default:
            console.log(`
Database Gap Fixer - Comprehensive repair tool

Usage:
  node fix_database_gaps.js --mode=<MODE> [options]

Modes:
  analyze              Show detailed gap analysis
  fix-ids              Find and add missing TMDB/IMDB IDs
  fix-ratings          Fetch missing ratings from OMDB
  sync-tmdb            Sync metadata from TMDB
  verify-youtube       Verify YouTube trailers with browser
  verify-all           Run all verification steps

Options:
  --limit=N            Process N items (default: 50)
  --tmdb-key=KEY       TMDB API key
  --omdb-key=KEY       OMDB API key

Examples:
  # Analyze gaps
  node fix_database_gaps.js --mode=analyze

  # Fix missing IDs
  node fix_database_gaps.js --mode=fix-ids --tmdb-key=XXX --limit=100

  # Full verification
  node fix_database_gaps.js --mode=verify-all --tmdb-key=XXX --omdb-key=YYY
            `);
    }
    
    process.exit(0);
}

main().catch(err => {
    console.error('Fatal error:', err);
    process.exit(1);
});
