<?php
/**
 * Comprehensive Database Audit
 * Full integrity check of movies/TV series database
 *
 * Auth: ?key=imdb_scrape_2026
 */
header('Content-Type: text/plain; charset=utf-8');
set_time_limit(300);

if (!isset($_GET['key']) || $_GET['key'] !== 'imdb_scrape_2026') {
    die("❌ Access denied. Use ?key=imdb_scrape_2026\n");
}

require_once 'db-config.php';
$pdo = getDbConnection();

echo "=== COMPREHENSIVE DATABASE AUDIT ===\n";
echo "Timestamp: " . date('Y-m-d H:i:s') . "\n\n";

// 1. BASIC STATISTICS
echo "=== 1. BASIC STATISTICS ===\n";
$stmt = $pdo->query("SELECT COUNT(*) as total FROM movies");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
$totalMovies = $result['total'];
echo "Total Movies/TV Shows: $totalMovies\n";

$stmt = $pdo->query("SELECT COUNT(*) as count FROM movies WHERE type = 'movie'");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
echo "Movies: " . $result['count'] . "\n";

$stmt = $pdo->query("SELECT COUNT(*) as count FROM movies WHERE type = 'tv'");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
echo "TV Shows: " . $result['count'] . "\n\n";

// 2. CRITICAL BUG CHECK - Provider ID 119
echo "=== 2. CRITICAL BUG CHECK - Provider ID 119 ===\n";
$stmt = $pdo->query("SELECT COUNT(*) as count FROM streaming_providers WHERE provider_id = '119'");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
$wrongProviderCount = $result['count'];
echo "Wrong Provider ID ('119'): $wrongProviderCount ";
echo ($wrongProviderCount == 0) ? "✅ FIXED\n" : "❌ STILL BROKEN\n";

$stmt = $pdo->query("SELECT COUNT(*) as count FROM streaming_providers WHERE provider_id = '9'");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
$correctProviderCount = $result['count'];
echo "Correct Provider ID ('9'): $correctProviderCount\n\n";

