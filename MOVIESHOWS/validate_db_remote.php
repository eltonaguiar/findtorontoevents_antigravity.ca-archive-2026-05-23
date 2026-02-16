<?php
/**
 * Remote Database Validation Script
 * Deploy this to the server and access via browser or curl
 * 
 * Usage: 
 *   https://findtorontoevents.ca/MOVIESHOWS/validate_db_remote.php?format=html
 *   https://findtorontoevents.ca/MOVIESHOWS/validate_db_remote.php?format=json
 *   https://findtorontoevents.ca/MOVIESHOWS/validate_db_remote.php?format=text
 */

// Configuration
$DB_HOST = 'mysql.50webs.com';
$DB_USER = 'ejaguiar1_tvmoviestrailers';
$DB_PASS = 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD';
$DB_NAME = 'ejaguiar1_tvmoviestrailers';

$format = $_GET['format'] ?? 'html';

if ($format === 'json') {
    header('Content-Type: application/json');
} elseif ($format === 'text') {
    header('Content-Type: text/plain');
}

// Database connection
try {
    $pdo = new PDO("mysql:host=$DB_HOST;dbname=$DB_NAME;charset=utf8mb4", $DB_USER, $DB_PASS);
    $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
} catch (PDOException $e) {
    outputError("Database connection failed: " . $e->getMessage(), $format);
    exit(1);
}

// Run validation
$report = [
    'timestamp' => date('Y-m-d H:i:s'),
    'database' => $DB_NAME,
    'table' => 'movies',
    'summary' => [],
    'missing_data' => [],
    'data_quality' => [],
    'sample_issues' => [],
    'sql_queries' => []
];

// Get table structure
$tables = $pdo->query("SHOW TABLES")->fetchAll(PDO::FETCH_COLUMN);
$columns = $pdo->query("DESCRIBE movies")->fetchAll(PDO::FETCH_ASSOC);
$columnInfo = [];
foreach ($columns as $col) {
    $columnInfo[$col['Field']] = $col;
}

// Basic counts
$totalMovies = $pdo->query("SELECT COUNT(*) FROM movies")->fetchColumn();
$report['summary']['total_rows'] = (int)$totalMovies;

