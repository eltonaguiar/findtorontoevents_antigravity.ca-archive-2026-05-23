/**
 * Streaming Platform Availability Checker
 * Fetches where movies/shows are available to stream/rent/buy
 * Uses TMDB's watch/providers data and JustWatch integration
 * 
 * Usage:
 *   node check_streaming.js --api-key=TMDB_KEY --movie-id=123
 *   node check_streaming.js --api-key=TMDB_KEY --limit=100
 *   node check_streaming.js --api-key=TMDB_KEY --region=CA
 */

const mysql = require('mysql2/promise');
const https = require('https');

const DB_CONFIG = {
    host: process.env.DB_HOST || 'mysql.50webs.com',
    user: process.env.DB_USER || 'ejaguiar1_tvmoviestrailers',
    password: process.env.DB_PASSWORD || 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD',
    database: process.env.DB_NAME || 'ejaguiar1_tvmoviestrailers'
};

// TMDB Provider ID to our platform mapping
// These are TMDB provider IDs for US region
const PROVIDER_MAPPING = {
    8:   { name: 'netflix', display: 'Netflix' },
    9:   { name: 'amazon_prime', display: 'Amazon Prime Video' },
    15:  { name: 'hulu', display: 'Hulu' },
    337: { name: 'disney_plus', display: 'Disney+' },
    384: { name: 'hbo_max', display: 'Max (HBO Max)' },
    531: { name: 'paramount_plus', display: 'Paramount+' },
    350: { name: 'apple_tv', display: 'Apple TV+' },
    386: { name: 'peacock', display: 'Peacock' },
    387: { name: 'peacock', display: 'Peacock Premium' },
    219: { name: 'youtube_movies', display: 'YouTube Movies' },
    2:   { name: 'apple_tv', display: 'Apple TV / iTunes' },
    3:   { name: 'google_play', display: 'Google Play Movies' },
    7:   { name: 'vudu', display: 'Vudu' },
    283: { name: 'crackle', display: 'Crackle' },
    73:  { name: 'tubi', display: 'Tubi' },
    300: { name: 'pluto_tv', display: 'Pluto TV' },
    294: { name: 'roku_channel', display: 'The Roku Channel' },
    203: { name: 'shudder', display: 'Shudder' },
    258: { name: 'criterion_channel', display: 'Criterion Channel' },
    99:  { name: 'mubi', display: 'Mubi' },
    43:  { name: 'starz', display: 'Starz' },
    37:  { name: 'showtime', display: 'Showtime' },
    526: { name: 'amc_plus', display: 'AMC+' },
    510: { name: 'discovery_plus', display: 'Discovery+' },
    453: { name: 'espn_plus', display: 'ESPN+' },
    283: { name: 'crunchyroll', display: 'Crunchyroll' },
    190: { name: 'curiosity_stream', display: 'Curiosity Stream' },
    521: { name: 'hallmark_movies_now', display: 'Hallmark Movies Now' },
    258: { name: 'criterion', display: 'Criterion Channel' },
    475: { name: 'fubo_tv', display: 'FuboTV' },
    489: { name: 'directv', display: 'DirecTV Stream' },
    80:  { name: 'sling_tv', display: 'Sling TV' },
    191: { name: 'kanopy', display: 'Kanopy' },
    274: { name: 'hoopla', display: 'Hoopla' },
    233: { name: 'pantaya', display: 'Pantaya' },
    538: { name: 'vix', display: 'ViX' },
    87:  { name: 'acorn_tv', display: 'Acorn TV' },
    151: { name: 'britbox', display: 'BritBox' },
    372: { name: 'epix', display: 'MGM+' },
    257: { name: 'fandor', display: 'Fandor' },
    270: { name: 'magellan', display: 'MagellanTV' },
    289: { name: 'spectrum', display: 'Spectrum On Demand' },
    365: { name: 'tnt', display: 'TNT' },
    359: { name: 'tbs', display: 'TBS' },
    352: { name: 'trutv', display: 'truTV' },
    182: { name: 'wwe_network', display: 'WWE Network' },
    187: { name: 'youtube_premium', display: 'YouTube Premium' },
    188: { name: 'youtube_free', display: 'YouTube (Free)' },
};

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

const rateLimiter = new RateLimiter(4);

