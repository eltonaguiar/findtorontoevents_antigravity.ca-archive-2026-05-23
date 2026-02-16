<?php
/**
 * Comprehensive Database Integrity Checker
 * Identifies all gaps and issues in the movies/shows database
 * 
 * Usage: php database_integrity_check.php [options]
 *   --detailed    Show detailed breakdown
 *   --fix         Attempt to fix issues automatically
 *   --export      Export results to JSON
 */

// Database configuration
$host = 'mysql.50webs.com';
$dbname = 'ejaguiar1_tvmoviestrailers';
$username = 'ejaguiar1_tvmoviestrailers';
$password = 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD';

// Parse arguments
$detailed = in_array('--detailed', $argv);
$fix = in_array('--fix', $argv);
$export = in_array('--export', $argv);

try {
    $pdo = new PDO("mysql:host=$host;dbname=$dbname;charset=utf8mb4", $username, $password);
    $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
    echo "✓ Database connected\n\n";
} catch (PDOException $e) {
    die("✗ Database connection failed: " . $e->getMessage() . "\n");
}

$report = [
    'timestamp' => date('Y-m-d H:i:s'),
    'summary' => [],
    'issues' => [],
    'recommendations' => []
];

echo "╔════════════════════════════════════════════════════════════════╗\n";
echo "║           DATABASE INTEGRITY CHECK REPORT                      ║\n";
echo "╚════════════════════════════════════════════════════════════════╝\n\n";

// ============================================================================
// 1. BASIC COUNTS
// ============================================================================
echo "📊 BASIC STATISTICS\n";
echo str_repeat("-", 60) . "\n";