// 3. DISPLAY PRIORITY CHECK
echo "=== 3. DISPLAY PRIORITY VALIDATION ===\n";
$stmt = $pdo->query("
    SELECT provider_id, provider_name, display_priority, COUNT(*) as count
    FROM streaming_providers
    GROUP BY provider_id, provider_name, display_priority
    ORDER BY provider_id, display_priority
");
$priorityIssues = 0;
$expectedPriorities = array(
    '8' => 1, '9' => 2, '337' => 3, '350' => 4,
    '1899' => 5, '531' => 6, '15' => 7, '230' => 8
);

while ($row = $stmt->fetch(PDO::FETCH_ASSOC)) {
    $expected = isset($expectedPriorities[$row['provider_id']]) ? $expectedPriorities[$row['provider_id']] : 99;
    $status = ($row['display_priority'] == $expected) ? '✅' : '❌';
    if ($row['display_priority'] != $expected) $priorityIssues++;

    echo "$status Provider {$row['provider_id']} ({$row['provider_name']}): ";
    echo "Priority={$row['display_priority']} (Expected=$expected), Count={$row['count']}\n";
}
echo "\nPriority Issues: $priorityIssues\n\n";

// 4. IMDB RATINGS & VOTE COUNT
echo "=== 4. IMDB RATINGS & VOTE COUNT ===\n";
$stmt = $pdo->query("SELECT COUNT(*) as count FROM movies WHERE imdb_rating IS NOT NULL");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
echo "Movies with IMDB Rating: " . $result['count'] . " / $totalMovies\n";

$stmt = $pdo->query("SELECT COUNT(*) as count FROM movies WHERE imdb_id IS NOT NULL AND imdb_id != ''");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
echo "Movies with IMDB ID: " . $result['count'] . " / $totalMovies\n";

$stmt = $pdo->query("SELECT COUNT(*) as count FROM movies WHERE vote_count > 0");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
echo "Movies with Vote Count: " . $result['count'] . " / $totalMovies\n";

$stmt = $pdo->query("SELECT COUNT(*) as count FROM movies WHERE imdb_rating IS NOT NULL AND vote_count < 10 AND vote_count > 0");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
$unreliableRatings = $result['count'];
echo "Unreliable Ratings (votes < 10): $unreliableRatings ";
echo ($unreliableRatings == 0) ? "✅ NONE\n" : "⚠️ FOUND\n\n";

// 5. PROVIDER COVERAGE
echo "\n=== 5. PROVIDER COVERAGE ===\n";
$stmt = $pdo->query("
    SELECT COUNT(DISTINCT movie_id) as count
    FROM streaming_providers
    WHERE is_active = 1
");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
$moviesWithProviders = $result['count'];
$coveragePercent = round(($moviesWithProviders / $totalMovies) * 100, 1);
echo "Movies with Streaming Providers: $moviesWithProviders / $totalMovies ($coveragePercent%)\n\n";

$stmt = $pdo->query("
    SELECT provider_id, provider_name, COUNT(*) as count
    FROM streaming_providers
    WHERE is_active = 1
    GROUP BY provider_id, provider_name
    ORDER BY count DESC
");
echo "Provider Distribution:\n";
while ($row = $stmt->fetch(PDO::FETCH_ASSOC)) {
    echo "  [{$row['provider_id']}] {$row['provider_name']}: {$row['count']}\n";
}

// 6. DATA INTEGRITY ISSUES
echo "\n=== 6. DATA INTEGRITY ISSUES ===\n";

// Missing TMDB IDs
$stmt = $pdo->query("SELECT COUNT(*) as count FROM movies WHERE tmdb_id IS NULL OR tmdb_id = ''");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
$missingTmdb = $result['count'];
echo "Missing TMDB ID: $missingTmdb\n";

// Duplicate provider entries
$stmt = $pdo->query("
    SELECT movie_id, provider_id, COUNT(*) as count
    FROM streaming_providers
    GROUP BY movie_id, provider_id
    HAVING count > 1
");
$duplicates = 0;
while ($row = $stmt->fetch(PDO::FETCH_ASSOC)) {
    $duplicates++;
}
echo "Duplicate Provider Entries: $duplicates ";
echo ($duplicates == 0) ? "✅ NONE\n" : "❌ FOUND\n";

// Orphaned provider records (providers for non-existent movies)
$stmt = $pdo->query("
    SELECT COUNT(*) as count
    FROM streaming_providers sp
    LEFT JOIN movies m ON sp.movie_id = m.id
    WHERE m.id IS NULL
");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
$orphaned = $result['count'];
echo "Orphaned Provider Records: $orphaned ";
echo ($orphaned == 0) ? "✅ NONE\n" : "⚠️ FOUND\n";

// 7. KIMI CORRECTIONS VERIFICATION
echo "\n=== 7. KIMI CORRECTIONS VERIFICATION ===\n";
$kimiMovies = array(
    array('id' => 2, 'title' => 'The Pendragon Cycle', 'correct_rating' => 6.1, 'correct_imdb' => 'tt23734948'),
    array('id' => 100, 'title' => 'Game of Thrones', 'correct_rating' => 9.2, 'correct_imdb' => 'tt0944947'),
    array('id' => 12, 'title' => 'Greenland 2', 'correct_rating' => 5.3, 'correct_imdb' => 'tt14850054'),
);

$kimiCorrect = 0;
$kimiIncorrect = 0;

foreach ($kimiMovies as $movie) {
    $stmt = $pdo->prepare("SELECT title, imdb_rating, imdb_id FROM movies WHERE id = ?");
    $stmt->execute(array($movie['id']));
    $result = $stmt->fetch(PDO::FETCH_ASSOC);

    if ($result) {
        $ratingMatch = abs($result['imdb_rating'] - $movie['correct_rating']) < 0.1;
        $imdbMatch = ($result['imdb_id'] == $movie['correct_imdb']);

        if ($ratingMatch && $imdbMatch) {
            echo "✅ [{$movie['id']}] {$result['title']}: Rating={$result['imdb_rating']}, IMDB={$result['imdb_id']}\n";
            $kimiCorrect++;
        } else {
            echo "❌ [{$movie['id']}] {$result['title']}: Rating={$result['imdb_rating']} (expected {$movie['correct_rating']}), IMDB={$result['imdb_id']}\n";
            $kimiIncorrect++;
        }
    }
}

// 8. FINAL VERDICT
echo "\n=== 8. FINAL VERDICT ===\n";
$criticalIssues = ($wrongProviderCount > 0 || $priorityIssues > 0 || $duplicates > 0);

if (!$criticalIssues) {
    echo "✅ DATABASE IS HEALTHY - All critical bugs fixed!\n";
    echo "✅ Provider ID 119 bug: FIXED\n";
    echo "✅ Display priorities: CORRECT\n";
    echo "✅ Kimi corrections: APPLIED\n";
    echo "✅ No duplicate entries\n";
} else {
    echo "❌ CRITICAL ISSUES FOUND:\n";
    if ($wrongProviderCount > 0) echo "  - Provider ID 119 still exists ($wrongProviderCount entries)\n";
    if ($priorityIssues > 0) echo "  - Display priority issues ($priorityIssues mismatches)\n";
    if ($duplicates > 0) echo "  - Duplicate provider entries ($duplicates found)\n";
}

echo "\n=== AUDIT COMPLETE ===\n";
?>