async function fetchJSON(url) {
    await rateLimiter.wait();
    
    return new Promise((resolve, reject) => {
        https.get(url, { timeout: 30000 }, (res) => {
            let data = '';
            res.on('data', chunk => data += chunk);
            res.on('end', () => {
                try {
                    resolve(JSON.parse(data));
                } catch (e) {
                    reject(new Error(`Invalid JSON: ${e.message}`));
                }
            });
        }).on('error', reject);
    });
}

async function tmdbRequest(endpoint, apiKey, params = {}) {
    const queryParams = new URLSearchParams({ api_key: apiKey, ...params });
    const url = `https://api.themoviedb.org/3/${endpoint}?${queryParams}`;
    return fetchJSON(url);
}

async function getWatchProviders(movieId, movieType, apiKey, region = 'US') {
    const endpoint = movieType === 'tv' || movieType === 'tv_series' 
        ? `tv/${movieId}/watch/providers` 
        : `movie/${movieId}/watch/providers`;
    
    try {
        const data = await tmdbRequest(endpoint, apiKey);
        return data.results?.[region] || null;
    } catch (error) {
        console.error(`  Error fetching providers: ${error.message}`);
        return null;
    }
}

async function upsertStreamingProvider(connection, movieId, providerData, availabilityType, region) {
    const mapping = PROVIDER_MAPPING[providerData.provider_id];
    
    if (!mapping) {
        // Unknown provider - add it dynamically
        console.log(`    New provider found: ${providerData.provider_name} (ID: ${providerData.provider_id})`);
    }
    
    const providerName = mapping?.name || providerData.provider_name.toLowerCase().replace(/[^a-z0-9]/g, '_');
    const displayName = mapping?.display || providerData.provider_name;
    
    // Get or create platform
    const [platformRows] = await connection.execute(
        'SELECT id FROM streaming_platforms WHERE name = ?',
        [providerName]
    );
    
    let platformId;
    if (platformRows.length === 0) {
        // Create new platform
        const logoUrl = providerData.logo_path 
            ? `https://image.tmdb.org/t/p/original${providerData.logo_path}` 
            : null;
        
        const [result] = await connection.execute(
            'INSERT INTO streaming_platforms (name, display_name, logo_url, region, is_active) VALUES (?, ?, ?, ?, TRUE)',
            [providerName, displayName, logoUrl, region]
        );
        platformId = result.insertId;
    } else {
        platformId = platformRows[0].id;
    }
    
    // Build link URL
    let linkUrl = null;
    if (providerData.link) {
        linkUrl = providerData.link;
    } else {
        // Generate link based on platform
        const baseUrls = {
            'netflix': `https://www.netflix.com/search?q=`,
            'hulu': `https://www.hulu.com/search?q=`,
            'amazon_prime': `https://www.amazon.com/s?k=`,
            'disney_plus': `https://www.disneyplus.com/search?q=`,
            'hbo_max': `https://www.max.com/search?q=`,
            'paramount_plus': `https://www.paramountplus.com/search/#/?q=`,
            'apple_tv': `https://tv.apple.com/search?term=`,
            'peacock': `https://www.peacocktv.com/watch/search?q=`,
            'youtube_movies': `https://www.youtube.com/results?search_query=`,
        };
        
        const baseUrl = baseUrls[providerName];
        if (baseUrl) {
            // We'll need to fetch the movie title separately
            const [movieRows] = await connection.execute(
                'SELECT title FROM movies WHERE id = ?',
                [movieId]
            );
            if (movieRows.length > 0) {
                linkUrl = baseUrl + encodeURIComponent(movieRows[0].title);
            }
        }
    }
    
    // Insert or update availability
    await connection.execute(`
        INSERT INTO movie_streaming_platforms 
        (movie_id, platform_id, availability_type, link_url, region, last_checked, is_available)
        VALUES (?, ?, ?, ?, ?, NOW(), TRUE)
        ON DUPLICATE KEY UPDATE 
        link_url = VALUES(link_url),
        last_checked = NOW(),
        is_available = TRUE
    `, [movieId, platformId, availabilityType, linkUrl, region]);
}