// Type breakdown
$typeBreakdown = $pdo->query("
    SELECT COALESCE(type, 'NULL') as type, COUNT(*) as count
    FROM movies GROUP BY type
")->fetchAll(PDO::FETCH_ASSOC);
$report['summary']['by_type'] = $typeBreakdown;

// Missing TMDB IDs
$missingTmdb = $pdo->query("
    SELECT COUNT(*) FROM movies WHERE tmdb_id IS NULL OR tmdb_id = ''
")->fetchColumn();
$report['missing_data']['tmdb_id'] = [
    'count' => (int)$missingTmdb,
    'percentage' => $totalMovies > 0 ? round(($missingTmdb / $totalMovies) * 100, 2) : 0
];

// Missing IMDB IDs
$missingImdb = $pdo->query("
    SELECT COUNT(*) FROM movies WHERE imdb_id IS NULL OR imdb_id = ''
")->fetchColumn();
$report['missing_data']['imdb_id'] = [
    'count' => (int)$missingImdb,
    'percentage' => $totalMovies > 0 ? round(($missingImdb / $totalMovies) * 100, 2) : 0
];

// Missing ratings
$missingRating = $pdo->query("
    SELECT COUNT(*) FROM movies WHERE imdb_rating IS NULL
")->fetchColumn();
$report['missing_data']['rating'] = [
    'count' => (int)$missingRating,
    'percentage' => $totalMovies > 0 ? round(($missingRating / $totalMovies) * 100, 2) : 0
];

// Missing poster
$posterColumn = isset($columnInfo['poster_url']) ? 'poster_url' : (isset($columnInfo['poster_path']) ? 'poster_path' : null);
if ($posterColumn) {
    $missingPoster = $pdo->query("
        SELECT COUNT(*) FROM movies WHERE $posterColumn IS NULL OR $posterColumn = ''
    ")->fetchColumn();
    $report['missing_data']['poster'] = [
        'count' => (int)$missingPoster,
        'percentage' => $totalMovies > 0 ? round(($missingPoster / $totalMovies) * 100, 2) : 0
    ];
}

// Missing release year
$missingYear = $pdo->query("
    SELECT COUNT(*) FROM movies WHERE release_year IS NULL
")->fetchColumn();
$report['missing_data']['release_year'] = [
    'count' => (int)$missingYear,
    'percentage' => $totalMovies > 0 ? round(($missingYear / $totalMovies) * 100, 2) : 0
];

// Missing description
$descColumn = isset($columnInfo['description']) ? 'description' : (isset($columnInfo['overview']) ? 'overview' : null);
if ($descColumn) {
    $missingDesc = $pdo->query("
        SELECT COUNT(*) FROM movies WHERE $descColumn IS NULL OR $descColumn = ''
    ")->fetchColumn();
    $report['missing_data']['description'] = [
        'count' => (int)$missingDesc,
        'percentage' => $totalMovies > 0 ? round(($missingDesc / $totalMovies) * 100, 2) : 0
    ];
}

// Trailers analysis
if (in_array('trailers', $tables)) {
    $totalTrailers = $pdo->query("SELECT COUNT(*) FROM trailers")->fetchColumn();
    $missingYoutubeId = $pdo->query("
        SELECT COUNT(*) FROM trailers WHERE youtube_id IS NULL OR youtube_id = ''
    ")->fetchColumn();
    
    $moviesWithoutTrailers = $pdo->query("
        SELECT COUNT(*) FROM movies m
        WHERE NOT EXISTS (SELECT 1 FROM trailers t WHERE t.movie_id = m.id)
    ")->fetchColumn();
    
    $report['missing_data']['youtube_trailers'] = [
        'broken_count' => (int)$missingYoutubeId,
        'movies_without_trailers' => (int)$moviesWithoutTrailers,
        'total_trailers' => (int)$totalTrailers
    ];
}

// Streaming platforms
if (in_array('streaming_platforms', $tables) && in_array('movie_streaming_platforms', $tables)) {
    $moviesWithPlatforms = $pdo->query("
        SELECT COUNT(DISTINCT movie_id) FROM movie_streaming_platforms WHERE is_available = TRUE
    ")->fetchColumn();
    $moviesWithoutPlatforms = $totalMovies - $moviesWithPlatforms;
    
    $report['missing_data']['streaming_data'] = [
        'count' => (int)$moviesWithoutPlatforms,
        'percentage' => $totalMovies > 0 ? round(($moviesWithoutPlatforms / $totalMovies) * 100, 2) : 0,
        'with_platforms' => (int)$moviesWithPlatforms
    ];
}

// Duplicates
$duplicates = $pdo->query("
    SELECT title, release_year, COUNT(*) as count
    FROM movies
    GROUP BY title, release_year
    HAVING count > 1
    ORDER BY count DESC
    LIMIT 10
")->fetchAll(PDO::FETCH_ASSOC);
$report['data_quality']['duplicate_groups'] = count($duplicates);
$report['data_quality']['duplicate_details'] = $duplicates;

// Invalid years
$currentYear = date('Y');
$invalidYears = $pdo->query("
    SELECT COUNT(*) FROM movies 
    WHERE release_year IS NOT NULL 
    AND (release_year < 1900 OR release_year > " . ($currentYear + 5) . ")
")->fetchColumn();
$report['data_quality']['invalid_years'] = (int)$invalidYears;

// Sample problematic records
$sampleIssues = $pdo->query("
    SELECT id, title, release_year, tmdb_id, imdb_id, imdb_rating
    FROM movies
    WHERE (
        (tmdb_id IS NULL) +
        (imdb_id IS NULL OR imdb_id = '') +
        (imdb_rating IS NULL)
    ) >= 2
    ORDER BY release_year DESC
    LIMIT 5
")->fetchAll(PDO::FETCH_ASSOC);
$report['sample_issues'] = $sampleIssues;

// SQL Queries used
$report['sql_queries'] = [
    'total_count' => 'SELECT COUNT(*) FROM movies',
    'missing_tmdb' => "SELECT COUNT(*) FROM movies WHERE tmdb_id IS NULL OR tmdb_id = ''",
    'missing_imdb' => "SELECT COUNT(*) FROM movies WHERE imdb_id IS NULL OR imdb_id = ''",
    'missing_rating' => 'SELECT COUNT(*) FROM movies WHERE imdb_rating IS NULL',
    'missing_poster' => $posterColumn ? "SELECT COUNT(*) FROM movies WHERE $posterColumn IS NULL OR $posterColumn = ''" : 'N/A',
    'missing_year' => 'SELECT COUNT(*) FROM movies WHERE release_year IS NULL',
    'missing_desc' => $descColumn ? "SELECT COUNT(*) FROM movies WHERE $descColumn IS NULL OR $descColumn = ''" : 'N/A',
    'broken_youtube' => in_array('trailers', $tables) ? "SELECT COUNT(*) FROM trailers WHERE youtube_id IS NULL OR youtube_id = ''" : 'N/A',
    'duplicates' => 'SELECT title, release_year, COUNT(*) as count FROM movies GROUP BY title, release_year HAVING count > 1',
    'invalid_years' => "SELECT COUNT(*) FROM movies WHERE release_year IS NOT NULL AND (release_year < 1900 OR release_year > YEAR(CURDATE()) + 5)"
];

// Output based on format
if ($format === 'json') {
    echo json_encode($report, JSON_PRETTY_PRINT);
} elseif ($format === 'text') {
    outputTextReport($report);
} else {
    outputHtmlReport($report);
}

// =============================================================================
// OUTPUT FUNCTIONS
// =============================================================================

function outputError($message, $format) {
    if ($format === 'json') {
        echo json_encode(['error' => $message]);
    } else {
        echo "ERROR: $message\n";
    }
}

function outputTextReport($r) {
    echo "================================================================================\n";
    echo "                    MOVIES DATABASE VALIDATION REPORT\n";
    echo "================================================================================\n";
    echo "Generated: {$r['timestamp']}\n";
    echo "Database: {$r['database']}\n";
    echo "================================================================================\n\n";
    
    echo "Table: {$r['table']}\n";
    echo "Total Rows: " . number_format($r['summary']['total_rows']) . "\n\n";
    
    echo "Missing Data Counts:\n";
    foreach ($r['missing_data'] as $key => $value) {
        if (is_array($value) && isset($value['count'])) {
            $pct = isset($value['percentage']) ? " ({$value['percentage']}%)" : '';
            echo "  - " . str_pad($key, 20) . ": " . number_format($value['count']) . "$pct\n";
        }
    }
    
    echo "\nData Quality Issues:\n";
    echo "  - Invalid Years: " . $r['data_quality']['invalid_years'] . "\n";
    echo "  - Duplicate Groups: " . $r['data_quality']['duplicate_groups'] . "\n";
    
    echo "\nSample Issues (5 records with multiple missing fields):\n";
    foreach ($r['sample_issues'] as $i => $issue) {
        echo "  " . ($i + 1) . ". ID {$issue['id']}: \"{$issue['title']}\"\n";
        $missing = [];
        if (!$issue['tmdb_id']) $missing[] = 'TMDB ID';
        if (!$issue['imdb_id']) $missing[] = 'IMDB ID';
        if (!$issue['imdb_rating']) $missing[] = 'Rating';
        echo "      Missing: " . implode(', ', $missing) . "\n";
    }
    
    echo "\n\nSQL Queries Used:\n";
    foreach ($r['sql_queries'] as $name => $query) {
        echo "\n-- $name\n$query;\n";
    }
    
    echo "\n================================================================================\n";
    echo "                         END OF VALIDATION REPORT\n";
    echo "================================================================================\n";
}

function outputHtmlReport($r) {
    ?>
<!DOCTYPE html>
<html>
<head>
    <title>Movies Database Validation Report</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        h1 { color: #333; border-bottom: 2px solid #007bff; padding-bottom: 10px; }
        h2 { color: #555; margin-top: 30px; }
        table { width: 100%; border-collapse: collapse; margin: 15px 0; }
        th, td { padding: 10px; text-align: left; border-bottom: 1px solid #ddd; }
        th { background: #007bff; color: white; }
        tr:hover { background: #f9f9f9; }
        .metric { display: inline-block; margin: 10px 20px 10px 0; padding: 15px; background: #f8f9fa; border-radius: 5px; }
        .metric-value { font-size: 24px; font-weight: bold; color: #007bff; }
        .metric-label { font-size: 12px; color: #666; }
        .warning { color: #ffc107; }
        .danger { color: #dc3545; }
        .success { color: #28a745; }
        pre { background: #f4f4f4; padding: 10px; border-radius: 4px; overflow-x: auto; }
        .issue-box { background: #fff3cd; border: 1px solid #ffc107; padding: 10px; border-radius: 4px; margin: 10px 0; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🎬 Movies Database Validation Report</h1>
        <p><strong>Generated:</strong> <?php echo $r['timestamp']; ?></p>
        <p><strong>Database:</strong> <?php echo $r['database']; ?></p>
        
        <h2>📊 Summary Statistics</h2>
        <div class="metric">
            <div class="metric-value"><?php echo number_format($r['summary']['total_rows']); ?></div>
            <div class="metric-label">Total Movies</div>
        </div>
        
        <h2>📋 Missing Data Analysis</h2>
        <table>
            <tr>
                <th>Field</th>
                <th>Missing Count</th>
                <th>Percentage</th>
                <th>Status</th>
            </tr>
            <?php foreach ($r['missing_data'] as $key => $value): ?>
                <?php if (is_array($value) && isset($value['count'])): ?>
                <tr>
                    <td><?php echo ucfirst(str_replace('_', ' ', $key)); ?></td>
                    <td><?php echo number_format($value['count']); ?></td>
                    <td><?php echo $value['percentage'] ?? 'N/A'; ?>%</td>
                    <td>
                        <?php if (($value['percentage'] ?? 0) > 50): ?>
                            <span class="danger">⚠️ Critical</span>
                        <?php elseif (($value['percentage'] ?? 0) > 20): ?>
                            <span class="warning">⚡ Warning</span>
                        <?php else: ?>
                            <span class="success">✅ OK</span>
                        <?php endif; ?>
                    </td>
                </tr>
                <?php endif; ?>
            <?php endforeach; ?>
        </table>
        
        <h2>🔍 Data Quality Issues</h2>
        <div class="issue-box">
            <strong>Invalid Years:</strong> <?php echo $r['data_quality']['invalid_years']; ?> records<br>
            <strong>Duplicate Title Groups:</strong> <?php echo $r['data_quality']['duplicate_groups']; ?> groups
        </div>
        
        <?php if (count($r['data_quality']['duplicate_details']) > 0): ?>
        <h3>Duplicate Titles</h3>
        <table>
            <tr>
                <th>Title</th>
                <th>Year</th>
                <th>Count</th>
            </tr>
            <?php foreach ($r['data_quality']['duplicate_details'] as $dup): ?>
            <tr>
                <td><?php echo htmlspecialchars($dup['title']); ?></td>
                <td><?php echo $dup['release_year'] ?? 'N/A'; ?></td>
                <td><?php echo $dup['count']; ?></td>
            </tr>
            <?php endforeach; ?>
        </table>
        <?php endif; ?>
        
        <h2>🔧 Sample Problematic Records</h2>
        <table>
            <tr>
                <th>ID</th>
                <th>Title</th>
                <th>Year</th>
                <th>Missing Fields</th>
            </tr>
            <?php foreach ($r['sample_issues'] as $issue): ?>
            <?php 
                $missing = [];
                if (!$issue['tmdb_id']) $missing[] = 'TMDB ID';
                if (!$issue['imdb_id']) $missing[] = 'IMDB ID';
                if (!$issue['imdb_rating']) $missing[] = 'Rating';
            ?>
            <tr>
                <td><?php echo $issue['id']; ?></td>
                <td><?php echo htmlspecialchars($issue['title']); ?></td>
                <td><?php echo $issue['release_year'] ?? 'N/A'; ?></td>
                <td><?php echo implode(', ', $missing); ?></td>
            </tr>
            <?php endforeach; ?>
        </table>
        
        <h2>📝 SQL Queries Used</h2>
        <pre><?php foreach ($r['sql_queries'] as $name => $query): ?>
-- <?php echo $name; ?>
<?php echo $query; ?>

<?php endforeach; ?></pre>
        
        <hr>
        <p style="text-align: center; color: #666;">
            <a href="?format=json">JSON Format</a> | 
            <a href="?format=text">Text Format</a> | 
            <a href="?format=html">HTML Format</a>
        </p>
    </div>
</body>
</html>
    <?php
}