$counts = $pdo->query("
    SELECT 
        COUNT(*) as total,
        SUM(CASE WHEN type = 'movie' THEN 1 ELSE 0 END) as movies,
        SUM(CASE WHEN type = 'tv' OR type = 'tv_series' THEN 1 ELSE 0 END) as tv_series,
        SUM(CASE WHEN type IS NULL THEN 1 ELSE 0 END) as no_type
    FROM movies
")->fetch(PDO::FETCH_ASSOC);

$report['summary']['total_records'] = (int)$counts['total'];
$report['summary']['movies'] = (int)$counts['movies'];
$report['summary']['tv_series'] = (int)$counts['tv_series'];

echo "Total Records:    {$counts['total']}\n";
echo "  Movies:         {$counts['movies']}\n";
echo "  TV Series:      {$counts['tv_series']}\n";
if ($counts['no_type'] > 0) {
    echo "  ⚠ No Type:      {$counts['no_type']}\n";
    $report['issues'][] = ['type' => 'missing_type', 'count' => (int)$counts['no_type'], 'severity' => 'medium'];
}
echo "\n";

// ============================================================================
// 2. IDENTIFIER GAPS
// ============================================================================
echo "🆔 IDENTIFIER ANALYSIS\n";
echo str_repeat("-", 60) . "\n";

$idAnalysis = $pdo->query("
    SELECT 
        COUNT(*) as total,
        SUM(CASE WHEN tmdb_id IS NULL THEN 1 ELSE 0 END) as missing_tmdb,
        SUM(CASE WHEN imdb_id IS NULL OR imdb_id = '' THEN 1 ELSE 0 END) as missing_imdb,
        SUM(CASE WHEN tmdb_id IS NULL AND imdb_id IS NULL THEN 1 ELSE 0 END) as missing_both
    FROM movies
")->fetch(PDO::FETCH_ASSOC);

$tmdb_pct = round(($idAnalysis['missing_tmdb'] / $idAnalysis['total']) * 100, 1);
$imdb_pct = round(($idAnalysis['missing_imdb'] / $idAnalysis['total']) * 100, 1);

echo "Missing TMDB ID:  {$idAnalysis['missing_tmdb']} ({$tmdb_pct}%)\n";
echo "Missing IMDB ID:  {$idAnalysis['missing_imdb']} ({$imdb_pct}%)\n";
echo "Missing Both:     {$idAnalysis['missing_both']}\n";

$report['summary']['missing_tmdb'] = (int)$idAnalysis['missing_tmdb'];
$report['summary']['missing_imdb'] = (int)$idAnalysis['missing_imdb'];

if ($idAnalysis['missing_tmdb'] > 0) {
    $report['issues'][] = [
        'type' => 'missing_tmdb_ids', 
        'count' => (int)$idAnalysis['missing_tmdb'], 
        'severity' => 'high',
        'recommendation' => 'Run find-missing-tmdb.php or enrich_metadata.js --mode=sync-tmdb'
    ];
}

if ($idAnalysis['missing_imdb'] > 0) {
    $report['issues'][] = [
        'type' => 'missing_imdb_ids', 
        'count' => (int)$idAnalysis['missing_imdb'], 
        'severity' => 'medium',
        'recommendation' => 'Use TMDB external IDs or OMDB search to fetch IMDB IDs'
    ];
}
echo "\n";

// ============================================================================
// 3. RATING GAPS
// ============================================================================
echo "⭐ RATING ANALYSIS\n";
echo str_repeat("-", 60) . "\n";

$ratingAnalysis = $pdo->query("
    SELECT 
        COUNT(*) as total,
        SUM(CASE WHEN imdb_rating IS NULL THEN 1 ELSE 0 END) as missing_imdb_rating,
        SUM(CASE WHEN tmdb_rating IS NULL THEN 1 ELSE 0 END) as missing_tmdb_rating,
        SUM(CASE WHEN metacritic_rating IS NULL THEN 1 ELSE 0 END) as missing_metacritic,
        SUM(CASE WHEN rotten_tomatoes_rating IS NULL THEN 1 ELSE 0 END) as missing_rt,
        AVG(imdb_rating) as avg_imdb,
        MAX(imdb_rating) as max_imdb,
        MIN(imdb_rating) as min_imdb
    FROM movies
")->fetch(PDO::FETCH_ASSOC);

echo "Missing IMDB Rating:     {$ratingAnalysis['missing_imdb_rating']}\n";
echo "Missing TMDB Rating:     {$ratingAnalysis['missing_tmdb_rating']}\n";
echo "Missing Metacritic:      {$ratingAnalysis['missing_metacritic']}\n";
echo "Missing Rotten Tomatoes: {$ratingAnalysis['missing_rt']}\n";
echo "\n";
echo "IMDB Rating Stats:\n";
echo "  Average: " . round($ratingAnalysis['avg_imdb'], 2) . "/10\n";
echo "  Range:   {$ratingAnalysis['min_imdb']} - {$ratingAnalysis['max_imdb']}\n";

$report['summary']['avg_imdb_rating'] = round($ratingAnalysis['avg_imdb'], 2);

if ($ratingAnalysis['missing_imdb_rating'] > ($counts['total'] * 0.5)) {
    $report['issues'][] = [
        'type' => 'missing_imdb_ratings', 
        'count' => (int)$ratingAnalysis['missing_imdb_rating'], 
        'severity' => 'high',
        'recommendation' => 'Run enrich_metadata.js --mode=fetch-ratings with OMDB API'
    ];
}
echo "\n";

// ============================================================================
// 4. TRAILER ANALYSIS
// ============================================================================
echo "🎬 TRAILER ANALYSIS\n";
echo str_repeat("-", 60) . "\n";

$trailerAnalysis = $pdo->query("
    SELECT 
        (SELECT COUNT(*) FROM trailers) as total_trailers,
        (SELECT COUNT(DISTINCT movie_id) FROM trailers) as movies_with_trailers,
        (SELECT COUNT(*) FROM trailers WHERE is_active = TRUE) as active_trailers,
        (SELECT COUNT(*) FROM trailers WHERE is_active = FALSE) as inactive_trailers,
        (SELECT COUNT(*) FROM trailers WHERE error_count > 0) as trailers_with_errors,
        (SELECT COUNT(*) FROM trailers WHERE last_checked IS NULL) as never_checked,
        (SELECT COUNT(*) FROM trailers WHERE last_checked < DATE_SUB(NOW(), INTERVAL 30 DAY)) as stale_trailers
")->fetch(PDO::FETCH_ASSOC);

$movies_without_trailers = $counts['total'] - $trailerAnalysis['movies_with_trailers'];

echo "Total Trailers:        {$trailerAnalysis['total_trailers']}\n";
echo "Active Trailers:       {$trailerAnalysis['active_trailers']}\n";
echo "Inactive Trailers:     {$trailerAnalysis['inactive_trailers']}\n";
echo "Movies w/o Trailers:   {$movies_without_trailers}\n";
echo "Trailers with Errors:  {$trailerAnalysis['trailers_with_errors']}\n";
echo "Never Checked:         {$trailerAnalysis['never_checked']}\n";
echo "Stale (>30 days):      {$trailerAnalysis['stale_trailers']}\n";

$report['summary']['trailers_total'] = (int)$trailerAnalysis['total_trailers'];
$report['summary']['trailers_active'] = (int)$trailerAnalysis['active_trailers'];
$report['summary']['movies_without_trailers'] = $movies_without_trailers;

if ($movies_without_trailers > ($counts['total'] * 0.2)) {
    $report['issues'][] = [
        'type' => 'missing_trailers', 
        'count' => $movies_without_trailers, 
        'severity' => 'high',
        'recommendation' => 'Use TMDB API to fetch trailer data or search YouTube API'
    ];
}

if ($trailerAnalysis['trailers_with_errors'] > 0) {
    $report['issues'][] = [
        'type' => 'trailers_with_errors', 
        'count' => (int)$trailerAnalysis['trailers_with_errors'], 
        'severity' => 'medium',
        'recommendation' => 'Run enrich_metadata.js --mode=verify-youtube'
    ];
}
echo "\n";

// ============================================================================
// 5. STREAMING PLATFORM GAPS
// ============================================================================
echo "📺 STREAMING PLATFORM ANALYSIS\n";
echo str_repeat("-", 60) . "\n";

$platformAnalysis = $pdo->query("
    SELECT 
        (SELECT COUNT(*) FROM streaming_platforms) as total_platforms,
        (SELECT COUNT(DISTINCT movie_id) FROM movie_streaming_platforms WHERE is_available = TRUE) as movies_with_platforms
")->fetch(PDO::FETCH_ASSOC);

$movies_without_platforms = $counts['total'] - $platformAnalysis['movies_with_platforms'];

echo "Total Platforms:           {$platformAnalysis['total_platforms']}\n";
echo "Movies with Platforms:     {$platformAnalysis['movies_with_platforms']}\n";
echo "Movies w/o Platform Data:  {$movies_without_platforms}\n";

$platformCoverage = round(($platformAnalysis['movies_with_platforms'] / $counts['total']) * 100, 1);
echo "Platform Coverage:         {$platformCoverage}%\n";

$report['summary']['platform_coverage'] = $platformCoverage;

if ($movies_without_platforms > ($counts['total'] * 0.3)) {
    $report['issues'][] = [
        'type' => 'missing_streaming_data', 
        'count' => $movies_without_platforms, 
        'severity' => 'medium',
        'recommendation' => 'Run check_streaming.js --api-key=TMDB_KEY to fetch availability'
    ];
}

// Top platforms
$topPlatforms = $pdo->query("
    SELECT sp.display_name, COUNT(*) as count
    FROM streaming_platforms sp
    JOIN movie_streaming_platforms msp ON sp.id = msp.platform_id
    WHERE msp.is_available = TRUE
    GROUP BY sp.id
    ORDER BY count DESC
    LIMIT 10
")->fetchAll(PDO::FETCH_ASSOC);

echo "\nTop Platforms:\n";
foreach ($topPlatforms as $platform) {
    echo "  - {$platform['display_name']}: {$platform['count']} titles\n";
}
echo "\n";

// ============================================================================
// 6. METADATA COMPLETENESS
// ============================================================================
echo "📝 METADATA COMPLETENESS\n";
echo str_repeat("-", 60) . "\n";

$metadataAnalysis = $pdo->query("
    SELECT 
        SUM(CASE WHEN description IS NULL OR description = '' THEN 1 ELSE 0 END) as missing_description,
        SUM(CASE WHEN genre IS NULL OR genre = '' THEN 1 ELSE 0 END) as missing_genre,
        SUM(CASE WHEN release_year IS NULL THEN 1 ELSE 0 END) as missing_year,
        SUM(CASE WHEN runtime_minutes IS NULL THEN 1 ELSE 0 END) as missing_runtime,
        SUM(CASE WHEN poster_url IS NULL OR poster_url = '' THEN 1 ELSE 0 END) as missing_poster,
        SUM(CASE WHEN mpaa_rating IS NULL OR mpaa_rating = '' THEN 1 ELSE 0 END) as missing_mpaa
    FROM movies
")->fetch(PDO::FETCH_ASSOC);

echo "Missing Description:  {$metadataAnalysis['missing_description']}\n";
echo "Missing Genre:        {$metadataAnalysis['missing_genre']}\n";
echo "Missing Year:         {$metadataAnalysis['missing_year']}\n";
echo "Missing Runtime:      {$metadataAnalysis['missing_runtime']}\n";
echo "Missing Poster:       {$metadataAnalysis['missing_poster']}\n";
echo "Missing MPAA Rating:  {$metadataAnalysis['missing_mpaa']}\n";

foreach ($metadataAnalysis as $field => $count) {
    if ($count > 0) {
        $report['issues'][] = [
            'type' => $field, 
            'count' => (int)$count, 
            'severity' => $count > ($counts['total'] * 0.5) ? 'high' : 'medium',
            'recommendation' => 'Run enrich_metadata.js --mode=sync-tmdb'
        ];
    }
}
echo "\n";

// ============================================================================
// 7. DATA QUALITY ISSUES
// ============================================================================
echo "🔍 DATA QUALITY ISSUES\n";
echo str_repeat("-", 60) . "\n";

// Duplicate titles
$duplicates = $pdo->query("
    SELECT title, release_year, COUNT(*) as count
    FROM movies
    GROUP BY title, release_year
    HAVING count > 1
    ORDER BY count DESC
    LIMIT 10
")->fetchAll(PDO::FETCH_ASSOC);

if (count($duplicates) > 0) {
    echo "⚠ Duplicate Titles (same title + year):\n";
    foreach ($duplicates as $dup) {
        echo "  - \"{$dup['title']}\" ({$dup['release_year']}): {$dup['count']} copies\n";
    }
    $report['issues'][] = [
        'type' => 'duplicate_titles', 
        'count' => count($duplicates), 
        'severity' => 'medium',
        'recommendation' => 'Review and merge duplicate entries'
    ];
} else {
    echo "✓ No duplicate titles found\n";
}

// Invalid years
$invalidYears = $pdo->query("
    SELECT COUNT(*) as count FROM movies 
    WHERE release_year IS NOT NULL 
    AND (release_year < 1900 OR release_year > YEAR(CURDATE()) + 5)
")->fetch(PDO::FETCH_COLUMN);

if ($invalidYears > 0) {
    echo "⚠ Invalid release years: {$invalidYears}\n";
    $report['issues'][] = [
        'type' => 'invalid_years', 
        'count' => (int)$invalidYears, 
        'severity' => 'low',
        'recommendation' => 'Review and correct release years'
    ];
}

// Invalid ratings
$invalidRatings = $pdo->query("
    SELECT COUNT(*) as count FROM movies 
    WHERE imdb_rating IS NOT NULL 
    AND (imdb_rating < 0 OR imdb_rating > 10)
")->fetch(PDO::FETCH_COLUMN);

if ($invalidRatings > 0) {
    echo "⚠ Invalid IMDB ratings: {$invalidRatings}\n";
    $report['issues'][] = [
        'type' => 'invalid_ratings', 
        'count' => (int)$invalidRatings, 
        'severity' => 'low',
        'recommendation' => 'Clean invalid rating data'
    ];
}
echo "\n";

// ============================================================================
// 8. YEAR DISTRIBUTION
// ============================================================================
if ($detailed) {
    echo "📅 YEAR DISTRIBUTION\n";
    echo str_repeat("-", 60) . "\n";
    
    $yearDist = $pdo->query("
        SELECT release_year, COUNT(*) as count
        FROM movies
        WHERE release_year IS NOT NULL
        GROUP BY release_year
        ORDER BY release_year DESC
        LIMIT 20
    ")->fetchAll(PDO::FETCH_ASSOC);
    
    foreach ($yearDist as $year) {
        echo "  {$year['release_year']}: {$year['count']}\n";
    }
    echo "\n";
}

// ============================================================================
// 9. SUMMARY & RECOMMENDATIONS
// ============================================================================
echo "╔════════════════════════════════════════════════════════════════╗\n";
echo "║                      SUMMARY & ACTIONS                         ║\n";
echo "╚════════════════════════════════════════════════════════════════╝\n\n";

$highIssues = array_filter($report['issues'], fn($i) => $i['severity'] === 'high');
$mediumIssues = array_filter($report['issues'], fn($i) => $i['severity'] === 'medium');
$lowIssues = array_filter($report['issues'], fn($i) => $i['severity'] === 'low');

echo "Issues Found:\n";
echo "  🔴 High:   " . count($highIssues) . "\n";
echo "  🟡 Medium: " . count($mediumIssues) . "\n";
echo "  🟢 Low:    " . count($lowIssues) . "\n\n";

if (count($highIssues) > 0) {
    echo "HIGH PRIORITY ACTIONS:\n";
    foreach ($highIssues as $issue) {
        echo "  🔴 {$issue['type']}: {$issue['count']} records\n";
        echo "     → {$issue['recommendation']}\n\n";
    }
}

if (count($mediumIssues) > 0) {
    echo "MEDIUM PRIORITY ACTIONS:\n";
    foreach ($mediumIssues as $issue) {
        echo "  🟡 {$issue['type']}: {$issue['count']} records\n";
        echo "     → {$issue['recommendation']}\n\n";
    }
}

echo "\n";
echo "RECOMMENDED RUN ORDER:\n";
echo "1. php find-missing-tmdb.php (get TMDB IDs)\n";
echo "2. node enrich_metadata.js --mode=sync-tmdb --api-key=KEY\n";
echo "3. node enrich_metadata.js --mode=fetch-ratings --omdb-key=KEY\n";
echo "4. node check_streaming.js --api-key=KEY\n";
echo "5. node enrich_metadata.js --mode=verify-youtube\n";
echo "\n";

// Export report if requested
if ($export) {
    $filename = 'database_integrity_report_' . date('Ymd_His') . '.json';
    file_put_contents($filename, json_encode($report, JSON_PRETTY_PRINT));
    echo "📄 Report exported to: {$filename}\n\n";
}

echo "✅ Integrity check complete!\n";
?>