async function checkStreamingAvailability(apiKey, options = {}) {
    const limit = options.limit || 100;
    const region = options.region || 'US';
    const specificMovieId = options.movieId;
    
    console.log(`\n=== CHECKING STREAMING AVAILABILITY (${region}) ===\n`);
    
    const connection = await mysql.createConnection(DB_CONFIG);
    
    try {
        let movies;
        
        if (specificMovieId) {
            const [rows] = await connection.execute(`
                SELECT id, title, type, tmdb_id
                FROM movies
                WHERE id = ?
            `, [specificMovieId]);
            movies = rows;
        } else {
            const [rows] = await connection.execute(`
                SELECT m.id, m.title, m.type, m.tmdb_id
                FROM movies m
                LEFT JOIN movie_streaming_platforms msp ON m.id = msp.movie_id AND msp.region = ?
                WHERE m.tmdb_id IS NOT NULL
                  AND (msp.last_checked IS NULL OR msp.last_checked < DATE_SUB(NOW(), INTERVAL 7 DAY))
                GROUP BY m.id
                ORDER BY m.id ASC
                LIMIT ?
            `, [region, limit]);
            movies = rows;
        }
        
        console.log(`Found ${movies.length} movies to check\n`);
        
        let processed = 0;
        let updated = 0;
        let errors = 0;
        let skipped = 0;
        
        // Track provider statistics
        const providerStats = {};
        
        for (const movie of movies) {
            processed++;
            console.log(`[${processed}/${movies.length}] ${movie.title}`);
            
            if (!movie.tmdb_id) {
                console.log(`  ⚠ No TMDB ID, skipping`);
                skipped++;
                continue;
            }
            
            try {
                // First, mark existing entries for this region as unavailable (we'll re-add active ones)
                await connection.execute(`
                    UPDATE movie_streaming_platforms 
                    SET is_available = FALSE 
                    WHERE movie_id = ? AND region = ?
                `, [movie.id, region]);
                
                // Fetch providers from TMDB
                const providers = await getWatchProviders(movie.tmdb_id, movie.type, apiKey, region);
                
                if (!providers) {
                    console.log(`  ℹ No streaming data available for ${region}`);
                    continue;
                }
                
                let addedCount = 0;
                
                // Process subscription/streaming (flatrate)
                if (providers.flatrate && providers.flatrate.length > 0) {
                    for (const provider of providers.flatrate) {
                        await upsertStreamingProvider(connection, movie.id, provider, 'subscription', region);
                        addedCount++;
                        
                        // Track stats
                        const name = PROVIDER_MAPPING[provider.provider_id]?.display || provider.provider_name;
                        providerStats[name] = (providerStats[name] || 0) + 1;
                    }
                }
                
                // Process rent options
                if (providers.rent && providers.rent.length > 0) {
                    for (const provider of providers.rent.slice(0, 3)) { // Top 3
                        await upsertStreamingProvider(connection, movie.id, provider, 'rent', region);
                        addedCount++;
                    }
                }
                
                // Process buy options
                if (providers.buy && providers.buy.length > 0) {
                    for (const provider of providers.buy.slice(0, 3)) { // Top 3
                        await upsertStreamingProvider(connection, movie.id, provider, 'buy', region);
                        addedCount++;
                    }
                }
                
                // Process free with ads
                if (providers.ads && providers.ads.length > 0) {
                    for (const provider of providers.ads) {
                        await upsertStreamingProvider(connection, movie.id, provider, 'ads', region);
                        addedCount++;
                    }
                }
                
                if (addedCount > 0) {
                    console.log(`  ✓ Found on ${addedCount} platform(s)`);
                    updated++;
                } else {
                    console.log(`  ℹ Not available on any tracked platforms`);
                }
                
            } catch (error) {
                console.log(`  ✗ Error: ${error.message}`);
                errors++;
            }
            
            // Small delay
            await new Promise(r => setTimeout(r, 250));
        }
        
        console.log(`\n=== STREAMING CHECK COMPLETE ===`);
        console.log(`Processed: ${processed}`);
        console.log(`Updated: ${updated}`);
        console.log(`Errors: ${errors}`);
        console.log(`Skipped: ${skipped}`);
        
        if (Object.keys(providerStats).length > 0) {
            console.log(`\n=== TOP PLATFORMS ===`);
            const sorted = Object.entries(providerStats)
                .sort((a, b) => b[1] - a[1])
                .slice(0, 10);
            for (const [name, count] of sorted) {
                console.log(`  ${name}: ${count} titles`);
            }
        }
        
    } finally {
        await connection.end();
    }
}

