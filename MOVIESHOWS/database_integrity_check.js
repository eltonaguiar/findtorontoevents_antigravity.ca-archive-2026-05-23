/**
 * Comprehensive Database Integrity Checker
 * Identifies all gaps and issues in the movies/shows database
 * 
 * Usage: node database_integrity_check.js [options]
 *   --detailed    Show detailed breakdown
 *   --fix         Attempt to fix issues automatically
 *   --export      Export results to JSON
 */

const mysql = require('mysql2/promise');
const fs = require('fs');

const DB_CONFIG = {
    host: 'mysql.50webs.com',
    user: 'ejaguiar1_tvmoviestrailers',
    password: 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD',
    database: 'ejaguiar1_tvmoviestrailers'
};

const args = process.argv.slice(2);
const detailed = args.includes('--detailed');
const fix = args.includes('--fix');
const exportJson = args.includes('--export');

async function runIntegrityCheck() {
    console.log('Connecting to database...');
    
    const connection = await mysql.createConnection(DB_CONFIG);
    console.log('✓ Database connected\n');
    
    const report = {
        timestamp: new Date().toISOString(),
        summary: {},
        issues: [],
        recommendations: []
    };
    
    console.log('╔════════════════════════════════════════════════════════════════╗');
    console.log('║           DATABASE INTEGRITY CHECK REPORT                      ║');
    console.log('╚════════════════════════════════════════════════════════════════╝\n');
    
    // ============================================================================
    // 1. BASIC COUNTS
    // ============================================================================
    console.log('📊 BASIC STATISTICS');
    console.log('-'.repeat(60));
    
    const [counts] = await connection.execute(`
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN type = 'movie' THEN 1 ELSE 0 END) as movies,
            SUM(CASE WHEN type = 'tv' OR type = 'tv_series' THEN 1 ELSE 0 END) as tv_series,
            SUM(CASE WHEN type IS NULL THEN 1 ELSE 0 END) as no_type
        FROM movies
    `);
    
    report.summary.total_records = counts[0].total;
    report.summary.movies = counts[0].movies;
    report.summary.tv_series = counts[0].tv_series;
    
    console.log(`Total Records:    ${counts[0].total}`);
    console.log(`  Movies:         ${counts[0].movies}`);
    console.log(`  TV Series:      ${counts[0].tv_series}`);
    if (counts[0].no_type > 0) {
        console.log(`  ⚠ No Type:      ${counts[0].no_type}`);
        report.issues.push({ type: 'missing_type', count: counts[0].no_type, severity: 'medium' });
    }
    console.log();
    
    // ============================================================================
    // 2. IDENTIFIER GAPS
    // ============================================================================
    console.log('🆔 IDENTIFIER ANALYSIS');
    console.log('-'.repeat(60));
    
    const [idAnalysis] = await connection.execute(`
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN tmdb_id IS NULL THEN 1 ELSE 0 END) as missing_tmdb,
            SUM(CASE WHEN imdb_id IS NULL OR imdb_id = '' THEN 1 ELSE 0 END) as missing_imdb,
            SUM(CASE WHEN tmdb_id IS NULL AND imdb_id IS NULL THEN 1 ELSE 0 END) as missing_both
        FROM movies
    `);
    
    const tmdb_pct = ((idAnalysis[0].missing_tmdb / idAnalysis[0].total) * 100).toFixed(1);
    const imdb_pct = ((idAnalysis[0].missing_imdb / idAnalysis[0].total) * 100).toFixed(1);
    
    console.log(`Missing TMDB ID:  ${idAnalysis[0].missing_tmdb} (${tmdb_pct}%)`);
    console.log(`Missing IMDB ID:  ${idAnalysis[0].missing_imdb} (${imdb_pct}%)`);
    console.log(`Missing Both:     ${idAnalysis[0].missing_both}`);
    
    report.summary.missing_tmdb = idAnalysis[0].missing_tmdb;
    report.summary.missing_imdb = idAnalysis[0].missing_imdb;
    
    if (idAnalysis[0].missing_tmdb > 0) {
        report.issues.push({
            type: 'missing_tmdb_ids',
            count: idAnalysis[0].missing_tmdb,
            severity: 'high',
            recommendation: 'Run enrich_metadata.js --mode=sync-tmdb'
        });
    }
    
    if (idAnalysis[0].missing_imdb > 0) {
        report.issues.push({
            type: 'missing_imdb_ids',
            count: idAnalysis[0].missing_imdb,
            severity: 'medium',
            recommendation: 'Use TMDB external IDs to fetch IMDB IDs'
        });
    }
    console.log();
    
    // ============================================================================
    // 3. RATING GAPS
    // ============================================================================
    console.log('⭐ RATING ANALYSIS');
    console.log('-'.repeat(60));
    
    const [ratingAnalysis] = await connection.execute(`
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN imdb_rating IS NULL THEN 1 ELSE 0 END) as missing_imdb_rating,
            SUM(CASE WHEN tmdb_rating IS NULL THEN 1 ELSE 0 END) as missing_tmdb_rating,
            AVG(imdb_rating) as avg_imdb,
            MAX(imdb_rating) as max_imdb,
            MIN(imdb_rating) as min_imdb
        FROM movies
    `);
    
    console.log(`Missing IMDB Rating:     ${ratingAnalysis[0].missing_imdb_rating}`);
    console.log(`Missing TMDB Rating:     ${ratingAnalysis[0].missing_tmdb_rating}`);
    console.log();
    console.log('IMDB Rating Stats:');
    console.log(`  Average: ${(ratingAnalysis[0].avg_imdb || 0).toFixed(2)}/10`);
    console.log(`  Range:   ${ratingAnalysis[0].min_imdb || 'N/A'} - ${ratingAnalysis[0].max_imdb || 'N/A'}`);
    
    report.summary.avg_imdb_rating = parseFloat((ratingAnalysis[0].avg_imdb || 0).toFixed(2));
    
    if (ratingAnalysis[0].missing_imdb_rating > (counts[0].total * 0.5)) {
        report.issues.push({
            type: 'missing_imdb_ratings',
            count: ratingAnalysis[0].missing_imdb_rating,
            severity: 'high',
            recommendation: 'Run enrich_metadata.js --mode=fetch-ratings with OMDB API'
        });
    }
    console.log();
    
    // ============================================================================
    // 4. TRAILER ANALYSIS
    // ============================================================================
    console.log('🎬 TRAILER ANALYSIS');
    console.log('-'.repeat(60));
    
    const [trailerCounts] = await connection.execute(`
        SELECT 
            (SELECT COUNT(*) FROM trailers) as total_trailers,
            (SELECT COUNT(DISTINCT movie_id) FROM trailers) as movies_with_trailers,
            (SELECT COUNT(*) FROM trailers WHERE is_active = TRUE) as active_trailers,
            (SELECT COUNT(*) FROM trailers WHERE is_active = FALSE) as inactive_trailers,
            (SELECT COUNT(*) FROM trailers WHERE error_count > 0) as trailers_with_errors,
            (SELECT COUNT(*) FROM trailers WHERE last_checked IS NULL) as never_checked,
            (SELECT COUNT(*) FROM trailers WHERE last_checked < DATE_SUB(NOW(), INTERVAL 30 DAY)) as stale_trailers
    `);
    
    const movies_without_trailers = counts[0].total - trailerCounts[0].movies_with_trailers;
    
    console.log(`Total Trailers:        ${trailerCounts[0].total_trailers}`);
    console.log(`Active Trailers:       ${trailerCounts[0].active_trailers}`);
    console.log(`Inactive Trailers:     ${trailerCounts[0].inactive_trailers}`);
    console.log(`Movies w/o Trailers:   ${movies_without_trailers}`);
    console.log(`Trailers with Errors:  ${trailerCounts[0].trailers_with_errors}`);
    console.log(`Never Checked:         ${trailerCounts[0].never_checked}`);
    console.log(`Stale (>30 days):      ${trailerCounts[0].stale_trailers}`);
    
    report.summary.trailers_total = trailerCounts[0].total_trailers;
    report.summary.trailers_active = trailerCounts[0].active_trailers;
    report.summary.movies_without_trailers = movies_without_trailers;
    
    if (movies_without_trailers > (counts[0].total * 0.2)) {
        report.issues.push({
            type: 'missing_trailers',
            count: movies_without_trailers,
            severity: 'high',
            recommendation: 'Use TMDB API to fetch trailer data'
        });
    }
    
    if (trailerCounts[0].trailers_with_errors > 0) {
        report.issues.push({
            type: 'trailers_with_errors',
            count: trailerCounts[0].trailers_with_errors,
            severity: 'medium',
            recommendation: 'Run enrich_metadata.js --mode=verify-youtube'
        });
    }
    console.log();
    
    // ============================================================================
    // 5. STREAMING PLATFORM GAPS
    // ============================================================================
    console.log('📺 STREAMING PLATFORM ANALYSIS');
    console.log('-'.repeat(60));
    
    const [platformCounts] = await connection.execute(`
        SELECT 
            (SELECT COUNT(*) FROM streaming_platforms) as total_platforms,
            (SELECT COUNT(DISTINCT movie_id) FROM movie_streaming_platforms WHERE is_available = TRUE) as movies_with_platforms
    `);
    
    const movies_without_platforms = counts[0].total - platformCounts[0].movies_with_platforms;
    
    console.log(`Total Platforms:           ${platformCounts[0].total_platforms}`);
    console.log(`Movies with Platforms:     ${platformCounts[0].movies_with_platforms}`);
    console.log(`Movies w/o Platform Data:  ${movies_without_platforms}`);
    
    const platformCoverage = ((platformCounts[0].movies_with_platforms / counts[0].total) * 100).toFixed(1);
    console.log(`Platform Coverage:         ${platformCoverage}%`);
    
    report.summary.platform_coverage = parseFloat(platformCoverage);
    
    if (movies_without_platforms > (counts[0].total * 0.3)) {
        report.issues.push({
            type: 'missing_streaming_data',
            count: movies_without_platforms,
            severity: 'medium',
            recommendation: 'Run check_streaming.js --api-key=TMDB_KEY'
        });
    }
    
    // Top platforms
    const [topPlatforms] = await connection.execute(`
        SELECT sp.display_name, COUNT(*) as count
        FROM streaming_platforms sp
        JOIN movie_streaming_platforms msp ON sp.id = msp.platform_id
        WHERE msp.is_available = TRUE
        GROUP BY sp.id
        ORDER BY count DESC
        LIMIT 10
    `);
    
    console.log('\nTop Platforms:');
    for (const platform of topPlatforms) {
        console.log(`  - ${platform.display_name}: ${platform.count} titles`);
    }
    console.log();
    
    // ============================================================================
    // 6. METADATA COMPLETENESS
    // ============================================================================
    console.log('📝 METADATA COMPLETENESS');
    console.log('-'.repeat(60));
    
    const [metadataAnalysis] = await connection.execute(`
        SELECT 
            SUM(CASE WHEN description IS NULL OR description = '' THEN 1 ELSE 0 END) as missing_description,
            SUM(CASE WHEN genre IS NULL OR genre = '' THEN 1 ELSE 0 END) as missing_genre,
            SUM(CASE WHEN release_year IS NULL THEN 1 ELSE 0 END) as missing_year,
            SUM(CASE WHEN runtime_minutes IS NULL THEN 1 ELSE 0 END) as missing_runtime,
            SUM(CASE WHEN poster_url IS NULL OR poster_url = '' THEN 1 ELSE 0 END) as missing_poster,
            SUM(CASE WHEN mpaa_rating IS NULL OR mpaa_rating = '' THEN 1 ELSE 0 END) as missing_mpaa
        FROM movies
    `);
    
    console.log(`Missing Description:  ${metadataAnalysis[0].missing_description}`);
    console.log(`Missing Genre:        ${metadataAnalysis[0].missing_genre}`);
    console.log(`Missing Year:         ${metadataAnalysis[0].missing_year}`);
    console.log(`Missing Runtime:      ${metadataAnalysis[0].missing_runtime}`);
    console.log(`Missing Poster:       ${metadataAnalysis[0].missing_poster}`);
    console.log(`Missing MPAA Rating:  ${metadataAnalysis[0].missing_mpaa}`);
    
    const metadataFields = [
        ['missing_description', metadataAnalysis[0].missing_description],
        ['missing_genre', metadataAnalysis[0].missing_genre],
        ['missing_year', metadataAnalysis[0].missing_year],
        ['missing_runtime', metadataAnalysis[0].missing_runtime],
        ['missing_poster', metadataAnalysis[0].missing_poster],
        ['missing_mpaa', metadataAnalysis[0].missing_mpaa]
    ];
    
    for (const [field, count] of metadataFields) {
        if (count > 0) {
            report.issues.push({
                type: field,
                count: count,
                severity: count > (counts[0].total * 0.5) ? 'high' : 'medium',
                recommendation: 'Run enrich_metadata.js --mode=sync-tmdb'
            });
        }
    }
    console.log();
    
    // ============================================================================
    // 7. DATA QUALITY ISSUES
    // ============================================================================
    console.log('🔍 DATA QUALITY ISSUES');
    console.log('-'.repeat(60));
    
    // Duplicate titles
    const [duplicates] = await connection.execute(`
        SELECT title, release_year, COUNT(*) as count
        FROM movies
        GROUP BY title, release_year
        HAVING count > 1
        ORDER BY count DESC
        LIMIT 10
    `);
    
    if (duplicates.length > 0) {
        console.log('⚠ Duplicate Titles (same title + year):');
        for (const dup of duplicates) {
            console.log(`  - "${dup.title}" (${dup.release_year}): ${dup.count} copies`);
        }
        report.issues.push({
            type: 'duplicate_titles',
            count: duplicates.length,
            severity: 'medium',
            recommendation: 'Review and merge duplicate entries'
        });
    } else {
        console.log('✓ No duplicate titles found');
    }
    
    // Invalid years
    const [invalidYears] = await connection.execute(`
        SELECT COUNT(*) as count FROM movies 
        WHERE release_year IS NOT NULL 
        AND (release_year < 1900 OR release_year > YEAR(CURDATE()) + 5)
    `);
    
    if (invalidYears[0].count > 0) {
        console.log(`⚠ Invalid release years: ${invalidYears[0].count}`);
        report.issues.push({
            type: 'invalid_years',
            count: invalidYears[0].count,
            severity: 'low',
            recommendation: 'Review and correct release years'
        });
    }
    console.log();
    
    // ============================================================================
    // 8. DETAILED YEAR DISTRIBUTION
    // ============================================================================
    if (detailed) {
        console.log('📅 YEAR DISTRIBUTION');
        console.log('-'.repeat(60));
        
        const [yearDist] = await connection.execute(`
            SELECT release_year, COUNT(*) as count
            FROM movies
            WHERE release_year IS NOT NULL
            GROUP BY release_year
            ORDER BY release_year DESC
            LIMIT 20
        `);
        
        for (const year of yearDist) {
            console.log(`  ${year.release_year}: ${year.count}`);
        }
        console.log();
    }
    
    // ============================================================================
    // 9. SAMPLE GAP ANALYSIS - Movies missing multiple critical fields
    // ============================================================================
    console.log('🔧 CRITICAL GAPS (Movies missing 3+ key fields)');
    console.log('-'.repeat(60));
    
    const [criticalGaps] = await connection.execute(`
        SELECT id, title, release_year, tmdb_id, imdb_id, imdb_rating
        FROM movies
        WHERE (
            (tmdb_id IS NULL ? 1 : 0) +
            (imdb_id IS NULL OR imdb_id = '' ? 1 : 0) +
            (imdb_rating IS NULL ? 1 : 0) +
            (description IS NULL OR description = '' ? 1 : 0) +
            (poster_url IS NULL OR poster_url = '' ? 1 : 0)
        ) >= 3
        ORDER BY release_year DESC
        LIMIT 20
    `);
    
    console.log(`Found ${criticalGaps.length} movies with critical gaps`);
    
    if (criticalGaps.length > 0) {
        console.log('\nTop 10 needing attention:');
        for (const movie of criticalGaps.slice(0, 10)) {
            const missing = [];
            if (!movie.tmdb_id) missing.push('TMDB');
            if (!movie.imdb_id) missing.push('IMDB');
            if (!movie.imdb_rating) missing.push('Rating');
            console.log(`  - ${movie.title} (${movie.release_year}) - Missing: ${missing.join(', ')}`);
        }
    }
    console.log();
    
    // ============================================================================
    // 10. SUMMARY & RECOMMENDATIONS
    // ============================================================================
    console.log('╔════════════════════════════════════════════════════════════════╗');
    console.log('║                      SUMMARY & ACTIONS                         ║');
    console.log('╚════════════════════════════════════════════════════════════════╝\n');
    
    const highIssues = report.issues.filter(i => i.severity === 'high');
    const mediumIssues = report.issues.filter(i => i.severity === 'medium');
    const lowIssues = report.issues.filter(i => i.severity === 'low');
    
    console.log('Issues Found:');
    console.log(`  🔴 High:   ${highIssues.length}`);
    console.log(`  🟡 Medium: ${mediumIssues.length}`);
    console.log(`  🟢 Low:    ${lowIssues.length}\n`);
    
    if (highIssues.length > 0) {
        console.log('HIGH PRIORITY ACTIONS:');
        for (const issue of highIssues) {
            console.log(`  🔴 ${issue.type}: ${issue.count} records`);
            console.log(`     → ${issue.recommendation}\n`);
        }
    }
    
    if (mediumIssues.length > 0) {
        console.log('MEDIUM PRIORITY ACTIONS:');
        for (const issue of mediumIssues) {
            console.log(`  🟡 ${issue.type}: ${issue.count} records`);
            console.log(`     → ${issue.recommendation}\n`);
        }
    }
    
    console.log();
    console.log('RECOMMENDED RUN ORDER:');
    console.log('1. node enrich_metadata.js --mode=sync-tmdb --api-key=TMDB_KEY --limit=200');
    console.log('2. node enrich_metadata.js --mode=fetch-ratings --omdb-key=OMDB_KEY --limit=200');
    console.log('3. node check_streaming.js --api-key=TMDB_KEY --limit=200');
    console.log('4. node enrich_metadata.js --mode=verify-youtube --limit=100');
    console.log();
    
    // Export report if requested
    if (exportJson) {
        const filename = `database_integrity_report_${new Date().toISOString().replace(/[:.]/g, '').slice(0, 15)}.json`;
        fs.writeFileSync(filename, JSON.stringify(report, null, 2));
        console.log(`📄 Report exported to: ${filename}\n`);
    }
    
    console.log('✅ Integrity check complete!');
    
    await connection.end();
}

runIntegrityCheck().catch(err => {
    console.error('Error:', err);
    process.exit(1);
});
