/**
 * TV Series Database Validation Script
 * Validates data integrity in ejaguiar1_tvmoviestrailers database
 */

const mysql = require('mysql2/promise');

const DB_CONFIG = {
    host: 'mysql.50webs.com',
    user: 'ejaguiar1_tvmoviestrailers',
    password: 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD',
    database: 'ejaguiar1_tvmoviestrailers',
    charset: 'utf8mb4'
};

async function validateTVSeries() {
    let connection;
    const report = {
        timestamp: new Date().toISOString(),
        table: 'movies',
        filters: "type = 'tv'",
        totalRows: 0,
        missingData: {},
        sampleIssues: [],
        queries: []
    };

    try {
        console.log('Connecting to database...');
        connection = await mysql.createConnection(DB_CONFIG);
        console.log('Connected successfully!\n');

        // 1. Get table structure and TV series count
        console.log('=== TV Series Validation Report ===\n');
        
        const [tables] = await connection.execute('SHOW TABLES');
        console.log('Available tables:', tables.map(t => Object.values(t)[0]).join(', '));
        
        // Check if movies table exists
        const [totalResult] = await connection.execute(
            "SELECT COUNT(*) as total FROM movies WHERE type = 'tv'"
        );
        report.totalRows = totalResult[0].total;
        console.log(`\nTV Series Table: movies`);
        console.log(`Total TV Series Rows: ${report.totalRows}\n`);

        // 2. Check for missing TMDB IDs
        const [noTmdbResult] = await connection.execute(
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (tmdb_id IS NULL OR tmdb_id = '')"
        );
        report.missingData.noTmdbId = noTmdbResult[0].count;
        console.log(`No TMDB ID: ${noTmdbResult[0].count} records`);

        // 3. Check for missing IMDB IDs
        const [noImdbResult] = await connection.execute(
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (imdb_id IS NULL OR imdb_id = '')"
        );
        report.missingData.noImdbId = noImdbResult[0].count;
        console.log(`No IMDB ID: ${noImdbResult[0].count} records`);

        // 4. Check for missing ratings (vote_average)
        const [noRatingResult] = await connection.execute(
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (vote_average IS NULL OR vote_average = 0)"
        );
        report.missingData.noRating = noRatingResult[0].count;
        console.log(`No rating: ${noRatingResult[0].count} records`);

        // 5. Check for missing poster paths
        const [noPosterResult] = await connection.execute(
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (poster_path IS NULL OR poster_path = '')"
        );
        report.missingData.noPoster = noPosterResult[0].count;
        console.log(`No poster: ${noPosterResult[0].count} records`);

        // 6. Check for missing overview/descriptions
        const [noOverviewResult] = await connection.execute(
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (overview IS NULL OR overview = '' OR LENGTH(TRIM(overview)) < 10)"
        );
        report.missingData.noOverview = noOverviewResult[0].count;
        console.log(`No/Short overview: ${noOverviewResult[0].count} records`);

        // 7. Check for broken/null YouTube URLs in trailers
        const [brokenTrailerResult] = await connection.execute(
            `SELECT COUNT(DISTINCT t.movie_id) as count 
             FROM trailers t 
             JOIN movies m ON t.movie_id = m.id 
             WHERE m.type = 'tv' 
             AND (t.youtube_id IS NULL OR t.youtube_id = '' OR t.is_active = 0)`
        );
        report.missingData.brokenYoutube = brokenTrailerResult[0].count;
        console.log(`Broken/Null YouTube URL: ${brokenTrailerResult[0].count} records`);

        // 8. Check for TV series without any trailers
        const [noTrailersResult] = await connection.execute(
            `SELECT COUNT(*) as count FROM movies m 
             WHERE m.type = 'tv' 
             AND NOT EXISTS (
                 SELECT 1 FROM trailers t WHERE t.movie_id = m.id AND t.is_active = 1
             )`
        );
        report.missingData.noTrailers = noTrailersResult[0].count;
        console.log(`No active trailers: ${noTrailersResult[0].count} records`);

        // 9. Check for TV series without thumbnails
        const [noThumbnailsResult] = await connection.execute(
            `SELECT COUNT(*) as count FROM movies m 
             WHERE m.type = 'tv' 
             AND NOT EXISTS (
                 SELECT 1 FROM thumbnails th WHERE th.movie_id = m.id AND th.is_active = 1
             )`
        );
        report.missingData.noThumbnails = noThumbnailsResult[0].count;
        console.log(`No active thumbnails: ${noThumbnailsResult[0].count} records`);

        // 10. Check for duplicate titles
        const [duplicatesResult] = await connection.execute(
            `SELECT title, COUNT(*) as count 
             FROM movies 
             WHERE type = 'tv' 
             GROUP BY title 
             HAVING count > 1`
        );
        report.duplicateTitles = duplicatesResult.length;
        console.log(`Duplicate titles: ${duplicatesResult.length} titles`);

        // 11. Get sample of 5 problematic records
        console.log('\n=== Sample Problematic Records ===\n');
        
        const [problematicRecords] = await connection.execute(
            `SELECT 
                m.id,
                m.title,
                m.tmdb_id,
                m.imdb_id,
                m.vote_average,
                m.poster_path,
                m.overview,
                CASE WHEN m.tmdb_id IS NULL OR m.tmdb_id = '' THEN 'Missing TMDB ID ' ELSE '' END as issue1,
                CASE WHEN m.imdb_id IS NULL OR m.imdb_id = '' THEN 'Missing IMDB ID ' ELSE '' END as issue2,
                CASE WHEN m.vote_average IS NULL OR m.vote_average = 0 THEN 'Missing Rating ' ELSE '' END as issue3,
                CASE WHEN m.poster_path IS NULL OR m.poster_path = '' THEN 'Missing Poster ' ELSE '' END as issue4,
                CASE WHEN m.overview IS NULL OR m.overview = '' THEN 'Missing Overview ' ELSE '' END as issue5
             FROM movies m
             WHERE m.type = 'tv'
             AND (
                 m.tmdb_id IS NULL OR m.tmdb_id = '' OR
                 m.imdb_id IS NULL OR m.imdb_id = '' OR
                 m.vote_average IS NULL OR m.vote_average = 0 OR
                 m.poster_path IS NULL OR m.poster_path = '' OR
                 m.overview IS NULL OR m.overview = ''
             )
             LIMIT 5`
        );

        for (const record of problematicRecords) {
            const issues = (record.issue1 + record.issue2 + record.issue3 + record.issue4 + record.issue5).trim();
            report.sampleIssues.push({
                id: record.id,
                title: record.title,
                tmdb_id: record.tmdb_id,
                imdb_id: record.imdb_id,
                vote_average: record.vote_average,
                poster_path: record.poster_path ? 'Present' : 'Missing',
                overview: record.overview ? 'Present' : 'Missing',
                issues: issues
            });
            console.log(`ID ${record.id}: "${record.title}"`);
            console.log(`  Issues: ${issues}`);
            console.log();
        }

        // Store the queries used
        report.queries = [
            "SELECT COUNT(*) as total FROM movies WHERE type = 'tv'",
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (tmdb_id IS NULL OR tmdb_id = '')",
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (imdb_id IS NULL OR imdb_id = '')",
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (vote_average IS NULL OR vote_average = 0)",
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (poster_path IS NULL OR poster_path = '')",
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (overview IS NULL OR overview = '' OR LENGTH(TRIM(overview)) < 10)",
            `SELECT COUNT(DISTINCT t.movie_id) as count FROM trailers t JOIN movies m ON t.movie_id = m.id WHERE m.type = 'tv' AND (t.youtube_id IS NULL OR t.youtube_id = '' OR t.is_active = 0)`,
            `SELECT COUNT(*) as count FROM movies m WHERE m.type = 'tv' AND NOT EXISTS (SELECT 1 FROM trailers t WHERE t.movie_id = m.id AND t.is_active = 1)`,
            `SELECT COUNT(*) as count FROM movies m WHERE m.type = 'tv' AND NOT EXISTS (SELECT 1 FROM thumbnails th WHERE th.movie_id = m.id AND th.is_active = 1)`
        ];

        // Print summary
        console.log('=== Summary ===');
        console.log(`Total TV Series: ${report.totalRows}`);
        console.log(`Missing TMDB ID: ${report.missingData.noTmdbId} (${((report.missingData.noTmdbId / report.totalRows) * 100).toFixed(1)}%)`);
        console.log(`Missing IMDB ID: ${report.missingData.noImdbId} (${((report.missingData.noImdbId / report.totalRows) * 100).toFixed(1)}%)`);
        console.log(`Missing Rating: ${report.missingData.noRating} (${((report.missingData.noRating / report.totalRows) * 100).toFixed(1)}%)`);
        console.log(`Missing Poster: ${report.missingData.noPoster} (${((report.missingData.noPoster / report.totalRows) * 100).toFixed(1)}%)`);
        console.log(`Missing Overview: ${report.missingData.noOverview} (${((report.missingData.noOverview / report.totalRows) * 100).toFixed(1)}%)`);
        console.log(`Broken YouTube URLs: ${report.missingData.brokenYoutube}`);
        console.log(`No Active Trailers: ${report.missingData.noTrailers}`);
        console.log(`No Active Thumbnails: ${report.missingData.noThumbnails}`);
        console.log(`Duplicate Titles: ${report.duplicateTitles}`);

        // Save report to file
        const fs = require('fs');
        fs.writeFileSync('tv_series_validation_report.json', JSON.stringify(report, null, 2));
        console.log('\nDetailed report saved to: tv_series_validation_report.json');

    } catch (error) {
        console.error('Error:', error.message);
        process.exit(1);
    } finally {
        if (connection) {
            await connection.end();
            console.log('\nDatabase connection closed.');
        }
    }
}

validateTVSeries();