async function generateStreamingReport() {
    console.log('\n=== GENERATING STREAMING AVAILABILITY REPORT ===\n');
    
    const connection = await mysql.createConnection(DB_CONFIG);
    
    try {
        // Get overall stats
        const [stats] = await connection.execute(`
            SELECT 
                COUNT(DISTINCT m.id) as total_movies,
                COUNT(DISTINCT CASE WHEN msp.movie_id IS NOT NULL THEN m.id END) as with_streaming
            FROM movies m
            LEFT JOIN movie_streaming_platforms msp ON m.id = msp.movie_id AND msp.is_available = TRUE
        `);
        
        // Get by platform
        const [platformStats] = await connection.execute(`
            SELECT 
                sp.display_name,
                sp.name,
                COUNT(DISTINCT msp.movie_id) as movie_count,
                msp.availability_type
            FROM streaming_platforms sp
            JOIN movie_streaming_platforms msp ON sp.id = msp.platform_id
            WHERE msp.is_available = TRUE
            GROUP BY sp.id, msp.availability_type
            ORDER BY movie_count DESC
        `);
        
        // Get recent additions
        const [recent] = await connection.execute(`
            SELECT m.title, sp.display_name, msp.availability_type, msp.last_checked
            FROM movie_streaming_platforms msp
            JOIN movies m ON msp.movie_id = m.id
            JOIN streaming_platforms sp ON msp.platform_id = sp.id
            WHERE msp.last_checked > DATE_SUB(NOW(), INTERVAL 24 HOUR)
            ORDER BY msp.last_checked DESC
            LIMIT 20
        `);
        
        console.log('OVERALL STATS');
        console.log(`  Total movies: ${stats[0].total_movies}`);
        console.log(`  With streaming data: ${stats[0].with_streaming}`);
        console.log(`  Coverage: ${((stats[0].with_streaming / stats[0].total_movies) * 100).toFixed(1)}%`);
        console.log('');
        
        console.log('PLATFORM BREAKDOWN');
        const grouped = {};
        for (const row of platformStats) {
            if (!grouped[row.display_name]) {
                grouped[row.display_name] = {};
            }
            grouped[row.display_name][row.availability_type] = row.movie_count;
        }
        
        for (const [platform, types] of Object.entries(grouped)) {
            const total = Object.values(types).reduce((a, b) => a + b, 0);
            const typesStr = Object.entries(types)
                .map(([type, count]) => `${type}: ${count}`)
                .join(', ');
            console.log(`  ${platform}: ${total} (${typesStr})`);
        }
        
        if (recent.length > 0) {
            console.log('\nRECENTLY UPDATED (Last 24h)');
            for (const row of recent.slice(0, 10)) {
                console.log(`  ${row.title} - ${row.display_name} (${row.availability_type})`);
            }
        }
        
    } finally {
        await connection.end();
    }
}

async function main() {
    const args = process.argv.slice(2);
    const params = {};
    
    args.forEach(arg => {
        if (arg.startsWith('--')) {
            const [key, value] = arg.slice(2).split('=');
            params[key] = value || true;
        }
    });
    
    if (params.help || (!params['api-key'] && !params.report)) {
        console.log(`
Streaming Platform Availability Checker

Usage:
  node check_streaming.js --api-key=TMDB_KEY [options]

Options:
  --api-key=KEY       TMDB API key (required unless using --report)
  --movie-id=ID       Check specific movie only
  --limit=N           Process N movies (default: 100)
  --region=CODE       Region code (default: US, options: US, CA, UK, etc.)
  --report            Generate availability report only (no API calls)
  --help              Show this help

Examples:
  # Check 100 movies for US streaming availability
  node check_streaming.js --api-key=abc123 --limit=100

  # Check specific movie
  node check_streaming.js --api-key=abc123 --movie-id=456

  # Check Canadian availability
  node check_streaming.js --api-key=abc123 --region=CA --limit=50

  # Generate report
  node check_streaming.js --report
        `);
        process.exit(0);
    }
    
    if (params.report) {
        await generateStreamingReport();
    } else {
        await checkStreamingAvailability(params['api-key'], {
            limit: parseInt(params.limit) || 100,
            region: params.region || 'US',
            movieId: params['movie-id']
        });
    }
    
    process.exit(0);
}

main().catch(err => {
    console.error('Error:', err);
    process.exit(1);
});
