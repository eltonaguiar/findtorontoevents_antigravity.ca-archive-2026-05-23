/**
 * Movies Database Validation Report
 * Comprehensive data integrity check for ejaguiar1_tvmoviestrailers database
 * 
 * Usage: node validate_movies_db.js
 */

const mysql = require('mysql2/promise');

const DB_CONFIG = {
    host: 'mysql.50webs.com',
    user: 'ejaguiar1_tvmoviestrailers',
    password: 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD',
    database: 'ejaguiar1_tvmoviestrailers'
};

async function runValidation() {
    console.log('='.repeat(80));
    console.log('                    MOVIES DATABASE VALIDATION REPORT');
    console.log('='.repeat(80));
    console.log(`Generated: ${new Date().toISOString()}`);
    console.log(`Database: ${DB_CONFIG.database}`);
    console.log(`Host: ${DB_CONFIG.host}`);
    console.log('='.repeat(80));
    console.log();

    let connection;
    try {
        connection = await mysql.createConnection(DB_CONFIG);
        console.log('✓ Database connection successful\n');
    } catch (err) {
        console.error('✗ Connection failed:', err.message);
        process.exit(1);
    }

    // Store results for summary
    const results = {
        timestamp: new Date().toISOString(),
        database: DB_CONFIG.database,
        table: 'movies',
        tables: [],
        totalRows: 0,
        missingData: {},
        dataQuality: {},
        sampleIssues: []
    };

    // =========================================================================
    // 1. TABLE STRUCTURE ANALYSIS
    // =========================================================================
    console.log('\n📋 TABLE STRUCTURE');
    console.log('-'.repeat(80));

    const [tables] = await connection.query('SHOW TABLES');
    const tableNames = tables.map(t => Object.values(t)[0]);
    results.tables = tableNames;
    console.log('Tables found:', tableNames.join(', '));
    console.log();

    // Get movies table columns
    const [columns] = await connection.query('DESCRIBE movies');
    console.log('Movies Table Columns:');
    const columnInfo = {};
    for (const col of columns) {
        console.log(`  ${col.Field.padEnd(20)} ${col.Type.padEnd(15)} ${col.Null === 'YES' ? 'NULL' : 'NOT NULL'}`);
        columnInfo[col.Field] = col;
    }

    // =========================================================================
    // 2. BASIC COUNTS
    // =========================================================================
    console.log('\n\n📊 BASIC STATISTICS');
    console.log('-'.repeat(80));

    const [[totalResult]] = await connection.query('SELECT COUNT(*) as total FROM movies');
    const totalMovies = totalResult.total;
    results.totalRows = totalMovies;
    console.log(`Total Records in 'movies' table: ${totalMovies.toLocaleString()}`);

    // Breakdown by type
    const [typeBreakdown] = await connection.query(`
        SELECT COALESCE(type, 'NULL') as type, COUNT(*) as count
        FROM movies GROUP BY type
    `);
    console.log('\nBreakdown by Type:');
    for (const row of typeBreakdown) {
        console.log(`  - ${(row.type || 'NULL').padEnd(15)}: ${row.count}`);
    }

    // =========================================================================
    // 3. MISSING TMDB IDs
    // =========================================================================
    console.log('\n\n🆔 MISSING TMDB IDs');
    console.log('-'.repeat(80));

    const [[missingTmdbResult]] = await connection.query(`
        SELECT COUNT(*) as count FROM movies WHERE tmdb_id IS NULL OR tmdb_id = ''
    `);
    const missingTmdb = missingTmdbResult.count;
    const missingTmdbPct = totalMovies > 0 ? ((missingTmdb / totalMovies) * 100).toFixed(2) : 0;
    results.missingData.tmdb_id = missingTmdb;
    console.log(`Records without TMDB ID: ${missingTmdb} (${missingTmdbPct}%)`);

    // Sample records without TMDB ID
    const [sampleNoTmdb] = await connection.query(`
        SELECT id, title, release_year, type
        FROM movies WHERE tmdb_id IS NULL OR tmdb_id = ''
        LIMIT 5
    `);

    if (sampleNoTmdb.length > 0) {
        console.log('\nSample records without TMDB ID:');
        for (const row of sampleNoTmdb) {
            console.log(`  ID ${row.id}: "${row.title}" (${row.release_year ?? 'N/A'}, ${row.type ?? 'N/A'})`);
            results.sampleIssues.push({
                id: row.id,
                title: row.title,
                issue: 'Missing TMDB ID',
                details: `Year: ${row.release_year ?? 'N/A'}, Type: ${row.type ?? 'N/A'}`
            });
        }
    }

    // =========================================================================
    // 4. MISSING IMDB IDs
    // =========================================================================
    console.log('\n\n🎬 MISSING IMDB IDs');
    console.log('-'.repeat(80));

    const [[missingImdbResult]] = await connection.query(`
        SELECT COUNT(*) as count FROM movies WHERE imdb_id IS NULL OR imdb_id = ''
    `);
    const missingImdb = missingImdbResult.count;
    const missingImdbPct = totalMovies > 0 ? ((missingImdb / totalMovies) * 100).toFixed(2) : 0;
    results.missingData.imdb_id = missingImdb;
    console.log(`Records without IMDB ID: ${missingImdb} (${missingImdbPct}%)`);

    // Sample records without IMDB ID
    const [sampleNoImdb] = await connection.query(`
        SELECT id, title, release_year, type
        FROM movies WHERE imdb_id IS NULL OR imdb_id = ''
        LIMIT 5
    `);

    if (sampleNoImdb.length > 0) {
        console.log('\nSample records without IMDB ID:');
        for (const row of sampleNoImdb) {
            console.log(`  ID ${row.id}: "${row.title}" (${row.release_year ?? 'N/A'}, ${row.type ?? 'N/A'})`);
        }
    }

    // =========================================================================
    // 5. MISSING RATINGS
    // =========================================================================
    console.log('\n\n⭐ MISSING RATINGS');
    console.log('-'.repeat(80));

    const [[missingRatingResult]] = await connection.query(`
        SELECT COUNT(*) as count FROM movies WHERE imdb_rating IS NULL
    `);
    const missingRating = missingRatingResult.count;
    const missingRatingPct = totalMovies > 0 ? ((missingRating / totalMovies) * 100).toFixed(2) : 0;
    results.missingData.rating = missingRating;
    console.log(`Records without IMDB Rating: ${missingRating} (${missingRatingPct}%)`);

    // Check for TMDB rating
    let hasTmdbRating = 'tmdb_rating' in columnInfo;
    if (hasTmdbRating) {
        const [[missingTmdbRatingResult]] = await connection.query(`
            SELECT COUNT(*) as count FROM movies WHERE tmdb_rating IS NULL
        `);
        console.log(`Records without TMDB Rating: ${missingTmdbRatingResult.count}`);
    }

    // Rating statistics
    const [[ratingStats]] = await connection.query(`
        SELECT MIN(imdb_rating) as min_rating, MAX(imdb_rating) as max_rating, AVG(imdb_rating) as avg_rating
        FROM movies WHERE imdb_rating IS NOT NULL
    `);
    console.log('\nRating Statistics (for records with ratings):');
    console.log(`  Min: ${ratingStats.min_rating ?? 'N/A'}`);
    console.log(`  Max: ${ratingStats.max_rating ?? 'N/A'}`);
    console.log(`  Avg: ${ratingStats.avg_rating ? parseFloat(ratingStats.avg_rating).toFixed(2) : 'N/A'}`);

    // =========================================================================
    // 6. MISSING POSTER PATHS
    // =========================================================================
    console.log('\n\n🖼️  MISSING POSTER PATHS');
    console.log('-'.repeat(80));

    const posterColumns = ['poster_url', 'poster_path', 'poster'];
    let posterColumn = null;
    for (const col of posterColumns) {
        if (col in columnInfo) {
            posterColumn = col;
            break;
        }
    }

    if (posterColumn) {
        const [[missingPosterResult]] = await connection.query(`
            SELECT COUNT(*) as count FROM movies WHERE ${posterColumn} IS NULL OR ${posterColumn} = ''
        `);
        const missingPoster = missingPosterResult.count;
        const missingPosterPct = totalMovies > 0 ? ((missingPoster / totalMovies) * 100).toFixed(2) : 0;
        results.missingData.poster = missingPoster;
        console.log(`Records without Poster (${posterColumn}): ${missingPoster} (${missingPosterPct}%)`);

        const [sampleNoPoster] = await connection.query(`
            SELECT id, title, release_year
            FROM movies WHERE ${posterColumn} IS NULL OR ${posterColumn} = ''
            LIMIT 5
        `);

        if (sampleNoPoster.length > 0) {
            console.log('\nSample records without poster:');
            for (const row of sampleNoPoster) {
                console.log(`  ID ${row.id}: "${row.title}" (${row.release_year ?? 'N/A'})`);
            }
        }
    } else {
        console.log('No poster column found in movies table');
        results.missingData.poster = null;
    }

    // =========================================================================
    // 7. MISSING RELEASE DATES
    // =========================================================================
    console.log('\n\n📅 MISSING RELEASE DATES');
    console.log('-'.repeat(80));

    const [[missingYearResult]] = await connection.query(`
        SELECT COUNT(*) as count FROM movies WHERE release_year IS NULL
    `);
    const missingYear = missingYearResult.count;
    const missingYearPct = totalMovies > 0 ? ((missingYear / totalMovies) * 100).toFixed(2) : 0;
    results.missingData.release_year = missingYear;
    console.log(`Records without Release Year: ${missingYear} (${missingYearPct}%)`);

    if ('release_date' in columnInfo) {
        const [[missingDateResult]] = await connection.query(`
            SELECT COUNT(*) as count FROM movies WHERE release_date IS NULL
        `);
        console.log(`Records without Release Date: ${missingDateResult.count}`);
    }

    // =========================================================================
    // 8. MISSING OVERVIEW/DESCRIPTION
    // =========================================================================
    console.log('\n\n📝 MISSING DESCRIPTIONS');
    console.log('-'.repeat(80));

    const descColumns = ['description', 'overview', 'plot'];
    let descColumn = null;
    for (const col of descColumns) {
        if (col in columnInfo) {
            descColumn = col;
            break;
        }
    }

    if (descColumn) {
        const [[missingDescResult]] = await connection.query(`
            SELECT COUNT(*) as count FROM movies WHERE ${descColumn} IS NULL OR ${descColumn} = ''
        `);
        const missingDesc = missingDescResult.count;
        const missingDescPct = totalMovies > 0 ? ((missingDesc / totalMovies) * 100).toFixed(2) : 0;
        results.missingData.description = missingDesc;
        console.log(`Records without Description (${descColumn}): ${missingDesc} (${missingDescPct}%)`);
    } else {
        console.log('No description column found');
        results.missingData.description = null;
    }

    // =========================================================================
    // 9. BROKEN/NULL YOUTUBE TRAILER URLs
    // =========================================================================
    console.log('\n\n🎥 TRAILER/YOUTUBE URL ANALYSIS');
    console.log('-'.repeat(80));

    if (tableNames.includes('trailers')) {
        const [[totalTrailersResult]] = await connection.query('SELECT COUNT(*) as count FROM trailers');
        const totalTrailers = totalTrailersResult.count;
        console.log(`Total trailers in 'trailers' table: ${totalTrailers}`);

        // Get trailer columns
        const [trailerCols] = await connection.query('DESCRIBE trailers');
        const trailerColNames = trailerCols.map(c => c.Field);

        if (trailerColNames.includes('youtube_id')) {
            const [[missingYoutubeResult]] = await connection.query(`
                SELECT COUNT(*) as count FROM trailers WHERE youtube_id IS NULL OR youtube_id = ''
            `);
            const missingYoutubeId = missingYoutubeResult.count;
            results.missingData.youtube_trailers = missingYoutubeId;
            console.log(`Trailers without YouTube ID: ${missingYoutubeId}`);

            const [sampleBrokenTrailers] = await connection.query(`
                SELECT t.id, t.movie_id, t.youtube_id, m.title
                FROM trailers t
                LEFT JOIN movies m ON t.movie_id = m.id
                WHERE t.youtube_id IS NULL OR t.youtube_id = ''
                LIMIT 5
            `);

            if (sampleBrokenTrailers.length > 0) {
                console.log('\nSample trailers without YouTube ID:');
                for (const row of sampleBrokenTrailers) {
                    console.log(`  Trailer ID ${row.id} (Movie: ${row.title ?? 'Unknown'}): youtube_id=${row.youtube_id ?? 'NULL'}`);
                }
            }
        }

        // Movies without any trailers
        const [[noTrailersResult]] = await connection.query(`
            SELECT COUNT(*) as count FROM movies m
            WHERE NOT EXISTS (SELECT 1 FROM trailers t WHERE t.movie_id = m.id)
        `);
        const moviesWithoutTrailers = noTrailersResult.count;
        results.missingData.movies_without_trailers = moviesWithoutTrailers;
        console.log(`\nMovies without any trailers: ${moviesWithoutTrailers}`);
    } else {
        console.log("No 'trailers' table found");
    }

    // =========================================================================
    // 10. MISSING STREAMING PROVIDER INFO
    // =========================================================================
    console.log('\n\n📺 STREAMING PROVIDER ANALYSIS');
    console.log('-'.repeat(80));

    if (tableNames.includes('streaming_platforms') && tableNames.includes('movie_streaming_platforms')) {
        const [[totalPlatformsResult]] = await connection.query('SELECT COUNT(*) as count FROM streaming_platforms');
        const totalPlatforms = totalPlatformsResult.count;
        console.log(`Total streaming platforms: ${totalPlatforms}`);

        // List platforms
        const [platforms] = await connection.query(`
            SELECT id, name, display_name FROM streaming_platforms ORDER BY id
        `);

        console.log('\nAvailable platforms:');
        for (const p of platforms) {
            console.log(`  ID ${p.id}: ${p.display_name ?? p.name} (${p.name})`);
        }

        // Movies with platform data
        const [[withPlatformsResult]] = await connection.query(`
            SELECT COUNT(DISTINCT movie_id) as count FROM movie_streaming_platforms
        `);
        const moviesWithPlatforms = withPlatformsResult.count;
        const moviesWithoutPlatforms = totalMovies - moviesWithPlatforms;
        const platformCoverage = totalMovies > 0 ? ((moviesWithPlatforms / totalMovies) * 100).toFixed(2) : 0;
        results.missingData.streaming_data = moviesWithoutPlatforms;

        console.log(`\nMovies with streaming data: ${moviesWithPlatforms} (${platformCoverage}%)`);
        console.log(`Movies without streaming data: ${moviesWithoutPlatforms}`);

        // Movies by platform
        const [platformCounts] = await connection.query(`
            SELECT sp.display_name, COUNT(*) as movie_count
            FROM streaming_platforms sp
            JOIN movie_streaming_platforms msp ON sp.id = msp.platform_id
            WHERE msp.is_available = TRUE
            GROUP BY sp.id
            ORDER BY movie_count DESC
        `);

        console.log('\nMovies available by platform:');
        for (const row of platformCounts) {
            console.log(`  ${row.display_name.padEnd(20)}: ${row.movie_count} movies`);
        }
    } else {
        console.log('Streaming platform tables not found');
        results.missingData.streaming_data = null;
    }

    // =========================================================================
    // 11. DUPLICATE ENTRIES
    // =========================================================================
    console.log('\n\n🔍 DUPLICATE ENTRIES');
    console.log('-'.repeat(80));

    const [duplicates] = await connection.query(`
        SELECT title, release_year, COUNT(*) as count
        FROM movies
        GROUP BY title, release_year
        HAVING count > 1
        ORDER BY count DESC
        LIMIT 10
    `);

    results.dataQuality.duplicate_title_groups = duplicates.length;

    if (duplicates.length > 0) {
        console.log('Duplicate titles found (same title + year):');
        for (const dup of duplicates) {
            console.log(`  "${dup.title}" (${dup.release_year ?? 'N/A'}): ${dup.count} copies`);
        }
    } else {
        console.log('No duplicate titles found');
    }

    // Check for duplicate TMDB IDs
    const [dupTmdb] = await connection.query(`
        SELECT tmdb_id, COUNT(*) as count
        FROM movies
        WHERE tmdb_id IS NOT NULL
        GROUP BY tmdb_id
        HAVING count > 1
        LIMIT 10
    `);

    if (dupTmdb.length > 0) {
        console.log('\nDuplicate TMDB IDs found:');
        for (const dup of dupTmdb) {
            console.log(`  TMDB ID ${dup.tmdb_id}: ${dup.count} copies`);
        }
    }

    // =========================================================================
    // 12. INVALID DATA
    // =========================================================================
    console.log('\n\n⚠️  INVALID DATA CHECKS');
    console.log('-'.repeat(80));

    const currentYear = new Date().getFullYear();

    // Invalid years
    const [[invalidYearsResult]] = await connection.query(`
        SELECT COUNT(*) as count FROM movies 
        WHERE release_year IS NOT NULL 
        AND (release_year < 1900 OR release_year > ${currentYear + 5})
    `);
    const invalidYears = invalidYearsResult.count;
    results.dataQuality.invalid_years = invalidYears;
    console.log(`Movies with invalid release years: ${invalidYears}`);

    if (invalidYears > 0) {
        const [sampleInvalidYears] = await connection.query(`
            SELECT id, title, release_year
            FROM movies
            WHERE release_year IS NOT NULL 
            AND (release_year < 1900 OR release_year > ${currentYear + 5})
            LIMIT 5
        `);

        console.log('\nSample invalid years:');
        for (const row of sampleInvalidYears) {
            console.log(`  ID ${row.id}: "${row.title}" - Year: ${row.release_year}`);
            results.sampleIssues.push({
                id: row.id,
                title: row.title,
                issue: 'Invalid Release Year',
                details: `Year: ${row.release_year}`
            });
        }
    }

    // Invalid ratings
    const [[invalidRatingsResult]] = await connection.query(`
        SELECT COUNT(*) as count FROM movies 
        WHERE imdb_rating IS NOT NULL 
        AND (imdb_rating < 0 OR imdb_rating > 10)
    `);
    const invalidRatings = invalidRatingsResult.count;
    results.dataQuality.invalid_ratings = invalidRatings;
    console.log(`\nMovies with invalid ratings: ${invalidRatings}`);

    // =========================================================================
    // 13. SAMPLE OF 5 PROBLEMATIC RECORDS
    // =========================================================================
    console.log('\n\n🔧 SAMPLE OF PROBLEMATIC RECORDS');
    console.log('-'.repeat(80));

    const [problematicRecords] = await connection.query(`
        SELECT 
            id, title, release_year, tmdb_id, imdb_id, imdb_rating,
            ${descColumn ? descColumn : 'NULL as description'},
            ${posterColumn ? posterColumn : 'NULL as poster'}
        FROM movies
        WHERE (
            (tmdb_id IS NULL ? 1 : 0) +
            (imdb_id IS NULL OR imdb_id = '' ? 1 : 0) +
            (imdb_rating IS NULL ? 1 : 0) +
            (${descColumn ? `${descColumn} IS NULL OR ${descColumn} = ''` : '0'} ? 1 : 0) +
            (${posterColumn ? `${posterColumn} IS NULL OR ${posterColumn} = ''` : '0'} ? 1 : 0)
        ) >= 2
        ORDER BY release_year DESC
        LIMIT 5
    `);

    if (problematicRecords.length > 0) {
        console.log('Records with multiple missing fields:');
        for (const movie of problematicRecords) {
            const missing = [];
            if (!movie.tmdb_id) missing.push('TMDB ID');
            if (!movie.imdb_id) missing.push('IMDB ID');
            if (!movie.imdb_rating) missing.push('Rating');
            if (!movie.description) missing.push('Description');
            if (!movie.poster) missing.push('Poster');
            console.log(`  ID ${movie.id}: "${movie.title}" (${movie.release_year ?? 'N/A'})`);
            console.log(`      Missing: ${missing.join(', ')}`);
        }
    }

    // =========================================================================
    // 14. SUMMARY REPORT
    // =========================================================================
    console.log('\n\n');
    console.log('='.repeat(80));
    console.log('                              SUMMARY REPORT');
    console.log('='.repeat(80));
    console.log();

    console.log(`Table: movies`);
    console.log(`Total Rows: ${totalMovies.toLocaleString()}`);
    console.log();

    console.log('Missing Data Counts:');
    console.log(`  - No TMDB ID:           ${results.missingData.tmdb_id ?? 'N/A'} records`);
    console.log(`  - No IMDB ID:           ${results.missingData.imdb_id ?? 'N/A'} records`);
    console.log(`  - No Rating:            ${results.missingData.rating ?? 'N/A'} records`);
    console.log(`  - No Poster:            ${results.missingData.poster ?? 'N/A'} records`);
    console.log(`  - No Release Year:      ${results.missingData.release_year ?? 'N/A'} records`);
    console.log(`  - No Description:       ${results.missingData.description ?? 'N/A'} records`);
    console.log(`  - Broken YouTube URL:   ${results.missingData.youtube_trailers ?? 'N/A'} records`);
    console.log(`  - No Streaming Data:    ${results.missingData.streaming_data ?? 'N/A'} records`);
    console.log(`  - Invalid Years:        ${results.dataQuality.invalid_years ?? 'N/A'} records`);
    console.log(`  - Duplicate Titles:     ${results.dataQuality.duplicate_title_groups ?? 'N/A'} groups`);

    // =========================================================================
    // 15. SQL QUERIES USED
    // =========================================================================
    console.log('\n\n');
    console.log('='.repeat(80));
    console.log('                         SQL QUERIES USED');
    console.log('='.repeat(80));
    console.log();

    const queries = {
        'Table Structure': 'DESCRIBE movies',
        'Total Count': 'SELECT COUNT(*) FROM movies',
        'Missing TMDB IDs': "SELECT COUNT(*) FROM movies WHERE tmdb_id IS NULL OR tmdb_id = ''",
        'Missing IMDB IDs': "SELECT COUNT(*) FROM movies WHERE imdb_id IS NULL OR imdb_id = ''",
        'Missing Ratings': 'SELECT COUNT(*) FROM movies WHERE imdb_rating IS NULL',
        'Missing Posters': `SELECT COUNT(*) FROM movies WHERE ${posterColumn || 'poster_url'} IS NULL OR ${posterColumn || 'poster_url'} = ''`,
        'Missing Release Year': 'SELECT COUNT(*) FROM movies WHERE release_year IS NULL',
        'Missing Descriptions': `SELECT COUNT(*) FROM movies WHERE ${descColumn || 'description'} IS NULL OR ${descColumn || 'description'} = ''`,
        'Broken YouTube IDs': "SELECT COUNT(*) FROM trailers WHERE youtube_id IS NULL OR youtube_id = ''",
        'Movies w/o Trailers': 'SELECT COUNT(*) FROM movies m WHERE NOT EXISTS (SELECT 1 FROM trailers t WHERE t.movie_id = m.id)',
        'Duplicate Titles': 'SELECT title, release_year, COUNT(*) as count FROM movies GROUP BY title, release_year HAVING count > 1',
        'Invalid Years': `SELECT COUNT(*) FROM movies WHERE release_year IS NOT NULL AND (release_year < 1900 OR release_year > ${currentYear + 5})`,
        'Streaming Coverage': 'SELECT COUNT(DISTINCT movie_id) FROM movie_streaming_platforms'
    };

    for (const [name, query] of Object.entries(queries)) {
        console.log(`-- ${name}`);
        console.log(`${query};`);
        console.log();
    }

    console.log('='.repeat(80));
    console.log('                         END OF VALIDATION REPORT');
    console.log('='.repeat(80));

    // Output JSON summary
    console.log('\n\n--- JSON SUMMARY ---\n');
    console.log(JSON.stringify(results, null, 2));

    await connection.end();
}

runValidation().catch(err => {
    console.error('Error:', err);
    process.exit(1);
});
